import asyncio
import json
import unittest

from starlette.requests import Request

from app.middleware.rate_limit import RateLimitMiddleware


async def _unused_app(scope, receive, send):
    return None


class RateLimitProtocolTests(unittest.TestCase):
    def test_chat_limit_returns_correlated_v2_error(self):
        body = json.dumps({
            "client_message_id": "5d6e0278-c1d7-4633-b148-c2f7637cae10",
            "session_id": 17,
        }).encode("utf-8")
        delivered = False

        async def receive():
            nonlocal delivered
            if delivered:
                return {"type": "http.disconnect"}
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}

        request = Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/chat/send",
                "headers": [(b"x-request-id", b"request-rate-limit")],
                "query_string": b"",
                "server": ("test", 80),
                "client": ("127.0.0.1", 1),
                "scheme": "http",
            },
            receive,
        )
        response = asyncio.run(RateLimitMiddleware(_unused_app)._limited(request))
        payload = json.loads(response.body)

        self.assertEqual(response.status_code, 429)
        self.assertEqual(payload["type"], "chat_error")
        self.assertEqual(payload["version"], 2)
        self.assertEqual(payload["request_id"], "request-rate-limit")
        self.assertEqual(
            payload["client_message_id"],
            "5d6e0278-c1d7-4633-b148-c2f7637cae10",
        )
        self.assertEqual(payload["code"], "RATE_LIMITED")
        self.assertTrue(payload["retryable"])


if __name__ == "__main__":
    unittest.main()
