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
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "voice.wav"
            path.write_bytes(b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 32)
            result = gateway.describe_audio(path)

        self.assertEqual(result, "转写结果")
        self.assertEqual(transcriptions.kwargs["file"][0], "voice.wav")
        self.assertIsInstance(transcriptions.kwargs["file"][1], bytes)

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
            AUDIO_DIR=Path(temp_dir),
        ):
            with self.assertRaises(TTSGatewayError):
                TTSGateway(client=client).synthesize("你好")


if __name__ == "__main__":
    unittest.main()
