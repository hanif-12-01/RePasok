"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { ScheduleChange } from "@/components/ScheduleChange";
import { StatusBadge } from "@/components/StatusBadge";
import { formatDateTime, formatStore } from "@/lib/format";
import { useResource } from "@/lib/hooks";
import { historyText, PROPOSAL_STATE_TEXT, reasonText, ROLE_LABELS } from "@/lib/labels";
import type { ItemList, ProposalHistory, ProposalListItem } from "@/lib/types";

function Events({ proposalId }: { proposalId: string }) {
  const history = useResource<ProposalHistory>(
    `/proposals/${encodeURIComponent(proposalId)}/history`
  );
  return (
    <>
      <ErrorNotice error={history.error} onRetry={() => void history.reload()} />
      {!history.data && history.loading && <p role="status">Memuat peristiwa…</p>}
      <ol className="events">
        {history.data?.events.map((event, index) => (
          <li key={index}>
            <time dateTime={event.occurred_at}>{formatDateTime(event.occurred_at)}</time>
            <strong>{historyText(event)}</strong>
            <span className="muted">
              {event.store_id ? formatStore(event.store_id) : ROLE_LABELS[event.actor_role]}
              {event.reason_code ? ` · ${reasonText(event.reason_code)}` : ""}
            </span>
            {event.changes.map((change) => (
              <span key={change.order_id}>
                Pesanan {change.order_id}:{" "}
                <ScheduleChange from={change.from_eta_date} to={change.to_eta_date} />
              </span>
            ))}
          </li>
        ))}
      </ol>
      <p>
        <Link href={`/usulan/${encodeURIComponent(proposalId)}`}>Buka usulan</Link>
      </p>
    </>
  );
}

function HistoryItem({ item, startOpen }: { item: ProposalListItem; startOpen: boolean }) {
  const [open, setOpen] = useState(startOpen);
  const text = PROPOSAL_STATE_TEXT[item.state];
  const rows = "orders" in item.my_impact ? item.my_impact.orders : [item.my_impact];
  return (
    <li className="card">
      <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>
          Pesanan {rows.map((row) => row.order_id).join(" dan ")}{" "}
          <StatusBadge label={text.label} tone={text.tone} />
        </summary>
        {open && <Events proposalId={item.proposal_id} />}
      </details>
    </li>
  );
}

function HistoryList() {
  const list = useResource<ItemList<ProposalListItem>>("/proposals");
  const items = list.data?.items.filter((item) => item.published_at) ?? [];
  return (
    <>
      <ErrorNotice error={list.error} onRetry={() => void list.reload()} />
      {!list.data && list.loading && <p role="status">Memuat riwayat…</p>}
      {list.data && items.length === 0 && (
        <p className="card">Belum ada riwayat. Usulan muncul di sini setelah dikirim ke toko.</p>
      )}
      <ul className="stack">
        {items.map((item, index) => (
          <HistoryItem key={item.proposal_id} item={item} startOpen={index === 0} />
        ))}
      </ul>
    </>
  );
}

export function HistoryScreen() {
  return <ProtectedPage title="Riwayat">{() => <HistoryList />}</ProtectedPage>;
}
