"""Entrypoint proses pekerja terpisah: `python -m app.agent.worker`.

Rencana perilaku (Draf Teknis 0.1 hlm. 3, 4, 5, dan 11):
- Menggunakan `WORKER_DATABASE_URL` (role least-privilege tanpa izin ubah jadwal).
- Mengambil satu tugas `agent_jobs` secara atomik dengan sewa `WORKER_LEASE_SECONDS=90`.
- Menjalankan batas `MAX_CANDIDATES=2`, `MAX_TOOL_CALLS=10`, `MAX_ACTIVE_SECONDS=60`.
- Jika menunggu klarifikasi manusia, simpan `WAITING_INPUT` lalu lepaskan pekerja.
- Jika terputus, pulihkan maks. `MAX_RECOVERY_ATTEMPTS=1` kali pada `input_version` sama.
- Jika data berubah selama/sesudah tugas, abaikan hasil lama dan buat tugas baru.
- Menandai status `INCOMPLETE` bila batas tercapai sebelum tuntas.
- Secara berkala membersihkan `holds` kedaluwarsa (TODO: konfirmasi izin SQL/mekanisme).
"""

from __future__ import annotations

from app.agent.constants import (
    MAX_ACTIVE_SECONDS,
    MAX_CANDIDATES,
    MAX_RECOVERY_ATTEMPTS,
    MAX_TOOL_CALLS,
    WORKER_LEASE_SECONDS,
)
from app.db import get_worker_database_url


def run_worker_once() -> None:
    """Stub: ambil dan proses satu tugas dari antrean PostgreSQL."""
    _ = get_worker_database_url()
    raise NotImplementedError(
        "Setup awal: loop worker antrean PostgreSQL belum diimplementasikan "
        f"(batas rencana: candidates={MAX_CANDIDATES}, tool_calls={MAX_TOOL_CALLS}, "
        f"active_s={MAX_ACTIVE_SECONDS}, lease_s={WORKER_LEASE_SECONDS}, "
        f"max_recovery={MAX_RECOVERY_ATTEMPTS})."
    )


def main() -> None:
    run_worker_once()


if __name__ == "__main__":
    main()
