"""Penyaringan kandidat pasangan sebelum simulasi — RePasok (sebelumnya TukarGiliran).

Aturan dari Draf Teknis 0.1 hlm. 6:
- Cocokkan distributor, SKU, satuan, jumlah (`qty`), layanan, biaya (`cost_idr`), dan koridor (`route_id`).
- Tanggal tiba (`eta_date`) berbeda.
- Kedua pesanan belum berlabel, belum dimuat, masih dapat diubah, dan `opt_in=True`.
- Rentang penerimaan kedua toko mencakup tanggal usulan (dan opsional bila terlambat +1 hari).
- Semua tanggal (termasuk terlambat +1 hari) harus masuk rentang horizon 7 hari.

Catatan asumsi belum tervalidasi (Draf Teknis 0.1 hlm. 1 & 13):
- Secara default konservatif (`allow_paid_pre_label=False`), hanya pesanan berstatus `ALLOCATED`
  (belum dibayar & belum berlabel) yang lolos. Status `PAID` ditolak dengan `PAID_ORDER_NEEDS_POLICY`
  sampai distributor mengonfirmasi apakah pesanan yang sudah dibayar boleh bertukar sebelum label dibuat.
- Tidak ada konversi satuan otomatis sebelum tabel konversi resmi disetujui.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.domain.simulation import eta_date_to_day_index
from app.domain.types import DeliverySlot, OrderRecord


HORIZON_DAYS = 7
MAX_DELAY_DAYS = 1

# Status konservatif sampai aturan pasca-bayar dikonfirmasi ke distributor.
PRE_LABEL_UNPAID_STATUSES: frozenset[str] = frozenset({"ALLOCATED"})
PAID_PRE_LABEL_STATUSES: frozenset[str] = frozenset({"PAID"})


@dataclass(frozen=True)
class EligibilityCheckResult:
    eligible: bool
    reason_codes: tuple[str, ...]


def _is_within_horizon(eta_date: date, base_date: date) -> bool:
    day_index = eta_date_to_day_index(eta_date, base_date)
    return 1 <= day_index and (day_index + MAX_DELAY_DAYS) <= HORIZON_DAYS


def _check_order_status(order: OrderRecord, allow_paid_pre_label: bool) -> str | None:
    status = order.status.upper()
    if status in PRE_LABEL_UNPAID_STATUSES:
        return None
    if status in PAID_PRE_LABEL_STATUSES:
        return None if allow_paid_pre_label else "PAID_ORDER_NEEDS_POLICY"
    return "ORDER_LOCKED_OR_LABELED"


def check_pair_eligibility(
    order_a: OrderRecord,
    slot_a: DeliverySlot,
    order_b: OrderRecord,
    slot_b: DeliverySlot,
    base_date: date,
    *,
    now_utc: datetime | None = None,
    allow_paid_pre_label: bool = False,
    require_late_within_store_window: bool = True,
) -> EligibilityCheckResult:
    """Periksa apakah dua pesanan memenuhi seluruh syarat operasional sebelum simulasi."""
    reasons: list[str] = []

    if order_a.order_id == order_b.order_id:
        reasons.append("SAME_ORDER")
    if order_a.store_id == order_b.store_id:
        reasons.append("SAME_STORE")
    if order_a.qty <= 0 or order_b.qty <= 0:
        reasons.append("INVALID_QTY")
    if slot_a.distributor_id != slot_b.distributor_id:
        reasons.append("DISTRIBUTOR_MISMATCH")
    if order_a.sku != order_b.sku:
        reasons.append("SKU_MISMATCH")
    if order_a.unit != order_b.unit:
        reasons.append("UNIT_MISMATCH")
    if order_a.qty != order_b.qty:
        reasons.append("QTY_MISMATCH")
    if slot_a.service != slot_b.service:
        reasons.append("SERVICE_MISMATCH")
    if slot_a.cost_idr != slot_b.cost_idr:
        reasons.append("COST_MISMATCH")
    if slot_a.route_id != slot_b.route_id:
        reasons.append("ROUTE_MISMATCH")
    if slot_a.eta_date == slot_b.eta_date:
        reasons.append("SAME_ETA_DATE")
    if not (order_a.opt_in and order_b.opt_in):
        reasons.append("STORE_NOT_OPTED_IN")

    for order in (order_a, order_b):
        status_err = _check_order_status(order, allow_paid_pre_label=allow_paid_pre_label)
        if status_err and status_err not in reasons:
            reasons.append(status_err)

    if now_utc is not None:
        if now_utc.tzinfo is None or slot_a.cutoff_at.tzinfo is None or slot_b.cutoff_at.tzinfo is None:
            raise ValueError("now_utc dan cutoff_at wajib timezone-aware.")
        if slot_a.cutoff_at <= now_utc or slot_b.cutoff_at <= now_utc:
            reasons.append("CUTOFF_PASSED")

    if not (_is_within_horizon(slot_a.eta_date, base_date) and _is_within_horizon(slot_b.eta_date, base_date)):
        reasons.append("OUT_OF_HORIZON")

    late_offset = timedelta(days=MAX_DELAY_DAYS if require_late_within_store_window else 0)
    if not (order_a.earliest <= slot_b.eta_date and (slot_b.eta_date + late_offset) <= order_a.latest):
        reasons.append("OUTSIDE_STORE_A_WINDOW")
    if not (order_b.earliest <= slot_a.eta_date and (slot_a.eta_date + late_offset) <= order_b.latest):
        reasons.append("OUTSIDE_STORE_B_WINDOW")

    return EligibilityCheckResult(eligible=(len(reasons) == 0), reason_codes=tuple(reasons))
