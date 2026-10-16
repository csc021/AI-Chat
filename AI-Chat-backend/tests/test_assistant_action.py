import unittest

from app.domain.assistant_action import (
    AssistantActionError,
    AssistantActionKind,
    detect_requested_action,
    parse_assistant_action,
)


class AssistantActionTests(unittest.TestCase):
    def test_parses_voice_marker(self):
        action = parse_assistant_action("[[VOICE text=我刚忙完 voice=nova]]")
        self.assertEqual(action.kind, AssistantActionKind.VOICE)
        self.assertEqual(action.text, "我刚忙完")
        self.assertEqual(action.voice_id, "nova")

    def test_parses_image_json(self):
        action = parse_assistant_action('{"type":"image","prompt":"雨后的上海街道"}')
        self.assertEqual(action.kind, AssistantActionKind.IMAGE)
        self.assertEqual(action.image_prompt, "雨后的上海街道")

    def test_rejects_multiple_primary_actions(self):
        with self.assertRaisesRegex(AssistantActionError, "一个主动作"):
            parse_assistant_action("[[VOICE text=你好]] [表情包：开心]")

    def test_rejects_malformed_media_marker(self):
        with self.assertRaises(AssistantActionError):
            parse_assistant_action("[[VOICE voice=nova]]")

    def test_transfer_accept_is_secondary(self):
        action = parse_assistant_action("收下啦 [[TRANSFER_ACCEPT]]")
        self.assertEqual(action.kind, AssistantActionKind.TEXT)
        self.assertEqual(action.text, "收下啦")
        self.assertTrue(action.accept_transfer)

    def test_detects_only_explicit_requests(self):
        self.assertEqual(detect_requested_action("请用语音回复我"), "voice")
        self.assertEqual(detect_requested_action("给我发一个表情包"), "sticker")
        self.assertEqual(detect_requested_action("帮我画一张图"), "image")
        self.assertIsNone(detect_requested_action("把刚才的图片发给我"))
        self.assertIsNone(detect_requested_action("不要用语音回复"))


if __name__ == "__main__":
    unittest.main()
