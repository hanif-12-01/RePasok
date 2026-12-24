"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorNotice, SuccessNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { ScheduleChange } from "@/components/ScheduleChange";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDateTime, formatRupiah, formatStore } from "@/lib/format";
import { useAction, usePolling, useResource } from "@/lib/hooks";
import { PROPOSAL_STATE_TEXT, reasonText } from "@/lib/labels";
import type {
  DecisionChoice,
  DistributorImpact,
  ProposalSummary,
  Role,
  StoreImpact,
  StoreProjection,
} from "@/lib/types";

const CHOICE_LABELS: Record<DecisionChoice, string> = { APPROVE: "Setuju", REJECT: "Menolak" };

function projectionText(row: StoreProjection, unit: string): string {
  const problems = [
    row.total_shortage > 0 && `kurang ${row.total_shortage} ${unit}`,
    row.peak_excess > 0 && `${row.peak_excess} ${unit} melebihi rak`,
  ].filter(Boolean);
  return problems.length > 0 ? problems.join(", ") : "aman";
}

function StoreView({
  proposal,
  impact,
  reload,
}: {
  proposal: ProposalSummary;
  impact: StoreImpact;
  reload: () => Promise<boolean>;
}) {
  const [asking, setAsking] = useState<DecisionChoice | null>(null);
  const decide = useAction(reload);
  const canDecide = proposal.state === "PENDING" && impact.my_choice === null;

  function send(choice: DecisionChoice) {
    void decide
      .run(
        "decide",
        async () => {
          await apiMutate("POST", `/proposals/${encodeURIComponent(proposal.proposal_id)}/decisions`, {
            revision: proposal.revision,
            choice,
          });
          await reload();
        },
        "keputusan Anda tersimpan."
      )
      .then(() => setAsking(null));
  }

  return (
    <>
      <section className="card" aria-labelledby="judul-jadwal">
        <h2 id="judul-jadwal">
          {impact.sku} · {impact.qty} {impact.unit}
        </h2>
        <p className="big">
          <ScheduleChange from={impact.current_eta_date} to={impact.proposed_eta_date} />
        </p>
        <p>
          {impact.cost_change_idr === 0
            ? "Biaya kirim tidak berubah."
            : `Biaya kirim berubah ${formatRupiah(impact.cost_change_idr)}.`}
        </p>
        <table>
          <caption>Perkiraan stok toko Anda selama tujuh hari</caption>
          <thead>
            <tr>
              <th scope="col">Bila kiriman</th>
              <th scope="col">Jadwal sekarang</th>
              <th scope="col">Jadwal usulan</th>
            </tr>
          </thead>
          <tbody>
            {impact.projection.baseline.map((row, index) => (
              <tr key={row.late_days}>
                <th scope="row">
                  {row.late_days === 0 ? "tepat waktu" : `terlambat ${row.late_days} hari`}
                </th>
                <td>{projectionText(row, impact.unit)}</td>
                <td>{projectionText(impact.projection.proposed[index], impact.unit)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card" aria-labelledby="judul-keputusan">
        <h2 id="judul-keputusan">Keputusan Anda</h2>
        <ErrorNotice error={decide.error} mutation />
        <SuccessNotice message={decide.notice} />
        {impact.my_choice && (
          <p>
            Anda sudah menjawab: <strong>{CHOICE_LABELS[impact.my_choice]}</strong>.
          </p>
        )}
        {!canDecide && !impact.my_choice && <p>Usulan ini sudah tidak bisa dijawab.</p>}
        {canDecide && !asking && (
          <>
            {proposal.expires_at && (
              <p>Jawab sebelum {formatDateTime(proposal.expires_at)}. Tanpa jawaban, jadwal awal tetap.</p>
            )}
            <div className="actions">
              <button type="button" className="primary" onClick={() => setAsking("APPROVE")}>
                Setuju
              </button>
              <button type="button" onClick={() => setAsking("REJECT")}>
                Tolak
              </button>
            </div>
          </>
        )}
        {canDecide && asking && (
          <div role="group" aria-label="Konfirmasi keputusan">
            <p>
              {asking === "APPROVE"
                ? "Setuju dengan tanggal baru? "
                : "Tolak usulan ini? Usulan berhenti untuk semua pihak. "}
              Jawaban tidak bisa diubah.
            </p>
            <div className="actions">
              <button
                type="button"
                className="primary"
                autoFocus
                disabled={decide.busy !== null}
                onClick={() => send(asking)}
              >
                {decide.busy ? "Mengirim…" : asking === "APPROVE" ? "Ya, setuju" : "Ya, tolak"}
              </button>
              <button type="button" disabled={decide.busy !== null} onClick={() => setAsking(null)}>
                Kembali
              </button>
            </div>
          </div>
        )}
      </section>
    </>
  );
}

function DistributorView({
  proposal,
  impact,
  reload,
}: {
  proposal: ProposalSummary;
  impact: DistributorImpact;
  reload: () => Promise<boolean>;
}) {
  const publish = useAction(reload);
  const analysis = `/analisis/${encodeURIComponent(impact.job_id)}`;

  function handlePublish() {
    void publish.run(
      "publish",
      async () => {
        await apiMutate("POST", `/proposals/${encodeURIComponent(proposal.proposal_id)}/publish`, {
          revision: proposal.revision,
        });
        await reload();
      },
      "usulan dikirim ke kedua toko."
    );
  }

  return (
    <>
      <section className="card" aria-labelledby="judul-jadwal">
        <h2 id="judul-jadwal">Pertukaran yang diusulkan</h2>
        <dl className="facts">
          {impact.orders.map((order) => (
            <div key={order.order_id}>
              <dt>
                {formatStore(order.store_id)}, pesanan {order.order_id}
              </dt>
              <dd>
                <ScheduleChange from={order.current_eta_date} to={order.proposed_eta_date} />
                {proposal.state !== "DRAFT" && (
                  <span className="muted">
                    {" "}
                    · {order.decision ? CHOICE_LABELS[order.decision] : "Belum menjawab"}
                  </span>
                )}
              </dd>
            </div>
          ))}
          <div>
            <dt>Selisih biaya</dt>
            <dd>{formatRupiah(impact.cost_change_idr)}</dd>
          </div>
        </dl>
        {impact.reason_code && <p>{reasonText(impact.reason_code)}</p>}
        <p>
          <Link href={analysis}>Lihat jejak analisis</Link>
        </p>
      </section>

      <section className="card" aria-labelledby="judul-langkah">
        <h2 id="judul-langkah">Langkah berikutnya</h2>
        <ErrorNotice error={publish.error} mutation />
        <SuccessNotice message={publish.notice} />
        {proposal.state === "DRAFT" && (
          <>
            <p>Setelah dikirim, kedua pesanan ditahan sampai usulan selesai.</p>
            <button
              type="button"
              className="primary"
              onClick={handlePublish}
              disabled={publish.busy !== null}
            >
              {publish.busy ? "Mengirim…" : "Kirim ke kedua toko"}
            </button>
          </>
        )}
        {proposal.state === "PENDING" && (
          <p>
            Menunggu jawaban toko
            {proposal.expires_at ? ` sampai ${formatDateTime(proposal.expires_at)}` : ""}. Halaman ini
            diperbarui otomatis.
          </p>
        )}
        {proposal.state === "READY" && (
          <Link
            className="button primary"
            href={`/pengesahan/${encodeURIComponent(proposal.proposal_id)}`}
          >
            Lanjut ke pengesahan
          </Link>
        )}
        {proposal.state === "COMMITTED" && (
          <Link className="button" href="/riwayat">
            Lihat riwayat
          </Link>
        )}
        {proposal.state === "STALE" && (
          <Link className="button primary" href={analysis}>
            Buka analisis pengganti
          </Link>
        )}
        {(proposal.state === "REJECTED" || proposal.state === "EXPIRED") && (
          <Link className="button" href="/antrean">
            Kembali ke antrean
          </Link>
        )}
      </section>
    </>
  );
}

function ProposalDetail({ proposalId, role }: { proposalId: string; role: Role }) {
  const resource = useResource<ProposalSummary>(`/proposals/${encodeURIComponent(proposalId)}`);
  const { data, error, loading, reload } = resource;
  const waiting = data?.state === "PENDING" || data?.state === "READY";
  usePolling(waiting, resource, APP_CONFIG.proposalPollIntervalMs);
  const text = data && PROPOSAL_STATE_TEXT[data.state];

  return (
    <>
      <p>
        <Link href="/usulan">← Semua usulan</Link>
      </p>
      <ErrorNotice error={error} onRetry={() => void reload()} />
      {!data && loading && <p role="status">Memuat usulan…</p>}
      {data && text && (
        <>
          <div role="status" className="state">
            <StatusBadge label={text.label} tone={text.tone} />
            <p>{text.detail[role]}</p>
          </div>
          {"orders" in data.my_impact ? (
            <DistributorView proposal={data} impact={data.my_impact} reload={reload} />
          ) : (
            <StoreView proposal={data} impact={data.my_impact} reload={reload} />
          )}
        </>
      )}
    </>
  );
}

export function ProposalScreen({ proposalId }: { proposalId: string }) {
  return (
    <ProtectedPage title="Tinjau usulan">
      {(me) => <ProposalDetail key={proposalId} proposalId={proposalId} role={me.role} />}
    </ProtectedPage>
  );
}
