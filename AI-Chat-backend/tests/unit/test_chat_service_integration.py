from datetime import timedelta
import unittest
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.chat.types import ChatInput, ChatServiceError, PreparedChat
from app.database import Base
from app.models.models import ChatSession, Message, Persona, User
from app.services.chat_service import ChatService
from app.tts.gateway import TTSGatewayError
from app.chat.job_state import utcnow


def make_db() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)
    db.info["test_engine"] = engine
    return db


class ChatServiceIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.db = make_db()
        self.addCleanup(self.db.info["test_engine"].dispose)
        self.addCleanup(self.db.close)
        user = User(password_hash="hash", nickname="user")
        self.db.add(user)
        self.db.flush()
        persona = Persona(user_id=user.id, name="persona")
        self.db.add(persona)
        self.db.flush()
        session = ChatSession(user_id=user.id, persona_id=persona.id, title="chat")
        self.db.add(session)
        self.db.commit()
        self.user_id = user.id
        self.persona_id = persona.id
        self.session_id = session.id

    def _input(self, client_message_id: str | None = None) -> ChatInput:
        return ChatInput(
            persona_id=self.persona_id,
            session_id=self.session_id,
            client_message_id=client_message_id or str(uuid4()),
            request_id="request-1",
            message="hello",
            provider="zhipu",
        )

    def test_build_queue_payload_is_idempotent_and_contains_no_plaintext_credentials(self):
        service = ChatService(self.db, self.user_id)
        data = self._input()
        with patch.object(
            service.llm_gateway,
            "resolve_provider",
            return_value=("zhipu", object(), "model-a"),
        ):
            payload, queued = service.build_queue_payload(data)

        self.assertTrue(queued.should_enqueue)
        self.assertNotIn("api_key", payload)
        self.assertNotIn("api_endpoint", payload)
        self.assertNotIn("llm_messages", payload)
        job = self.db.query(Message).filter(Message.id == queued.user_message_id).one()
        job.queue_id = "1-0"
        self.db.commit()

        duplicate_service = ChatService(self.db, self.user_id)
        duplicate_payload, duplicate = duplicate_service.build_queue_payload(data)
        self.assertTrue(duplicate.duplicate)
        self.assertFalse(duplicate.should_enqueue)
        self.assertEqual(duplicate_payload["user_message_id"], queued.user_message_id)
        count = self.db.query(Message).filter(Message.role == "user").count()
        self.assertEqual(count, 1)

    def test_complete_message_commits_one_reply_and_one_terminal(self):
        service = ChatService(self.db, self.user_id)
        data = self._input()
        with patch.object(
            service.llm_gateway,
            "resolve_provider",
            return_value=("zhipu", object(), "model-a"),
        ):
            payload, queued = service.build_queue_payload(data)
        job = self.db.query(Message).filter(Message.id == queued.user_message_id).one()
        job.attempt_count = 1
        self.db.commit()

        worker_service = ChatService(self.db, self.user_id)
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "latency_ms": 1}
        with (
            patch.object(
                worker_service.llm_gateway,
                "resolve_provider",
                return_value=("zhipu", object(), "model-a"),
            ),
            patch.object(worker_service.llm_gateway, "chat", return_value=("reply", usage)),
            patch("app.services.chat_service.log_llm_request"),
        ):
            result = worker_service.complete_queued_message(payload)

        self.db.expire_all()
        job = self.db.query(Message).filter(Message.id == queued.user_message_id).one()
        self.assertEqual(job.status, "sent")
        self.assertEqual(job.result_message_id, result.message_id)
        self.assertIsNone(job.processing_token)
        self.assertIsNone(job.api_config_encrypted)
        self.assertEqual(self.db.query(Message).filter(Message.role == "ai").count(), 1)

        second = ChatService(self.db, self.user_id).complete_queued_message(payload)
        self.assertEqual(second.message_id, result.message_id)
        self.assertEqual(self.db.query(Message).filter(Message.role == "ai").count(), 1)

    def test_stale_worker_cannot_commit_reply_after_lease_is_replaced(self):
        job = Message(
            session_id=self.session_id,
            user_id=self.user_id,
            role="user",
            content="hello",
            client_message_id=str(uuid4()),
            request_id="request-stale",
            provider="zhipu",
            model="model-a",
            status="generating",
            processing_started_at=utcnow() - timedelta(seconds=300),
            processing_token="new-token",
        )
        self.db.add(job)
        self.db.commit()
        service = ChatService(self.db, self.user_id)
        service.processing_token = "old-token"
        reply = Message(
            session_id=self.session_id,
            user_id=self.user_id,
            role="ai",
            content="late reply",
            status="sent",
        )
        self.db.add(reply)
        self.db.flush()

        with self.assertRaises(ChatServiceError) as caught:
            service._complete_success(job.id, reply.id)
        self.assertEqual(caught.exception.code, "CHAT_JOB_CLAIM_LOST")
        self.assertEqual(self.db.query(Message).filter(Message.role == "ai").count(), 0)
        self.db.refresh(job)
        self.assertEqual(job.status, "generating")
        self.assertEqual(job.processing_token, "new-token")

    def test_voice_action_never_persists_a_null_media_url(self):
        job = Message(
            session_id=self.session_id,
            user_id=self.user_id,
            role="user",
            content="请用语音回复",
            client_message_id=str(uuid4()),
            status="generating",
        )
        self.db.add(job)
        self.db.flush()
        persona = self.db.query(Persona).filter(Persona.id == self.persona_id).one()
        prepared = PreparedChat(
            session=self.db.query(ChatSession).filter(ChatSession.id == self.session_id).one(),
            session_created=False,
            persona=persona,
            user_message=job,
            llm_messages=[],
            provider="zhipu",
            client=object(),
            model="model-a",
            persona_mode=True,
            roleplay_mode=False,
            delay_seconds=None,
            affinity_score=None,
        )
        service = ChatService(self.db, self.user_id)
        with patch.object(
            service.tts_gateway,
            "synthesize",
            return_value="/static/chat-audio/ai_voice_test.mp3",
        ):
            _, _, message_type, media_url = service.save_assistant_reply(
                prepared,
                "[[VOICE text=你好]]",
            )
        self.assertEqual(message_type, "voice")
        self.assertTrue(media_url)

        self.db.rollback()
        with patch.object(
            service.tts_gateway,
            "synthesize",
            side_effect=TTSGatewayError("TTS_FAILED", "failed"),
        ):
            with self.assertRaises(ChatServiceError):
                service.save_assistant_reply(prepared, "[[VOICE text=你好]]")


if __name__ == "__main__":
    unittest.main()
