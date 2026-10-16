import base64
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from app.image import gateway as image_gateway_module
from app.image.gateway import ImageGateway, ImageGatewayError
from app.llm.gateway import LLMGateway
from app.tts import gateway as tts_gateway_module
from app.tts.gateway import TTSGateway, TTSGatewayError


def png_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (3, 2), "blue").save(output, format="PNG")
    return output.getvalue()


class _FakeCompletions:
    def __init__(self, content="识别结果"):
        self.content = content
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class _FakeStreamingCompletions:
    def __init__(self, chunks):
        self.chunks = chunks
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return iter(self.chunks)


class _FakeTranscriptions:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return "转写结果"


class MediaGatewayTests(unittest.TestCase):
    def test_describe_image_uses_inline_bytes(self):
        completions = _FakeCompletions()
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        gateway = LLMGateway()
        gateway.resolve_multimodal_fallback = lambda modality: ("test", client, "vision-model")

        result = gateway.describe_image(png_bytes(), "说明")

        self.assertEqual(result, "识别结果")
        content = completions.kwargs["messages"][0]["content"]
        self.assertTrue(content[1]["image_url"]["url"].startswith("data:image/png;base64,"))

    def test_describe_audio_passes_local_bytes_to_transcription(self):
        transcriptions = _FakeTranscriptions()
        client = SimpleNamespace(audio=SimpleNamespace(transcriptions=transcriptions))
        gateway = LLMGateway()
        gateway.resolve_multimodal_fallback = lambda modality: ("test", client, "whisper-test")
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(
            "os.environ",
            {"LLM_MULTIMODAL_AUDIO_MODE": "transcription"},
        ):
            path = Path(temp_dir) / "voice.wav"
            path.write_bytes(b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 32)
            result = gateway.describe_audio(path)

        self.assertEqual(result, "转写结果")
        self.assertEqual(transcriptions.kwargs["file"][0], "voice.wav")
        self.assertIsInstance(transcriptions.kwargs["file"][1], bytes)

    def test_describe_audio_uses_qwen_streaming_data_url(self):
        chunks = [
            SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content="转写结果"))]
            )
        ]
        completions = _FakeStreamingCompletions(chunks)
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        gateway = LLMGateway()
        gateway.resolve_multimodal_fallback = lambda modality: ("qwen", client, "qwen-omni-turbo")
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "voice.wav"
            path.write_bytes(b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 32)
            result = gateway.describe_audio(path)

        self.assertEqual(result, "转写结果")
        request = completions.kwargs
        audio_data = request["messages"][0]["content"][1]["input_audio"]["data"]
        self.assertTrue(audio_data.startswith("data:;base64,"))
        self.assertTrue(request["stream"])
        self.assertEqual(request["modalities"], ["text"])

    def test_audio_understanding_prefers_asr_api_config(self):
        created = {}

        def fake_openai(**kwargs):
            created.update(kwargs)
            return "client"

        gateway = LLMGateway()
        with patch.dict(
            "os.environ",
            {
                "ASR_PROVIDER": "qwen",
                "ASR_API_KEY": "asr-key",
                "ASR_BASE_URL": "https://asr.example.com/v1",
                "ASR_MODEL": "qwen-omni-turbo",
                "LLM_MULTIMODAL_API_KEY": "shared-key",
                "LLM_MULTIMODAL_BASE_URL": "https://shared.example.com/v1",
                "QWEN_API_KEY": "qwen-key",
                "QWEN_BASE_URL": "https://qwen.example.com/v1",
            },
            clear=False,
        ), patch("app.llm.gateway.OpenAI", side_effect=fake_openai):
            provider, client, model = gateway.resolve_multimodal_fallback("audio")

        self.assertEqual(provider, "qwen")
        self.assertEqual(client, "client")
        self.assertEqual(model, "qwen-omni-turbo")
        self.assertEqual(created["api_key"], "asr-key")
        self.assertEqual(created["base_url"], "https://asr.example.com/v1")

    def test_unknown_model_is_not_inferred_as_multimodal(self):
        LLMGateway._vision_support_cache.clear()
        with patch.dict("os.environ", {}, clear=False):
            self.assertFalse(LLMGateway().supports_vision("openai", "gpt-4o"))


class ImageGatewayTests(unittest.TestCase):
    def test_generation_saves_sanitized_inline_result(self):
        encoded = base64.b64encode(png_bytes()).decode("ascii")
        images = SimpleNamespace(
            generate=lambda **kwargs: SimpleNamespace(data=[SimpleNamespace(b64_json=encoded)])
        )
        client = SimpleNamespace(images=images)
        with tempfile.TemporaryDirectory() as temp_dir, patch.multiple(
            image_gateway_module,
            IMAGE_API_KEY="configured",
            IMAGE_MODEL="image-model",
            IMAGE_DIR=Path(temp_dir),
        ):
            url = ImageGateway(client=client, rate_limiter=lambda _user_id: None).generate("一张蓝色方块", 7)
            output = Path(temp_dir) / url.rsplit("/", 1)[1]
            self.assertTrue(output.is_file())
            with Image.open(output) as image:
                self.assertEqual(image.format, "PNG")

    def test_generation_rejects_url_only_response(self):
        images = SimpleNamespace(
            generate=lambda **kwargs: SimpleNamespace(data=[SimpleNamespace(b64_json=None, url="https://example.com/x.png")])
        )
        client = SimpleNamespace(images=images)
        with patch.multiple(image_gateway_module, IMAGE_API_KEY="configured", IMAGE_MODEL="image-model"):
            with self.assertRaises(ImageGatewayError):
                ImageGateway(client=client, rate_limiter=lambda _user_id: None).generate("测试", 7)

    def test_generation_rate_limit_is_enforced_before_provider_call(self):
        def limited(_user_id):
            raise ImageGatewayError("IMAGE_RATE_LIMITED", "图片生成过于频繁，请稍后再试")

        images = SimpleNamespace(generate=lambda **kwargs: self.fail("provider must not be called"))
        client = SimpleNamespace(images=images)
        with patch.multiple(image_gateway_module, IMAGE_API_KEY="configured", IMAGE_MODEL="image-model"):
            with self.assertRaises(ImageGatewayError) as raised:
                ImageGateway(client=client, rate_limiter=limited).generate("测试", 7)
        self.assertEqual(raised.exception.code, "IMAGE_RATE_LIMITED")


