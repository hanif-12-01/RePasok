"use client";

import Link from "next/link";
import { useState, type KeyboardEvent, type RefObject } from "react";
import { ErrorNotice, SuccessNotice, Warning } from "@/components/Notice";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDate, formatDateTime, formatRupiah, formatStore } from "@/lib/format";
import type { useAction } from "@/lib/hooks";
import { lockReason, ORDER_STATUS_LABELS, PROPOSAL_STATE_TEXT, type Tone } from "@/lib/labels";
import { ORDER_STATUSES, type Order, type OrderStatus, type ProposalListItem } from "@/lib/types";

/** Satu kalimat status per pesanan, dari data server (status label, usulan, batas, kesediaan). */
export function orderState(
  order: Order,
  proposal: ProposalListItem | undefined
): { key: "locked" | "proposal" | "blocked" | "open"; label: string; tone: Tone } {
  if (order.status === "LOADED") return { key: "locked", label: "Terkunci: dimuat", tone: "neutral" };
  if (order.status === "LABELED")
    return { key: "locked", label: "Terkunci: berlabel", tone: "neutral" };
  if (proposal) {
    if (proposal.state === "DRAFT") return { key: "proposal", label: "Draf usulan", tone: "neutral" };
    if (proposal.state === "PENDING")
      return { key: "proposal", label: "Menunggu toko", tone: "wait" };
    return { key: "proposal", label: "Siap disahkan", tone: "wait" };
  }
  if (new Date(order.slot.cutoff_at).getTime() <= Date.now())
    return { key: "blocked", label: "Lewat batas ubah", tone: "bad" };
  if (!order.opt_in) return { key: "blocked", label: "Toko belum bersedia", tone: "wait" };
  return { key: "open", label: ORDER_STATUS_LABELS[order.status] ?? order.status, tone: "neutral" };
}

