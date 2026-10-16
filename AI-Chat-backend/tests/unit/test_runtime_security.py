import os
import unittest
from unittest.mock import patch

from app.main import _validate_runtime_security_config


class RuntimeSecurityTests(unittest.TestCase):
    def test_production_rejects_missing_stable_secrets(self):
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            with self.assertRaises(RuntimeError):
                _validate_runtime_security_config()

    def test_production_accepts_explicit_secure_configuration(self):
        environment = {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql+psycopg2://app:strong-password@db:5432/ai_chat",
            "SECRET_KEY": "a" * 48,
            "CHAT_CREDENTIAL_ENCRYPTION_KEY": "b" * 48,
            "CHAT_REQUEST_FINGERPRINT_KEY": "c" * 48,
            "REDIS_ALLOW_MEMORY_FALLBACK": "false",
            "ALLOW_INSECURE_CUSTOM_API_ENDPOINTS": "false",
        }
        with patch.dict(os.environ, environment, clear=True):
            _validate_runtime_security_config()


if __name__ == "__main__":
    unittest.main()