class TTSGatewayTests(unittest.TestCase):
    def test_tts_returns_non_null_after_atomic_valid_write(self):
        speech = SimpleNamespace(create=lambda **kwargs: SimpleNamespace(content=b"ID3" + b"\x00" * 32))
        client = SimpleNamespace(audio=SimpleNamespace(speech=speech))
        with tempfile.TemporaryDirectory() as temp_dir, patch.multiple(
            tts_gateway_module,
            TTS_ENABLED=True,
            TTS_API_KEY="configured",
            TTS_MODEL="tts-model",
            TTS_PROVIDER="openai",
            AUDIO_DIR=Path(temp_dir),
        ), patch.object(
            tts_gateway_module.subprocess,
            "run",
            return_value=SimpleNamespace(
                returncode=0,
                stdout='{"streams":[{"codec_type":"audio","duration":"1.0"}],"format":{"duration":"1.0"}}',
            ),
        ):
            url = TTSGateway(client=client).synthesize("你好")
            self.assertTrue(url.endswith(".mp3"))
            self.assertTrue((Path(temp_dir) / url.rsplit("/", 1)[1]).is_file())

    def test_tts_rejects_invalid_provider_output(self):
        speech = SimpleNamespace(create=lambda **kwargs: SimpleNamespace(content=b"invalid"))
        client = SimpleNamespace(audio=SimpleNamespace(speech=speech))
        with tempfile.TemporaryDirectory() as temp_dir, patch.multiple(
            tts_gateway_module,
            TTS_ENABLED=True,
            TTS_API_KEY="configured",
            TTS_MODEL="tts-model",
            TTS_PROVIDER="openai",
            AUDIO_DIR=Path(temp_dir),
        ):
            with self.assertRaises(TTSGatewayError):
                TTSGateway(client=client).synthesize("你好")

    def test_qwen_tts_stream_is_saved_as_valid_wav(self):
        pcm = b"\x00\x00" * 2400
        encoded = base64.b64encode(pcm).decode("ascii")
        chunks = [
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        delta=SimpleNamespace(
                            content="千问语音回复",
                            audio=SimpleNamespace(data=encoded),
                        )
                    )
                ]
            )
        ]
        completions = _FakeStreamingCompletions(chunks)
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        with tempfile.TemporaryDirectory() as temp_dir, patch.multiple(
            tts_gateway_module,
            TTS_ENABLED=True,
            TTS_API_KEY="configured",
            TTS_MODEL="qwen-omni-turbo",
            TTS_PROVIDER="qwen",
            AUDIO_DIR=Path(temp_dir),
        ), patch.dict(
            "os.environ",
            {
                "TTS_API_KEY": "configured",
                "TTS_BASE_URL": "https://example.com/v1",
                "TTS_MODEL": "qwen-omni-turbo",
                "TTS_QWEN_DEFAULT_VOICE": "Cherry",
            },
        ):
            gateway = TTSGateway(client=client)
            url = gateway.synthesize("你好", voice_id="Cherry")
            output = Path(temp_dir) / url.rsplit("/", 1)[1]
            self.assertTrue(url.endswith(".wav"))
            self.assertGreater(output.stat().st_size, len(pcm))
            self.assertEqual(gateway.last_spoken_text, "千问语音回复")
            self.assertEqual((output.with_suffix(output.suffix + ".txt")).read_text(encoding="utf-8"), "千问语音回复")
            self.assertTrue(completions.kwargs["stream"])
            self.assertEqual(completions.kwargs["modalities"], ["text", "audio"])

    def test_qwen_tts_prefers_tts_api_config(self):
        with patch.dict(
            "os.environ",
            {
                "TTS_API_KEY": "tts-key",
                "TTS_BASE_URL": "https://tts.example.com/v1",
                "TTS_MODEL": "qwen-omni-turbo",
                "QWEN_API_KEY": "qwen-key",
                "QWEN_BASE_URL": "https://qwen.example.com/v1",
                "LLM_MULTIMODAL_API_KEY": "shared-key",
                "LLM_MULTIMODAL_BASE_URL": "https://shared.example.com/v1",
            },
        ):
            self.assertEqual(TTSGateway._qwen_api_key(), "tts-key")
            self.assertEqual(TTSGateway._qwen_base_url(), "https://tts.example.com/v1")


if __name__ == "__main__":
    unittest.main()
