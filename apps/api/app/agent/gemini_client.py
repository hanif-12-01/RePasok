"""Kerangka adaptor Google Gen AI SDK dengan eksekusi fungsi manual.

Aturan Draf Teknis 0.1 hlm. 4, 10, dan 11:
- Hanya dijalankan dari proses `worker` (memakai `GEMINI_API_KEY` dan `GEMINI_MODEL`).
- Wajib memakai eksekusi fungsi manual (automatic function calling dimatikan).
- Kirim hanya kode samaran (`order_ref`, `candidate_ref`), tujuan, dan hasil tersaring.
- Jangan simpan pesan mentah atau penalaran internal model.
- Bila layanan model gagal, tampilkan kegagalan dan aksi coba lagi; hasil replay/mock
  TIDAK boleh dilabeli sebagai eksekusi model langsung.
"""

from __future__ import annotations

from typing import Any

from app.config import get_settings


class GeminiManualAdapter:
    """Placeholder adaptor Gemini API; belum melakukan panggilan jaringan."""

    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.gemini_model
        self._has_api_key = bool(settings.gemini_api_key)

    def run_manual_step(
        self,
        contents: list[dict[str, Any]],
        tool_declarations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if not self._has_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY belum tersedia di lingkungan worker. "
                "Tidak ada panggilan model yang dilakukan."
            )
        raise NotImplementedError(
            "Setup awal: adaptor google-genai (eksekusi fungsi manual) belum diimplementasikan. "
            "Uji terlebih dahulu akses GEMINI_MODEL setelah SDK terpasang."
        )
