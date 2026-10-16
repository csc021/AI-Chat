import json
import unittest
from unittest.mock import patch

import app.infra.redis_client as redis_module
import app.managers.queue_manager as queue_module


class QueueRecoveryTests(unittest.TestCase):
    @staticmethod
    def memory_redis():
        with patch.object(redis_module, "redis", None):
            return redis_module.RedisClient(allow_memory_fallback=True)

    def test_memory_fallback_is_fail_closed_unless_explicitly_enabled(self):
        with patch.object(redis_module, "redis", None):
            client = redis_module.RedisClient(allow_memory_fallback=False)
        self.assertFalse(client.ping())
        with self.assertRaises(redis_module.RedisUnavailableError):
            client.xadd("test:stream", {"payload": "{}"})

    def test_memory_stream_reclaims_pending_and_tracks_delivery_count(self):
        client = self.memory_redis()
        stream = "test:stream"
        group = "test:group"
        client.xgroup_create(stream, group)
        entry_id = client.xadd(stream, {"payload": "{}"})

        first = client.xreadgroup(stream, group, "worker-1", block_ms=0)
        self.assertEqual(first[0][0], entry_id)
        self.assertEqual(client.xdelivery_count(stream, group, entry_id), 1)

        reclaimed = client.xautoclaim(stream, group, "worker-2", min_idle_ms=0)
        self.assertEqual(reclaimed[0][0], entry_id)
        self.assertEqual(client.xdelivery_count(stream, group, entry_id), 2)

        client.xack(stream, group, entry_id)
        self.assertEqual(client.xautoclaim(stream, group, "worker-3", min_idle_ms=0), [])

    def test_queue_payload_never_contains_plaintext_custom_credentials(self):
        client = self.memory_redis()
        with patch.object(queue_module, "redis_client", client):
            manager = queue_module.ChatQueueManager(stream="test:chat", group="test:workers")
            manager.enqueue_chat({
                "provider": "custom",
                "model": "custom-model",
                "api_key": "secret-api-key",
                "api_endpoint": "https://model.example/v1",
                "user_message_id": 1,
            })
            entry = client.xreadgroup("test:chat", "test:workers", "worker-1", block_ms=0)[0]
        serialized = entry[1]["payload"]

        self.assertNotIn("secret-api-key", serialized)
        self.assertNotIn("https://model.example/v1", serialized)
        queued = json.loads(serialized)
        self.assertTrue(queued["api_config_encrypted"].startswith("v1."))
        self.assertNotIn("api_key", queued)
        self.assertNotIn("api_endpoint", queued)

    def test_queue_manager_marks_reclaimed_delivery(self):
        client = self.memory_redis()
        with (
            patch.object(queue_module, "redis_client", client),
            patch.object(queue_module, "LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS", 0),
        ):
            manager = queue_module.ChatQueueManager(stream="test:chat", group="test:workers")
            entry_id = manager.enqueue_chat({"user_message_id": 1})

            first_id, first = manager.read_chat("worker-1")
            self.assertEqual(first_id, entry_id)
            self.assertFalse(first["_reclaimed"])
            self.assertEqual(first["_delivery_count"], 1)

            second_id, second = manager.read_chat("worker-2")
            self.assertEqual(second_id, entry_id)
            self.assertTrue(second["_reclaimed"])
            self.assertEqual(second["_delivery_count"], 2)

    def test_enqueue_is_atomic_and_idempotent_by_client_message_id(self):
        client = self.memory_redis()
        with patch.object(queue_module, "redis_client", client):
            manager = queue_module.ChatQueueManager(stream="test:chat", group="test:workers")
            payload = {
                "user_id": 7,
                "client_message_id": "5d6e0278-c1d7-4633-b148-c2f7637cae10",
                "user_message_id": 11,
            }
            first_id = manager.enqueue_chat(payload)
            second_id = manager.enqueue_chat(payload)

            self.assertEqual(first_id, second_id)
            first = client.xreadgroup("test:chat", "test:workers", "worker-1", block_ms=0)
            second = client.xreadgroup("test:chat", "test:workers", "worker-1", block_ms=0)
            self.assertEqual(len(first), 1)
            self.assertEqual(second, [])

    def test_dedupe_key_does_not_hide_a_missing_stream_entry(self):
        client = self.memory_redis()
        with patch.object(queue_module, "redis_client", client):
            manager = queue_module.ChatQueueManager(stream="test:chat", group="test:workers")
            payload = {
                "user_id": 7,
                "client_message_id": "5d6e0278-c1d7-4633-b148-c2f7637cae10",
                "user_message_id": 11,
            }
            first_id = manager.enqueue_chat(payload)
            delivered_id, _ = manager.read_chat("worker-1")
            self.assertEqual(delivered_id, first_id)
            manager.ack(first_id)

            second_id, created = manager.enqueue_chat_with_status(payload)
            self.assertTrue(created)
            self.assertNotEqual(second_id, first_id)
            self.assertEqual(manager.read_chat("worker-2")[0], second_id)


if __name__ == "__main__":
    unittest.main()
