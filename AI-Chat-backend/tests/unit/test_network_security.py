import socket
import unittest
from unittest.mock import patch

from app.llm.gateway import LLMGateway
from app.utils.network_security import UnsafeEndpointError, validate_outbound_base_url


class NetworkSecurityTests(unittest.TestCase):
    def test_custom_endpoint_rejects_private_dns_result(self):
        address = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))
        with patch("app.utils.network_security.socket.getaddrinfo", return_value=[address]):
            with self.assertRaises(UnsafeEndpointError):
                validate_outbound_base_url("https://model.example/v1")

    def test_custom_openai_client_does_not_follow_redirects(self):
        gateway = LLMGateway()
        with patch(
            "app.llm.gateway.validate_outbound_base_url",
            return_value="https://model.example/v1",
        ):
            _, client, _ = gateway.resolve_provider(
                "custom",
                api_key="test-key",
                api_endpoint="https://model.example/v1",
                model="test-model",
            )
        try:
            self.assertFalse(client._client.follow_redirects)
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
