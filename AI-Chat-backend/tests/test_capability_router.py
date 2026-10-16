from types import SimpleNamespace
import unittest
from unittest.mock import patch

from app.services.capability_router import CapabilityRouter


class FakeLLMGateway:
    def __init__(self) -> None:
        self.calls = []

    def describe_image(self, asset, user_text: str) -> str:
        self.calls.append(("image", asset, user_text))
        return "image analysis"

    def describe_audio(self, asset, user_text: str) -> str:
        self.calls.append(("voice", asset, user_text))
        return "voice analysis"

    def describe_video(self, asset, user_text: str) -> str:
        self.calls.append(("video", asset, user_text))
        return "video analysis"


class CapabilityRouterTests(unittest.TestCase):
    def test_routes_media_to_matching_service(self):
        gateway = FakeLLMGateway()
        router = CapabilityRouter(gateway)
        asset = SimpleNamespace()

        self.assertEqual(router.analyze_media("image", asset, "caption"), "image analysis")
        self.assertEqual(router.analyze_media("voice", asset, "caption"), "voice analysis")
        self.assertEqual(router.analyze_media("video", asset, "caption"), "video analysis")
        self.assertEqual([item[0] for item in gateway.calls], ["image", "voice", "video"])

    def test_voice_selection_prefers_asr_config(self):
        router = CapabilityRouter(FakeLLMGateway())
        with patch.dict(
            "os.environ",
            {
                "ASR_PROVIDER": "qwen",
                "ASR_MODEL": "qwen-omni-turbo",
                "LLM_MULTIMODAL_PROVIDER": "shared",
                "LLM_MULTIMODAL_AUDIO_MODEL": "shared-audio-model",
            },
        ):
            selection = router.selection_for("voice")

        self.assertEqual(selection.capability, "voice")
        self.assertEqual(selection.provider, "qwen")
        self.assertEqual(selection.model, "qwen-omni-turbo")
        self.assertEqual(selection.empty_error_code, "AUDIO_TRANSCRIPTION_FAILED")

    def test_unsupported_message_type_is_rejected(self):
        router = CapabilityRouter(FakeLLMGateway())
        self.assertFalse(router.supports("text"))
        with self.assertRaises(ValueError):
            router.selection_for("text")


if __name__ == "__main__":
    unittest.main()
