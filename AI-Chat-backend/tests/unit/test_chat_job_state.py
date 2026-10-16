from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import unittest

from app.chat.job_state import fail_job, job_status_payload, persist_queue_id
from app.database import Base
from app.models.models import ChatSession, Message, Persona, User


def make_db() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = Session(engine)
    db.info["test_engine"] = engine
    return db


def seed_job(db: Session, *, status: str = "queued", token: str | None = None) -> Message:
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
        processing_token=token,
    )
    db.add(job)
    db.commit()
    return job


class ChatJobStateTests(unittest.TestCase):
    def test_failure_cas_rejects_stale_processing_token_and_is_irreversible(self):
        db = make_db()
        self.addCleanup(db.info["test_engine"].dispose)
        self.addCleanup(db.close)
        job = seed_job(db, status="generating", token="current-token")

        self.assertFalse(fail_job(
            db,
            job.id,
            code="LLM_TIMEOUT",
            message="timeout",
            expected_processing_token="stale-token",
        ))
        db.refresh(job)
        self.assertEqual(job.status, "generating")

        self.assertTrue(fail_job(
            db,
            job.id,
            code="LLM_TIMEOUT",
            message="timeout",
            expected_processing_token="current-token",
        ))
        self.assertFalse(fail_job(db, job.id, code="CHAT_INTERNAL_ERROR", message="late"))
        db.refresh(job)
        self.assertEqual(job.status, "failed")
        self.assertEqual(job.error_code, "LLM_TIMEOUT")
        self.assertIsNone(job.api_config_encrypted)


    def test_queue_id_is_written_only_once_while_queued(self):
        db = make_db()
        self.addCleanup(db.info["test_engine"].dispose)
        self.addCleanup(db.close)
        job = seed_job(db)

        self.assertTrue(persist_queue_id(db, job.id, "100-1"))
        self.assertFalse(persist_queue_id(db, job.id, "100-2"))
        db.refresh(job)
        self.assertEqual(job.queue_id, "100-1")


    def test_job_status_uses_explicit_result_message_id(self):
        db = make_db()
        self.addCleanup(db.info["test_engine"].dispose)
        self.addCleanup(db.close)
        job = seed_job(db)
        unrelated = Message(session_id=job.session_id, role="ai", content="unrelated", status="sent")
        reply = Message(session_id=job.session_id, role="ai", content="expected", status="sent")
        db.add_all([unrelated, reply])
        db.flush()
        job.result_message_id = reply.id
        job.status = "sent"
        db.commit()

        payload = job_status_payload(db, job)
        self.assertEqual(payload["status"], "sent")
        self.assertEqual(payload["result"]["message_id"], reply.id)
        self.assertEqual(payload["result"]["content"], "expected")


if __name__ == "__main__":
    unittest.main()