export function OrderPanel({
  order,
  proposal,
  otherStoreId,
  instruction,
  onInstruction,
  onAnalyze,
  onSaveStatus,
  onClose,
  action,
  headingRef,
}: {
  order: Order;
  proposal: ProposalListItem | undefined;
  /** Toko lain untuk contoh instruksi. */
  otherStoreId: string | undefined;
  /** undefined berarti isian instruksi belum dibuka. */
  instruction: string | undefined;
  onInstruction: (value: string | undefined) => void;
  onAnalyze: () => void;
  onSaveStatus: (status: OrderStatus) => void;
  onClose: () => void;
  action: ReturnType<typeof useAction>;
  headingRef: RefObject<HTMLHeadingElement | null>;
}) {
  const [draft, setDraft] = useState<OrderStatus>(order.status);
  const locked = lockReason(order.status);
  const state = orderState(order, proposal);
  const cutoffPassed = new Date(order.slot.cutoff_at).getTime() <= Date.now();
  const example = otherStoreId ? `Jangan libatkan ${formatStore(otherStoreId)}` : null;
  const proposalHref = proposal
    ? `/${proposal.state === "READY" ? "pengesahan" : "usulan"}/${encodeURIComponent(proposal.proposal_id)}`
    : "";

  function handleKey(event: KeyboardEvent<HTMLElement>) {
    if (event.key === "Escape") onClose();
  }

  return (
    <aside className="card panel" aria-labelledby="judul-rincian" onKeyDown={handleKey}>
      <button type="button" className="link-button back" onClick={onClose}>
        ← Kembali ke daftar
      </button>
      <div className="card-head">
        <h2 id="judul-rincian" ref={headingRef} tabIndex={-1}>
          {order.id} · {formatStore(order.store_id)}
        </h2>
        <StatusBadge label={state.label} tone={state.tone} />
      </div>
      <ErrorNotice error={action.error} mutation />
      <SuccessNotice message={action.notice} />

      {proposal && (
        <p className="notice">
          <strong>{PROPOSAL_STATE_TEXT[proposal.state].label}.</strong>{" "}
          {PROPOSAL_STATE_TEXT[proposal.state].detail.DISTRIBUTOR}{" "}
          <Link href={proposalHref}>
            {proposal.state === "DRAFT"
              ? "Tinjau draf usulan"
              : proposal.state === "READY"
                ? "Periksa dan sahkan"
                : "Buka usulan"}
            <span className="sr-only"> pesanan {order.id}</span>
          </Link>
        </p>
      )}

      <dl className="facts">
        <div>
          <dt>Barang</dt>
          <dd>
            {order.qty} {order.unit} · {order.sku}
          </dd>
        </div>
        <div>
          <dt>Tiba</dt>
          <dd>{formatDate(order.slot.eta_date)}</dd>
        </div>
        <div>
          <dt>Batas perubahan</dt>
          <dd>{formatDateTime(order.slot.cutoff_at)}</dd>
        </div>
        <div>
          <dt>Rentang penerimaan</dt>
          <dd>
            {formatDate(order.earliest)} – {formatDate(order.latest)}
          </dd>
        </div>
        <div>
          <dt>Kesediaan toko</dt>
          <dd>{order.opt_in ? "Bersedia ditukar" : "Belum bersedia"}</dd>
        </div>
        <div>
          <dt>Rute / layanan</dt>
          <dd>
            {order.slot.route_id} / {order.slot.service}
          </dd>
        </div>
        <div>
          <dt>Biaya</dt>
          <dd>{formatRupiah(order.slot.cost_idr)}</dd>
        </div>
      </dl>

      {locked && <p className="notice">{locked}</p>}
      {!locked && cutoffPassed && (
        <Warning>Batas waktu perubahan sudah lewat menurut jam perangkat ini.</Warning>
      )}
      {!locked && order.status === "PAID" && (
        <p className="muted">Pesanan sudah dibayar: kebijakan tukar setelah bayar belum dikonfirmasi.</p>
      )}

      {!locked &&
        (instruction === undefined ? (
          <p>
            <button type="button" className="link-button" onClick={() => onInstruction("")}>
              Tambahkan instruksi
              <span className="sr-only"> pesanan {order.id}</span>
            </button>
          </p>
        ) : (
          <div className="instruction">
            <label className="field">
              <span>
                Instruksi untuk agen (opsional)
                <span className="sr-only"> pesanan {order.id}</span>
              </span>
              <input
                maxLength={128}
                value={instruction}
                onChange={(e) => onInstruction(e.target.value)}
              />
            </label>
            <div className="actions">
              {example && (
                <button type="button" className="chip" onClick={() => onInstruction(example)}>
                  Contoh: {example}
                </button>
              )}
              <button type="button" className="link-button" onClick={() => onInstruction(undefined)}>
                Hapus instruksi
              </button>
            </div>
          </div>
        ))}

      <button
        type="button"
        className={proposal ? undefined : "primary"}
        disabled={locked !== null || action.busy !== null}
        onClick={onAnalyze}
      >
        {action.busy === `analysis:${order.id}` ? "Mengirim…" : "Cari jadwal aman"}
        <span className="sr-only"> untuk pesanan {order.id}</span>
      </button>
      <p className="muted">Jadwal resmi tidak berubah sampai kedua toko setuju dan Anda mengesahkan.</p>

      <details>
        <summary>
          Ubah status label<span className="sr-only"> pesanan {order.id}</span>
        </summary>
        {proposal && <p>Mengubah status membatalkan usulan yang masih terbuka.</p>}
        <div className="inline-form">
          <label className="field">
            <span>
              Status label<span className="sr-only"> pesanan {order.id}</span>
            </span>
            <select value={draft} onChange={(e) => setDraft(e.target.value as OrderStatus)}>
              {ORDER_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {ORDER_STATUS_LABELS[status]}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            disabled={draft === order.status || action.busy !== null}
            onClick={() => onSaveStatus(draft)}
          >
            {action.busy === `status:${order.id}` ? "Menyimpan…" : "Simpan status"}
          </button>
        </div>
      </details>
    </aside>
  );
}
