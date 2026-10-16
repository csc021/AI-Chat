import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.chat.request_fingerprint import build_request_fingerprint
from app.chat.types import ChatInput, ChatServiceError
from app.database import Base
from app.models.models import ChatSession, Message, Persona, User
from app.services.chat_service import ChatService
from app.utils.credential_envelope import encrypt_api_config


class ChatIdempotencyTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)
        user = User(password_hash="hash", nickname="user")
        self.db.add(user)
        self.db.flush()
        persona = Persona(user_id=user.id, name="persona")
        self.db.add(persona)
        self.db.flush()
        session = ChatSession(user_id=user.id, persona_id=persona.id)
        self.db.add(session)
        self.db.commit()
        self.user_id = user.id
        self.persona_id = persona.id
        self.session_id = session.id
        self.service = ChatService(self.db, self.user_id)

    def custom_input(self, **overrides):
        values = {
            "persona_id": self.persona_id,
            "session_id": self.session_id,
            "message": "hello",
            "provider": "custom",
            "model": "chat-model",
            "api_endpoint": "https://api.example/v1/",
            "api_key": "secret-key",
            "client_message_id": "5d6e0278-c1d7-4633-b148-c2f7637cae10",
        }
        values.update(overrides)
        return ChatInput(**values)

    def add_job(self, data, *, fingerprint=True, envelope=True):
        job = Message(
            session_id=self.session_id,
            user_id=self.user_id,
            role="user",
            content=data.message.strip(),
            message_type=data.message_type,
            client_message_id=data.client_message_id,
            status="sent",
            provider=data.provider,
            model=data.model,
            request_fingerprint=(
                build_request_fingerprint(data, data.message.strip()) if fingerprint else None
            ),
            api_config_encrypted=(
                encrypt_api_config(
                    provider="custom",
                    api_key=data.api_key,
                    endpoint=data.api_endpoint,
                    model=data.model,
                )
                if envelope
                else None
            ),
        )
        self.db.add(job)
        self.db.commit()
        return job

    def test_fingerprint_normalizes_endpoint_but_detects_secret_change(self):
        original = self.custom_input()
        equivalent = self.custom_input(api_endpoint="HTTPS://API.EXAMPLE/v1")
        changed = self.custom_input(api_key="different-secret")

        self.assertEqual(
            build_request_fingerprint(original, "hello"),
            build_request_fingerprint(equivalent, "hello"),
        )
        self.assertNotEqual(
            build_request_fingerprint(original, "hello"),
            build_request_fingerprint(changed, "hello"),
        )

    def test_terminal_job_detects_custom_config_conflict_after_envelope_cleared(self):
        original = self.custom_input()
        job = self.add_job(original, envelope=False)
        changed = self.custom_input(api_key="different-secret")

        with self.assertRaises(ChatServiceError) as raised:
            self.service._duplicate_prepared(
                job,
                changed,
                changed.message.strip(),
                build_request_fingerprint(changed, changed.message.strip()),
            )

        self.assertEqual(raised.exception.code, "CLIENT_MESSAGE_ID_CONFLICT")
        self.assertNotIn("different-secret", raised.exception.detail)

    def test_legacy_custom_envelope_compares_key_endpoint_and_model(self):
        original = self.custom_input()
        job = self.add_job(original, fingerprint=False, envelope=True)
        equivalent = self.custom_input(api_endpoint="HTTPS://API.EXAMPLE/v1")
        prepared = self.service._duplicate_prepared(
            job,
            equivalent,
            equivalent.message.strip(),
            build_request_fingerprint(equivalent, equivalent.message.strip()),
        )
        self.assertTrue(prepared.duplicate)

        changed_model = self.custom_input(model="other-model")
        with self.assertRaises(ChatServiceError) as raised:
            self.service._duplicate_prepared(
                job,
                changed_model,
                changed_model.message.strip(),
                build_request_fingerprint(changed_model, changed_model.message.strip()),
            )
        self.assertEqual(raised.exception.code, "CLIENT_MESSAGE_ID_CONFLICT")


if __name__ == "__main__":
    unittest.main()
