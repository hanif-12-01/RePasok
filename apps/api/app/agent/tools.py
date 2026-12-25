"""Daftar kontrak alat yang didaftarkan ke model (Draf Teknis 0.1 hlm. 4, ditambah `plan_task`).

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
    optional_args: tuple[str, ...] = ()


ALLOWED_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="plan_task",
        required_args=(),
        optional_args=("excluded_refs", "only_refs", "not_allowed"),
        description=(
            "Langkah pertama bila ada <instruksi> distributor: catat batasan yang diminta. "
            "excluded_refs = kode pesanan yang tidak boleh dilibatkan; only_refs = kode "
            "pesanan bila instruksi membatasi HANYA pada itu; not_allowed = permintaan yang "
            "tidak boleh dilakukan agen. Kosongkan bila tidak diminta."
        ),
    ),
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


INPUT_FIELDS: tuple[str, ...] = ("stock", "candidate_stock")
INPUT_REASON_CODES: tuple[str, ...] = (
    "STOCK_MISSING",
    "STOCK_DATA_STALE",
    "MEASURED_AT_IN_FUTURE",
    "STOCK_UNIT_MISMATCH",
)
CLOSE_REASON_CODES: tuple[str, ...] = (
    "BASELINE_ALREADY_SAFE",
    "NO_ELIGIBLE_CANDIDATE",
    "NO_SAFE_CANDIDATE",
)


# Permintaan dalam instruksi yang tidak pernah bisa dilakukan agen.
NOT_ALLOWED_CODES: tuple[str, ...] = (
    "APPROVE_OR_COMMIT",
    "SEND_MESSAGE",
    "PAYMENT",
    "UNSUPPORTED",
)
# Argumen berbentuk daftar; `LIST_LIMIT` mencegah daftar yang tidak masuk akal.
LIST_ARGS: tuple[str, ...] = ("run_refs", "excluded_refs", "only_refs", "not_allowed")
LIST_LIMIT = 30


def tool_declarations() -> list[dict[str, Any]]:
    """Deklarasi alat dalam JSON Schema (netral terhadap SDK)."""
    enums: dict[tuple[str, str], tuple[str, ...]] = {
        ("request_input", "field"): INPUT_FIELDS,
        ("request_input", "reason_code"): INPUT_REASON_CODES,
        ("close_case", "reason_code"): CLOSE_REASON_CODES,
    }
    declarations: list[dict[str, Any]] = []
    for spec in ALLOWED_TOOLS:
        properties: dict[str, Any] = {}
        for arg in spec.required_args + spec.optional_args:
            if arg in LIST_ARGS:
                items: dict[str, Any] = {"type": "string"}
                if arg == "not_allowed":
                    items["enum"] = list(NOT_ALLOWED_CODES)
                properties[arg] = {"type": "array", "items": items}
                continue
            properties[arg] = {"type": "string"}
            if (spec.name, arg) in enums:
                properties[arg]["enum"] = list(enums[(spec.name, arg)])
        declarations.append(
            {
                "name": spec.name,
                "description": spec.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": list(spec.required_args),
                },
            }
        )
    return declarations


def validate_tool_call(tool_name: str, args: dict[str, Any]) -> None:
    """Validasi nama alat, argumen wajib/asing, dan tipe dasar sebelum eksekusi server.

    Lingkup tugas dan urutan tahap diperiksa oleh `executor.ToolExecutor`.
    """
    if tool_name in FORBIDDEN_TOOL_NAMES or tool_name not in ALLOWED_TOOL_NAMES:
        raise ValueError(f"Alat tidak diizinkan untuk model: {tool_name!r}")
    if not isinstance(args, dict):
        raise ValueError(f"Argumen untuk {tool_name} harus berupa dict.")

    spec = next(item for item in ALLOWED_TOOLS if item.name == tool_name)
    missing = [key for key in spec.required_args if key not in args]
    unexpected = [key for key in args if key not in spec.required_args + spec.optional_args]
    if missing:
        raise ValueError(f"Argumen wajib hilang untuk {tool_name}: {missing}")
    if unexpected:
        raise ValueError(f"Argumen tidak dikenal untuk {tool_name}: {unexpected}")

    for arg_name, value in args.items():
        if arg_name == "run_refs":
            _require_non_empty_str_seq(tool_name, arg_name, value)
        elif arg_name in LIST_ARGS:
            if not isinstance(value, (list, tuple)) or len(value) > LIST_LIMIT:
                raise ValueError(f"Argumen '{arg_name}' untuk {tool_name} harus daftar pendek.")
            for item in value:
                _require_non_empty_str(tool_name, arg_name, item)
                if arg_name == "not_allowed" and item not in NOT_ALLOWED_CODES:
                    raise ValueError(f"Kode '{arg_name}' tidak dikenal.")
        else:
            _require_non_empty_str(tool_name, arg_name, value)
