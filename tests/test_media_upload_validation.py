import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from app.routers.media import MediaUploadError, _probe_audio, _sanitize_image


class MediaUploadValidationTests(unittest.TestCase):
    def test_image_mime_must_match_decoded_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "input.upload"
            Image.new("RGB", (2, 2)).save(path, format="JPEG")
            with self.assertRaises(MediaUploadError):
                _sanitize_image(path, "image/png")

    def test_android_image_wildcard_mime_uses_decoded_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "input.upload"
            Image.new("RGB", (2, 2)).save(path, format="JPEG")
            encoded, extension = _sanitize_image(path, "image/*")
            self.assertEqual(extension, ".jpg")
            self.assertTrue(encoded.is_file())

    def test_audio_mime_must_match_probed_container(self):
        payload = {
            "format": {"format_name": "mp3", "duration": "1.5"},
            "streams": [{"codec_type": "audio", "codec_name": "mp3", "duration": "1.5"}],
        }
        completed = SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "input.upload"
            path.write_bytes(b"ID3data")
            with patch("app.routers.media.subprocess.run", return_value=completed):
                with self.assertRaises(MediaUploadError):
                    _probe_audio(path, "audio/mp4")

    def test_audio_upload_rejects_container_with_video_stream(self):
        payload = {
            "format": {"format_name": "mov,mp4,m4a", "duration": "1.5"},
            "streams": [
                {"codec_type": "audio", "codec_name": "aac", "duration": "1.5"},
                {"codec_type": "video", "codec_name": "h264", "duration": "1.5"},
            ],
        }
        completed = SimpleNamespace(returncode=0, stdout=json.dumps(payload))
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "input.upload"
            path.write_bytes(b"container")
            with patch("app.routers.media.subprocess.run", return_value=completed):
                with self.assertRaises(MediaUploadError):
                    _probe_audio(path, "audio/mp4")


if __name__ == "__main__":
    unittest.main()
