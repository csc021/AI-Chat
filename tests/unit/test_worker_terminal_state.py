import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.managers import worker_manager
from app.models.models import ChatSession, Message, Persona, User


def make_engine():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    return engine


def seed_job(engine, *, status="queued", processing_token=None, with_reply=False):
    with Session(engine) as db:
        user = User(password_hash="hash", nickname="user")
        db.add(user)
        db.flush()
        persona = Persona(user_id=user.id, name="persona")
        db.add(persona)
        db.flush()
        session = ChatSession(user_id=user.id, persona_id=persona.id)
        db.add(session)
        db.flush()
        job = Message(
            session_id=session.id,
            user_id=user.id,
            role="user",
            content="hello",
            client_message_id="5d6e0278-c1d7-4633-b148-c2f7637cae10",
            request_id="request-1",
            status=status,
            processing_token=processing_token,
        )
        db.add(job)
        db.flush()
        if with_reply:
            reply = Message(session_id=session.id, user_id=user.id, role="ai", content="done", status="sent")
            db.add(reply)
            db.flush()
            job.result_message_id = reply.id
        db.commit()
        return user.id, session.id, persona.id, job.id


def payload_for(user_id, session_id, persona_id, job_id, **extra):
    return {
        "user_id": user_id,
        "session_id": session_id,
        "persona_id": persona_id,
        "user_message_id": job_id,
        "client_message_id": "5d6e0278-c1d7-4633-b148-c2f7637cae10",
        "request_id": "request-1",
        "_queue_delivery_count": 1,
        **extra,
    }


class BrokenService:
    def __init__(self, db, user_id):
        self.processing_token = None

    def complete_queued_message(self, payload):
        raise RuntimeError("private provider failure")


class LostClaimService:
    def __init__(self, db, user_id):
        self.db = db
        self.processing_token = "old-token"

    def complete_queued_message(self, payload):
        self.db.query(Message).filter(Message.id == payload["user_message_id"]).update({
            Message.status: "generating",
            Message.processing_token: "new-token",
        })
        self.db.commit()
        raise RuntimeError("late worker failed")


class WorkerTerminalStateTests(unittest.TestCase):
    def setUp(self):
        self.engine = make_engine()
        self.addCleanup(self.engine.dispose)
        self.manager = worker_manager.LLMWorkerManager(worker_count=0)

    def run_payload(self, payload, service_class):
        with (
            patch.object(worker_manager, "SessionLocal", lambda: Session(self.engine)),
            patch.object(worker_manager, "ChatService", service_class),
            patch.object(worker_manager, "push_chat_result_nowait"),
        ):
            return self.manager._process_payload(payload, "test-worker", "1-0")

    def test_unknown_exception_is_persisted_as_sanitized_terminal_error(self):
        ids = seed_job(self.engine)
        should_ack = self.run_payload(payload_for(*ids), BrokenService)

        self.assertTrue(should_ack)
        with Session(self.engine) as db:
            job = db.get(Message, ids[-1])
            self.assertEqual(job.status, "failed")
            self.assertEqual(job.error_code, "CHAT_INTERNAL_ERROR")
            self.assertNotIn("private provider failure", job.error_message)

    def test_stale_worker_cannot_fail_reclaimed_processing_token(self):
        ids = seed_job(self.engine)
        should_ack = self.run_payload(payload_for(*ids), LostClaimService)

        self.assertFalse(should_ack)
        with Session(self.engine) as db:
            job = db.get(Message, ids[-1])
            self.assertEqual(job.status, "generating")
            self.assertEqual(job.processing_token, "new-token")
            self.assertIsNone(job.error_code)

    def test_existing_terminal_job_is_not_generated_again(self):
        ids = seed_job(self.engine, status="sent", with_reply=True)
        with (
            patch.object(worker_manager, "SessionLocal", lambda: Session(self.engine)),
            patch.object(worker_manager, "ChatService") as service,
            patch.object(worker_manager, "push_chat_result_nowait"),
        ):
            should_ack = self.manager._process_payload(payload_for(*ids), "test-worker", "1-0")

        self.assertTrue(should_ack)
        service.assert_not_called()

    def test_delivery_exhaustion_writes_failed_terminal_and_dlq(self):
        ids = seed_job(self.engine)
        payload = payload_for(
            *ids,
            _queue_delivery_count=worker_manager.LLM_QUEUE_MAX_ATTEMPTS + 1,
        )
        with (
            patch.object(worker_manager, "SessionLocal", lambda: Session(self.engine)),
            patch.object(worker_manager.chat_queue_manager, "dead_letter") as dead_letter,
            patch.object(worker_manager, "push_chat_result_nowait"),
        ):
            should_ack = self.manager._process_payload(payload, "test-worker", "1-0")

        self.assertTrue(should_ack)
        dead_letter.assert_called_once()
        with Session(self.engine) as db:
            job = db.get(Message, ids[-1])
            self.assertEqual(job.status, "failed")
            self.assertEqual(job.error_code, "QUEUE_RETRY_EXHAUSTED")


if __name__ == "__main__":
    unittest.main()
