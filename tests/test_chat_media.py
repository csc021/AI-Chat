from pathlib import Path
import tempfile
import unittest
import uuid

from PIL import Image

from app.infra import chat_media
from app.infra.chat_media import ChatMediaError, resolve_chat_media


class ChatMediaResolverTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.image_dir = root / "chat-images"
        self.audio_dir = root / "chat-audio"
        self.image_dir.mkdir()
        self.audio_dir.mkdir()
        self.original_image_dir = chat_media.CHAT_IMAGE_DIR
        self.original_audio_dir = chat_media.CHAT_AUDIO_DIR
        chat_media.CHAT_IMAGE_DIR = self.image_dir
        chat_media.CHAT_AUDIO_DIR = self.audio_dir

    def tearDown(self):
        chat_media.CHAT_IMAGE_DIR = self.original_image_dir
        chat_media.CHAT_AUDIO_DIR = self.original_audio_dir
        self.temp_dir.cleanup()

    def test_resolves_owned_real_image(self):
        filename = f"chat_7_{uuid.uuid4().hex}.png"
        Image.new("RGB", (4, 4), "red").save(self.image_dir / filename, format="PNG")

        asset = resolve_chat_media(7, "image", f"/static/chat-images/{filename}")

        self.assertEqual(asset.mime_type, "image/png")
        self.assertEqual(asset.message_type, "image")
        self.assertGreater(asset.size, 0)

    def test_rejects_cross_user_reference(self):
        filename = f"chat_8_{uuid.uuid4().hex}.png"
        Image.new("RGB", (2, 2)).save(self.image_dir / filename, format="PNG")
        with self.assertRaises(ChatMediaError):
            resolve_chat_media(7, "image", f"/static/chat-images/{filename}")

    def test_rejects_remote_query_and_encoded_paths(self):
        invalid = (
            "https://example.com/static/chat-images/file.png",
            "/static/chat-images/file.png?x=1",
            "/static/chat-images/%2e%2e/file.png",
        )
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ChatMediaError):
                resolve_chat_media(7, "image", value)

    def test_rejects_fake_image(self):
        filename = f"chat_7_{uuid.uuid4().hex}.png"
        (self.image_dir / filename).write_bytes(b"not an image")
        with self.assertRaises(ChatMediaError):
            resolve_chat_media(7, "image", f"/static/chat-images/{filename}")

    def test_resolves_owned_audio_with_matching_header(self):
        filename = f"voice_7_{uuid.uuid4().hex}.m4a"
        (self.audio_dir / filename).write_bytes(b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 64)
        asset = resolve_chat_media(7, "voice", f"/static/chat-audio/{filename}")
        self.assertEqual(asset.mime_type, "audio/mp4")


if __name__ == "__main__":
    unittest.main()
