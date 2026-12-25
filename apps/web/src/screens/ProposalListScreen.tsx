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

/** Pihak yang ditunggu. Hanya distributor yang menerima keputusan kedua toko dari server. */
function waitingFor(item: ProposalListItem): string | null {
  if (item.state !== "PENDING" || !("orders" in item.my_impact)) return null;
  const stores = item.my_impact.orders.filter((order) => !order.decision).map((order) => formatStore(order.store_id));
  return stores.length ? `Menunggu jawaban ${stores.join(" dan ")}. ` : null;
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
      <ul className="changes">
        {rows.map((row) => (
          <li key={row.order_id}>
            <span className="muted">Pesanan {row.order_id}</span>
            <ScheduleChange from={row.current_eta_date} to={row.proposed_eta_date} />
          </li>
        ))}
      </ul>
      <p className="muted">
        {waitingFor(item)}
        {item.expires_at && OPEN.has(item.state) && `Batas jawab ${formatDateTime(item.expires_at)}. `}
        Nomor usulan {item.proposal_id.replace(/^prop-/, "").slice(0, 6).toUpperCase()}
      </p>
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
    text: "Belum ada usulan terbuka. Mulai analisis dari pesanan di Antrean.",
    href: "/antrean",
    link: "Buka antrean",
  },
  STORE: {
    text: "Belum ada usulan yang perlu Anda jawab. Pastikan data stok toko tetap baru.",
    href: "/kondisi-toko",
    link: "Periksa kondisi toko",
  },
};

const SECTIONS: Record<Role, { action: string; waiting: string }> = {
  DISTRIBUTOR: { action: "Perlu tindakan Anda", waiting: "Menunggu toko" },
  STORE: { action: "Perlu jawaban Anda", waiting: "Menunggu pihak lain" },
};

function Group({ id, title, items }: { id: string; title: string; items: ProposalListItem[] }) {
  if (items.length === 0) return null;
  return (
    <section aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      <ul className="stack">
        {items.map((item) => (
          <ProposalCard key={item.proposal_id} item={item} />
        ))}
      </ul>
    </section>
  );
}

function ProposalInbox({ role }: { role: Role }) {
  const list = useResource<ItemList<ProposalListItem>>("/proposals");
  usePolling(true, list, APP_CONFIG.proposalPollIntervalMs);
  const items = list.data?.items ?? [];
  const open = items.filter((item) => OPEN.has(item.state));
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
      <Group
        id="judul-perlu"
        title={SECTIONS[role].action}
        items={open.filter((item) => nextAction(item) !== null)}
      />
      <Group
        id="judul-menunggu"
        title={SECTIONS[role].waiting}
        items={open.filter((item) => nextAction(item) === null)}
      />
      <Group id="judul-selesai" title="Sudah selesai" items={items.filter((item) => !OPEN.has(item.state))} />
    </>
  );
}

export function ProposalListScreen() {
  return <ProtectedPage title="Usulan">{(me) => <ProposalInbox role={me.role} />}</ProtectedPage>;
}
