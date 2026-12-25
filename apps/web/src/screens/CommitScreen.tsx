"use client";

import Link from "next/link";
import { ErrorNotice, SuccessNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { ScheduleChange } from "@/components/ScheduleChange";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDate, formatDateTime, formatRupiah, formatStore } from "@/lib/format";
import { useAction, usePolling, useResource } from "@/lib/hooks";
import { PROPOSAL_STATE_TEXT } from "@/lib/labels";
import type { DistributorImpact, ItemList, Order, ProposalSummary } from "@/lib/types";

/** Tanggal dibaca ulang dari pesanan, bukan dari isi usulan. */
function OfficialSchedule({ orderIds }: { orderIds: string[] }) {
  const orders = useResource<ItemList<Order>>("/orders");
  const rows = orders.data?.items.filter((order) => orderIds.includes(order.id)) ?? [];
  return (
    <section className="card" aria-labelledby="judul-resmi">
      <h2 id="judul-resmi">Jadwal resmi sekarang</h2>
      <ErrorNotice error={orders.error} onRetry={() => void orders.reload()} />
      {!orders.data && orders.loading && <p role="status">Memuat jadwal…</p>}
      <dl className="facts">
        {rows.map((order) => (
          <div key={order.id}>
            <dt>
              {formatStore(order.store_id)}, pesanan {order.id}
            </dt>
            <dd>
              <strong>{formatDate(order.slot.eta_date)}</strong>
            </dd>
          </div>
        ))}
      </dl>
      <Link className="button" href="/riwayat">
        Lihat riwayat
      </Link>
    </section>
  );
}

function CommitDetail({ proposalId }: { proposalId: string }) {
  const path = `/proposals/${encodeURIComponent(proposalId)}`;
  const resource = useResource<ProposalSummary<DistributorImpact>>(path);
  const { data, error, loading, reload } = resource;
  const commit = useAction(reload);
  usePolling(
    commit.busy === null && (data?.state === "PENDING" || data?.state === "READY"),
    resource,
    APP_CONFIG.proposalPollIntervalMs
  );

  function handleCommit(revision: number) {
    void commit.run(
      "commit",
      async () => {
        await apiMutate("POST", `${path}/commit`, { revision });
        await reload();
      },
      "pertukaran disahkan."
    );
  }

  if (!data) {
    return (
      <>
        <ErrorNotice error={error} onRetry={() => void reload()} />
        {loading && <p role="status">Memuat usulan…</p>}
      </>
    );
  }

  const text = PROPOSAL_STATE_TEXT[data.state];
  const { orders } = data.my_impact;
  return (
    <>
      <p>
        <Link href={`/usulan/${encodeURIComponent(proposalId)}`}>← Kembali ke usulan</Link>
      </p>
      <ErrorNotice error={error} onRetry={() => void reload()} />
      <div role="status" className="state">
        <StatusBadge label={text.label} tone={text.tone} />
        <p>{text.detail.DISTRIBUTOR}</p>
      </div>
      <SuccessNotice message={commit.notice} />
      {data.state !== "COMMITTED" && <ErrorNotice error={commit.error} mutation />}

      <section className="card" aria-labelledby="judul-setuju">
        <h2 id="judul-setuju">
          {data.state === "COMMITTED" ? "Ringkasan pertukaran" : "Periksa sebelum mengesahkan"}
        </h2>
        <ul className="checks">
          {orders.map((order) => (
            <li key={order.order_id} data-done={order.decision === "APPROVE"}>
              <strong>{formatStore(order.store_id)}</strong>, pesanan {order.order_id}:{" "}
              {order.decision === "APPROVE"
                ? "setuju"
                : order.decision === "REJECT"
                  ? "menolak"
                  : "belum menjawab"}
              <br />
              <ScheduleChange from={order.current_eta_date} to={order.proposed_eta_date} />
            </li>
          ))}
        </ul>
        <p>Selisih biaya {formatRupiah(data.my_impact.cost_change_idr)}.</p>
        <p className="muted">
          Versi usulan {data.revision}
          {data.expires_at && data.state !== "COMMITTED"
            ? `, berlaku sampai ${formatDateTime(data.expires_at)}`
            : ""}
          .
        </p>
        {data.state === "READY" && (
          <p className="muted">
            Saat Anda mengesahkan, server memeriksa ulang data, batas waktu, dan persetujuan.
          </p>
        )}
        {(data.state === "READY" || data.state === "PENDING") && (
          <>
            <button
              type="button"
              className="primary"
              disabled={data.state !== "READY" || commit.busy !== null}
              onClick={() => handleCommit(data.revision)}
            >
              {commit.busy ? "Mengesahkan…" : "Sahkan pertukaran"}
            </button>
            {data.state === "PENDING" && <p className="muted">Aktif setelah kedua toko setuju.</p>}
          </>
        )}
        {data.state === "DRAFT" && (
          <Link className="button" href={`/usulan/${encodeURIComponent(proposalId)}`}>
            Kirim usulan ke toko dahulu
          </Link>
        )}
      </section>

      {data.state === "COMMITTED" && (
        <OfficialSchedule orderIds={orders.map((order) => order.order_id)} />
      )}
    </>
  );
}

export function CommitScreen({ proposalId }: { proposalId: string }) {
  return (
    <ProtectedPage title="Pengesahan" role="DISTRIBUTOR">
      {() => <CommitDetail key={proposalId} proposalId={proposalId} />}
    </ProtectedPage>
  );
}
