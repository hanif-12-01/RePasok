"use client";

import Link from "next/link";
import { ErrorNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { ScheduleChange } from "@/components/ScheduleChange";
import { StatusBadge } from "@/components/StatusBadge";
import { APP_CONFIG } from "@/lib/config";
import { formatDateTime, formatStore } from "@/lib/format";
import { usePolling, useResource } from "@/lib/hooks";
import { PROPOSAL_STATE_TEXT } from "@/lib/labels";
import type { ItemList, ProposalListItem, ProposalState, Role } from "@/lib/types";

const OPEN: ReadonlySet<ProposalState> = new Set(["DRAFT", "PENDING", "READY"]);

/** Ajakan pada kartu: hanya bila giliran akun ini untuk bertindak. */
function nextAction(item: ProposalListItem): string | null {
  if ("orders" in item.my_impact) {
    if (item.state === "DRAFT") return "Periksa dan kirim ke toko";
    if (item.state === "READY") return "Periksa dan sahkan";
    return null;
  }
  return item.state === "PENDING" && !item.my_impact.my_choice ? "Jawab usulan" : null;
}

function ProposalCard({ item }: { item: ProposalListItem }) {
  const impact = item.my_impact;
  const text = PROPOSAL_STATE_TEXT[item.state];
  const action = nextAction(item);
  const rows = "orders" in impact ? impact.orders : [impact];
  const title =
    "orders" in impact
      ? impact.orders.map((order) => formatStore(order.store_id)).join(" dan ")
      : `${impact.sku} · ${impact.qty} ${impact.unit}`;
  return (
    <li className="card">
      <div className="card-head">
        <h3>{title}</h3>
        <StatusBadge label={text.label} tone={text.tone} />
      </div>
      <dl className="facts">
        {rows.map((row) => (
          <div key={row.order_id}>
            <dt>Pesanan {row.order_id}</dt>
            <dd>
              <ScheduleChange from={row.current_eta_date} to={row.proposed_eta_date} />
            </dd>
          </div>
        ))}
        {item.expires_at && OPEN.has(item.state) && (
          <div>
            <dt>Batas jawab</dt>
            <dd>{formatDateTime(item.expires_at)}</dd>
          </div>
        )}
      </dl>
      <Link
        href={`/usulan/${encodeURIComponent(item.proposal_id)}`}
        className={action ? "button primary" : "button"}
      >
        {action ?? "Lihat rincian"}
        <span className="sr-only"> untuk {title}</span>
      </Link>
    </li>
  );
}

const EMPTY: Record<Role, { text: string; href: string; link: string }> = {
  DISTRIBUTOR: {
    text: "Belum ada usulan terbuka. Mulai analisis dari pesanan yang berisiko.",
    href: "/antrean",
    link: "Buka antrean",
  },
  STORE: {
    text: "Belum ada usulan yang perlu Anda jawab. Pastikan data stok toko tetap baru.",
    href: "/kondisi-toko",
    link: "Periksa kondisi toko",
  },
};

function ProposalInbox({ role }: { role: Role }) {
  const list = useResource<ItemList<ProposalListItem>>("/proposals");
  usePolling(true, list, APP_CONFIG.proposalPollIntervalMs);
  const items = list.data?.items ?? [];
  const open = items.filter((item) => OPEN.has(item.state));
  const closed = items.filter((item) => !OPEN.has(item.state));
  return (
    <>
      <ErrorNotice error={list.error} onRetry={() => void list.reload()} />
      {!list.data && list.loading && <p role="status">Memuat usulan…</p>}
      {list.data && open.length === 0 && (
        <div className="card">
          <p>{EMPTY[role].text}</p>
          <Link className="button" href={EMPTY[role].href}>
            {EMPTY[role].link}
          </Link>
        </div>
      )}
      <ul className="stack">
        {open.map((item) => (
          <ProposalCard key={item.proposal_id} item={item} />
        ))}
      </ul>
      {closed.length > 0 && (
        <section aria-labelledby="judul-selesai">
          <h2 id="judul-selesai">Sudah selesai</h2>
          <ul className="stack">
            {closed.map((item) => (
              <ProposalCard key={item.proposal_id} item={item} />
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

export function ProposalListScreen() {
  return <ProtectedPage title="Usulan">{(me) => <ProposalInbox role={me.role} />}</ProtectedPage>;
}
