import unittest

from app.services.context_builder import ContextBuilder, MediaContext


class ContextBuilderTests(unittest.TestCase):
    def test_media_context_maps_analysis_to_prompt_parts(self):
        builder = ContextBuilder()

        self.assertEqual(
            builder.media_context("image", "图片描述").as_prompt_parts(),
            ("图片描述", None, None),
        )
        self.assertEqual(
            builder.media_context("voice", "语音文本").as_prompt_parts(),
            (None, "语音文本", None),
        )
        self.assertEqual(
            builder.media_context("video", "视频描述").as_prompt_parts(),
            (None, None, "视频描述"),
        )

    def test_empty_or_unknown_media_context_is_empty(self):
        builder = ContextBuilder()
        self.assertEqual(builder.media_context("image", " ").as_prompt_parts(), (None, None, None))
        self.assertEqual(builder.media_context("text", "hello").as_prompt_parts(), (None, None, None))
        self.assertEqual(MediaContext().as_prompt_parts(), (None, None, None))


if __name__ == "__main__":
    unittest.main()
