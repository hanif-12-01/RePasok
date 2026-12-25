"""Konstanta batas kerja, penghentian, dan pemulihan worker (Draf hlm. 4 & 11)."""

from __future__ import annotations

# Batas penghentian per kasus analisis
# Dinaikkan dari 2/10 (Draf Teknis) agar lima calon pasangan bisa diuji (6 toko demo).
MAX_CANDIDATES = 5
MAX_TOOL_CALLS = 14
MAX_ACTIVE_SECONDS = 60  # Tidak termasuk waktu tunggu manusia (WAITING_INPUT).

# Batas sewa dan pemulihan antrean PostgreSQL
WORKER_LEASE_SECONDS = 90
MAX_RECOVERY_ATTEMPTS = 1

# Tanda hidup pekerja. Selama mengerjakan tugas pekerja tidak melapor, jadi batas basi
# harus lebih panjang daripada satu tugas penuh.
HEARTBEAT_SECONDS = 10
HEARTBEAT_STALE_SECONDS = WORKER_LEASE_SECONDS + 30

# Status tugas yang diizinkan pada siklus worker
JOB_STATUS_QUEUED = "QUEUED"
JOB_STATUS_RUNNING = "RUNNING"
JOB_STATUS_WAITING_INPUT = "WAITING_INPUT"
JOB_STATUS_COMPLETED = "COMPLETED"
JOB_STATUS_CLOSED = "CLOSED"
JOB_STATUS_INCOMPLETE = "INCOMPLETE"
JOB_STATUS_CANCELLED = "CANCELLED"
JOB_STATUS_FAILED = "FAILED"

# Nilai `goal` tanpa instruksi: agen langsung membaca kasus, tanpa langkah rencana.
DEFAULT_GOALS = ("Cari jadwal aman", "FIND_SAFE_SWAP")
