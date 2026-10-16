import unittest
from unittest.mock import AsyncMock, patch
from pydantic import ValidationError

from app.schemas.chat import ChatRequest
from app.managers import connection_manager


class ChatProtocolV2Tests(unittest.TestCase):
    def test_chat_request_canonicalizes_client_message_uuid(self):
        request = ChatRequest(
            persona_id=1,
            client_message_id="5D6E0278-C1D7-4633-B148-C2F7637CAE10",
            message="hello",
        )
        self.assertEqual(request.client_message_id, "5d6e0278-c1d7-4633-b148-c2f7637cae10")

    def test_chat_request_rejects_non_uuid_client_message_id(self):
        with self.assertRaises(ValidationError):
            ChatRequest(persona_id=1, client_message_id="not-an-id", message="hello")


class ChatTerminalEventTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_error_contains_v2_correlation_and_legacy_aliases(self):
        broadcast = AsyncMock(return_value=1)
        with patch.object(connection_manager.manager, "broadcast_to_user", broadcast):
            delivered = await connection_manager.push_chat_result(
                user_id=7,
                session_id=11,
                message_id=None,
                content="模型请求超时",
                message_type="error",
                media_url=None,
                affinity_score=None,
                client_message_id="5d6e0278-c1d7-4633-b148-c2f7637cae10",
                error_code="LLM_TIMEOUT",
                request_id="request-1",
                user_message_id=13,
                retryable=True,
            )

        self.assertEqual(delivered, 1)
        event = broadcast.await_args.args[1]
        self.assertEqual(event["type"], "chat_error")
        self.assertEqual(event["version"], 2)
        self.assertEqual(event["request_id"], "request-1")
        self.assertEqual(event["user_message_id"], 13)
        self.assertEqual(event["status"], "failed")
        self.assertEqual(event["code"], "LLM_TIMEOUT")
        self.assertEqual(event["error_code"], "LLM_TIMEOUT")
        self.assertEqual(event["message"], "模型请求超时")
        self.assertEqual(event["content"], "模型请求超时")
        self.assertTrue(event["retryable"])


if __name__ == "__main__":
    unittest.main()
