import unittest
from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.chat.job_state import utcnow
from app.chat.types import ChatServiceError
from app.config import LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS
from app.database import Base
from app.models.models import ChatSession, Message, Persona, User
from app.services.chat_service import ChatService


class ChatClaimTests(unittest.TestCase):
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
        self.db.flush()
        self.user_id = user.id
        self.session_id = session.id

    def add_generating_job(self, age_seconds):
        job = Message(
            session_id=self.session_id,
            user_id=self.user_id,
            role="user",
            content="hello",
            status="generating",
            processing_token="old-token",
            processing_started_at=utcnow() - timedelta(seconds=age_seconds),
        )
        self.db.add(job)
        self.db.commit()
        return job

    def test_reclaimed_delivery_uses_clock_skew_tolerance_and_replaces_token(self):
        job = self.add_generating_job(LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS - 4)
        service = ChatService(self.db, self.user_id)

        service._claim_job(job.id, {"_reclaimed": True})

        self.db.refresh(job)
        self.assertEqual(job.status, "generating")
        self.assertNotEqual(job.processing_token, "old-token")
        self.assertEqual(job.processing_token, service.processing_token)

    def test_non_reclaimed_delivery_never_steals_generating_job(self):
        job = self.add_generating_job(LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS * 2)
        service = ChatService(self.db, self.user_id)

        with self.assertRaises(ChatServiceError) as raised:
            service._claim_job(job.id, {"_reclaimed": False})

        self.assertEqual(raised.exception.code, "CHAT_JOB_CLAIM_LOST")
        self.db.refresh(job)
        self.assertEqual(job.processing_token, "old-token")


if __name__ == "__main__":
    unittest.main()
