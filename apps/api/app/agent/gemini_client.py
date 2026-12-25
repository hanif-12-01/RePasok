"""Adaptor Google Gen AI SDK dengan eksekusi fungsi manual.

Aturan Draf Teknis 0.1 hlm. 4, 10, dan 11:
- Dijalankan dari proses `worker`, atau dari `api` bila `AGENT_ON_DEMAND=true`
  (memakai `GEMINI_API_KEY` dan `GEMINI_MODEL`).
- Automatic function calling dimatikan; server yang menjalankan setiap alat.
- Riwayat percakapan (termasuk `thought_signature`) hanya ada di memori dan tidak disimpan.
- Klien yang disuntikkan (tes) selalu berlabel `MOCK`, bukan eksekusi model langsung.

Uji nyata 25 Des 2026: `gemini-3.5-flash-lite` selesai dalam anggaran 60 detik;
`gemini-3.6-flash` dan `gemini-3.8-flash` berakhir HTTP 504 karena terlalu lambat.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from google import genai
from google.genai import types

from app.agent.ports import ModelToolCall
from app.agent.prompts import SYSTEM_INSTRUCTION_DRAFT
from app.agent.tools import tool_declarations
from app.config import get_settings

# Asumsi: API menolak tenggat yang terlalu pendek; executor tetap menegakkan 60 detik.
MIN_REQUEST_TIMEOUT_SECONDS = 10.0
# Tiap giliran hanya memilih satu alat dari daftar yang diizinkan; aturan ditegakkan server.
THINKING_LEVEL = types.ThinkingLevel.LOW


class GeminiConversation:
    def __init__(self, client: Any, model_name: str, user_text: str) -> None:
        self._client = client
        self._model = model_name
        self._contents: list[types.Content] = [
            types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
        ]

    def _config(
        self, allowed_tools: Sequence[str], timeout_seconds: float
    ) -> types.GenerateContentConfig:
        declarations = [
            types.FunctionDeclaration(
                name=d["name"],
                description=d["description"],
                parameters_json_schema=d["parameters"],
            )
            for d in tool_declarations()
        ]
        timeout_ms = int(max(timeout_seconds, MIN_REQUEST_TIMEOUT_SECONDS) * 1000)
        return types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION_DRAFT,
            tools=[types.Tool(function_declarations=declarations)],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode=types.FunctionCallingConfigMode.ANY,
                    allowed_function_names=list(allowed_tools),
                )
            ),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

    def next_calls(
        self, allowed_tools: Sequence[str], timeout_seconds: float
    ) -> list[ModelToolCall]:
        response = self._client.models.generate_content(
            model=self._model,
            contents=list(self._contents),
            config=self._config(allowed_tools, timeout_seconds),
        )
        calls = response.function_calls or []
        if calls:
            # Konten model dikembalikan utuh agar thought_signature tidak hilang.
            self._contents.append(response.candidates[0].content)
        return [
            ModelToolCall(name=call.name or "", args=dict(call.args or {}), call_id=call.id)
            for call in calls
        ]

    def add_results(self, results: Sequence[tuple[ModelToolCall, dict[str, Any]]]) -> None:
        parts = [
            types.Part(
                function_response=types.FunctionResponse(
                    id=call.call_id, name=call.name, response=result
                )
            )
            for call, result in results
        ]
        self._contents.append(types.Content(role="user", parts=parts))


class GeminiManualAdapter:
    def __init__(self, client: Any | None = None, model_name: str | None = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.gemini_model
        if client is not None:
            self.mode = "MOCK"
        else:
            if not settings.gemini_api_key:
                raise RuntimeError(
                    "GEMINI_API_KEY belum tersedia di lingkungan worker. "
                    "Tidak ada panggilan model yang dilakukan."
                )
            client = genai.Client(api_key=settings.gemini_api_key, vertexai=False)
            self.mode = "LIVE"
        self._client = client

    def new_conversation(self, user_text: str) -> GeminiConversation:
        return GeminiConversation(self._client, self.model_name, user_text)
