"""Tes adaptor Gemini dengan KLIEN TIRUAN (MOCK).

Memakai tipe asli `google-genai`, tetapi tidak ada panggilan jaringan. Lulusnya
tes ini BUKAN bukti bahwa model nyata dapat dipanggil.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

API_ROOT = Path(__file__).resolve().parents[2]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

try:
    from google.genai import types

    from app.agent.gemini_client import GeminiManualAdapter
except ImportError:  # pragma: no cover - lingkungan tanpa google-genai
    types = None

from app.agent.tools import ALLOWED_TOOL_NAMES
from app.config import get_settings


def _response(*calls):
    parts = [
        types.Part(
            function_call=types.FunctionCall(id=call_id, name=name, args=args),
            thought_signature=b"mock-signature",
        )
        for call_id, name, args in calls
    ]
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=parts))]
    )


class FakeGenaiClient:
    """MOCK pengganti `genai.Client`."""

    def __init__(self, *responses) -> None:
        self.responses = list(responses)
        self.requests: list[dict] = []
        self.models = self

    def generate_content(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


@unittest.skipIf(types is None, "google-genai tidak terpasang")
class GeminiAdapterMockTest(unittest.TestCase):
    def test_manual_function_calling_round_trip_with_mock_client(self) -> None:
        client = FakeGenaiClient(
            _response(("call-1", "read_case", {"order_ref": "PO-A"})),
            types.GenerateContentResponse(candidates=[]),
        )
        adapter = GeminiManualAdapter(client=client, model_name="mock-model")
        self.assertEqual(adapter.mode, "MOCK")

        conversation = adapter.new_conversation("Cari jadwal aman untuk PO-A.")
        (call,) = conversation.next_calls(("read_case",), 42.0)
        self.assertEqual(
            (call.name, call.args, call.call_id), ("read_case", {"order_ref": "PO-A"}, "call-1")
        )

        config = client.requests[0]["config"]
        self.assertTrue(config.automatic_function_calling.disable)
        self.assertEqual(config.http_options.timeout, 42000)
        self.assertEqual(config.thinking_config.thinking_level, types.ThinkingLevel.LOW)
        self.assertEqual(
            {d.name for d in config.tools[0].function_declarations}, set(ALLOWED_TOOL_NAMES)
        )
        self.assertEqual(
            config.tool_config.function_calling_config.allowed_function_names, ["read_case"]
        )

        conversation.add_results([(call, {"order_ref": "PO-A"})])
        self.assertEqual(conversation.next_calls(("find_candidates",), 1.0), [])
        sent = client.requests[1]["contents"]
        self.assertEqual([c.role for c in sent], ["user", "model", "user"])
        self.assertEqual(sent[1].parts[0].thought_signature, b"mock-signature")
        self.assertEqual(sent[2].parts[0].function_response.id, "call-1")

    def test_without_api_key_no_live_client_is_built(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_API_KEY", None)
            get_settings.cache_clear()
            try:
                with self.assertRaises(RuntimeError):
                    GeminiManualAdapter()
            finally:
                get_settings.cache_clear()


if __name__ == "__main__":
    unittest.main()
