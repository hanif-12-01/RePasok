"""Daftar kontrak 7 alat yang didaftarkan ke model (Draf Teknis 0.1 hlm. 4).

Aturan keamanan:
- Server memvalidasi nama alat, tipe argumen, kepemilikan, dan tahap sebelum eksekusi.
- Fungsi menyetujui, menukar alokasi, membayar, dan mengirim pesan keluar DILARANG
  untuk didaftarkan ke model.
- Modul ini memakai Python stdlib murni agar dapat diverifikasi tanpa dependensi eksternal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ToolSpec:
    name: str
    required_args: tuple[str, ...]
    description: str


ALLOWED_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="read_case",
        required_args=("order_ref",),
        description="Membaca tujuan, status, kelengkapan, dan batas perubahan dalam lingkup tugas.",
    ),
    ToolSpec(
        name="request_input",
        required_args=("field", "reason_code"),
        description="Membuat pertanyaan internal untuk kolom belum jelas; status menjadi WAITING_INPUT.",
    ),
    ToolSpec(
        name="find_candidates",
        required_args=("order_ref",),
        description="Menyaring kode kandidat lolos kendala operasional beserta alasan agregat gugur.",
    ),
    ToolSpec(
        name="simulate_pair",
        required_args=("candidate_ref",),
        description="Menjalankan simulasi deterministik lokal dan mengembalikan hasil tersaring.",
    ),
    ToolSpec(
        name="rank_candidates",
        required_args=("run_refs",),
        description="Memastikan seluruh kandidat diuji/tersisih dan mengembalikan peringkat PASS.",
    ),
    ToolSpec(
        name="create_draft",
        required_args=("run_ref",),
        description="Memeriksa ulang versi/peringkat/kelayakan dan menyimpan satu draf internal.",
    ),
    ToolSpec(
        name="close_case",
        required_args=("reason_code",),
        description="Menutup analisis tanpa perubahan jika tidak ada kandidat aman atau jadwal awal sudah aman.",
    ),
)

ALLOWED_TOOL_NAMES: frozenset[str] = frozenset(spec.name for spec in ALLOWED_TOOLS)

# Daftar eksplisit kemampuan terlarang untuk pemeriksaan keamanan otomatis.
FORBIDDEN_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "approve",
        "approve_proposal",
        "decide",
        "reject_proposal",
        "commit",
        "commit_proposal",
        "swap_allocations",
        "update_order_slot",
        "pay",
        "send_message",
        "notify_external",
    }
)


def _require_non_empty_str(tool_name: str, arg_name: str, value: Any) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Argumen '{arg_name}' untuk {tool_name} harus string tidak kosong.")


def _require_non_empty_str_seq(tool_name: str, arg_name: str, value: Any) -> None:
    if not isinstance(value, (list, tuple)) or len(value) == 0:
        raise ValueError(
            f"Argumen '{arg_name}' untuk {tool_name} harus daftar string tidak kosong."
        )
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"Seluruh elemen '{arg_name}' untuk {tool_name} harus string tidak kosong."
            )


def validate_tool_call(tool_name: str, args: dict[str, Any]) -> None:
    """Validasi nama alat, argumen wajib/asing, dan tipe dasar sebelum eksekusi server.

    TODO: Tambahkan validasi kepemilikan lingkup `job_id` dan urutan tahap alur kerja
    saat executor dihubungkan ke database worker.
    """
    if tool_name in FORBIDDEN_TOOL_NAMES or tool_name not in ALLOWED_TOOL_NAMES:
        raise ValueError(f"Alat tidak diizinkan untuk model: {tool_name!r}")
    if not isinstance(args, dict):
        raise ValueError(f"Argumen untuk {tool_name} harus berupa dict.")

    spec = next(item for item in ALLOWED_TOOLS if item.name == tool_name)
    missing = [key for key in spec.required_args if key not in args]
    unexpected = [key for key in args if key not in spec.required_args]
    if missing:
        raise ValueError(f"Argumen wajib hilang untuk {tool_name}: {missing}")
    if unexpected:
        raise ValueError(f"Argumen tidak dikenal untuk {tool_name}: {unexpected}")

    for arg_name, value in args.items():
        if arg_name == "run_refs":
            _require_non_empty_str_seq(tool_name, arg_name, value)
        else:
            _require_non_empty_str(tool_name, arg_name, value)


def dispatch_tool(tool_name: str, args: dict[str, Any], job_context: dict[str, Any]) -> dict[str, Any]:
    """Stub dispatcher sisi server yang memanggil modul domain & DB worker."""
    validate_tool_call(tool_name, args)
    raise NotImplementedError(
        f"Setup awal: eksekusi alat '{tool_name}' belum dihubungkan ke DB/domain."
    )
