"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorNotice, SuccessNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { ScheduleChange } from "@/components/ScheduleChange";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDate, formatDateTime, formatRupiah, formatStore } from "@/lib/format";
import { useAction, usePolling, useResource } from "@/lib/hooks";
import { PROPOSAL_STATE_TEXT, reasonText } from "@/lib/labels";
import type {
  DecisionChoice,
  DistributorImpact,
  ProposalState,
  ProposalSummary,
  Role,
  StoreImpact,
  StoreProjection,
} from "@/lib/types";

const CHOICE_LABELS: Record<DecisionChoice, string> = { APPROVE: "Setuju", REJECT: "Menolak" };
const OPEN: ReadonlySet<ProposalState> = new Set(["DRAFT", "PENDING", "READY"]);

function projectionText(row: StoreProjection, unit: string): string {
  const problems = [
    row.total_shortage > 0 && `kurang ${row.total_shortage} ${unit}`,
    row.peak_excess > 0 && `${row.peak_excess} ${unit} melebihi rak`,
  ].filter(Boolean);
  return problems.length > 0 ? problems.join(", ") : "aman";
}

function dayDifference(from: string, to: string): string {
  const days = Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000);
  if (days === 0) return "Tanggalnya sama.";
  return days < 0 ? `${-days} hari lebih awal.` : `${days} hari lebih lambat.`;
}

/** Satu kalimat dari proyeksi server untuk toko ini saja. */
function stockSummary(impact: StoreImpact): string {
  const { baseline, proposed } = impact.projection;
  const now = baseline.find((row) => row.late_days === 0);
  const next = proposed.find((row) => row.late_days === 0);
  const latest = Math.max(0, ...proposed.map((row) => row.late_days));
  const parts = [];
  if (now && next) {
    parts.push(
      `Bila kiriman tepat waktu: jadwal sekarang ${projectionText(now, impact.unit)}, jadwal usulan ${projectionText(next, impact.unit)}.`
    );
  }
  if (latest > 0) {
    parts.push(
      proposed.every((row) => row.safe)
        ? `Jadwal usulan tetap aman walau terlambat ${latest} hari.`
        : `Jadwal usulan belum aman bila terlambat ${latest} hari.`
    );
  }
  return parts.join(" ");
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
  const open = OPEN.has(proposal.state);
  const committed = proposal.state === "COMMITTED";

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
          {committed
            ? "Tanggal tiba yang disahkan"
            : open
              ? "Usulan tanggal tiba baru"
              : "Usulan lama, tidak dipakai"}
        </h2>
        <p>
          {impact.sku} · {impact.qty} {impact.unit}
        </p>
        <div className="dates">
          <div>
            <small>{committed ? "Sebelumnya" : "Jadwal sekarang"}</small>
            <strong>{formatDate(impact.current_eta_date)}</strong>
          </div>
          <span aria-hidden="true">→</span>
          <div>
            <small>{committed ? "Jadwal resmi" : "Diusulkan"}</small>
            <strong>{formatDate(impact.proposed_eta_date)}</strong>
          </div>
        </div>
        <p>
          {dayDifference(impact.current_eta_date, impact.proposed_eta_date)}{" "}
          {impact.cost_change_idr === 0
            ? "Biaya kirim tidak berubah."
            : `Biaya kirim berubah ${formatRupiah(impact.cost_change_idr)}.`}
        </p>
        <p>
          <strong>Dampak ke stok Anda.</strong> {stockSummary(impact)}
        </p>
        <details>
          <summary>Lihat rincian simulasi</summary>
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
        </details>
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
        {impact.my_choice === "APPROVE" && open && (
          <p>Jadwal resmi masih mengikuti tanggal sekarang hingga distributor mengesahkan.</p>
        )}
        {!canDecide && !impact.my_choice && <p>Usulan ini sudah tidak bisa dijawab.</p>}
        {canDecide && !asking && (
          <>
            {proposal.expires_at && (
              <p>Jawab sebelum {formatDateTime(proposal.expires_at)}. Tanpa jawaban, jadwal awal tetap.</p>
            )}
            <div className="actions">
              <button type="button" className="primary" onClick={() => setAsking("APPROVE")}>
                Setujui jadwal ini
              </button>
              <button type="button" onClick={() => setAsking("REJECT")}>
                Tolak usulan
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

/** Posisi usulan dalam alur persetujuan. Tidak ditampilkan untuk usulan yang gugur. */
function ApprovalSteps({ state }: { state: ProposalState }) {
  const position = { DRAFT: 1, PENDING: 2, READY: 3, COMMITTED: 4 }[state as string];
  if (position === undefined) return null;
  const steps = ["Draf dibuat", "Dikirim ke toko", "Persetujuan toko", "Pengesahan"];
  return (
    <ol className="steps" aria-label="Alur persetujuan">
      {steps.map((label, index) => {
        const status = index < position ? "done" : index === position ? "now" : "next";
        return (
          <li key={label} data-state={status}>
            <strong>{label}</strong>
            {status === "done" ? "Selesai" : status === "now" ? "Giliran sekarang" : "Belum"}
          </li>
        );
      })}
    </ol>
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
      <ApprovalSteps state={proposal.state} />
      <section className="card" aria-labelledby="judul-jadwal">
        <h2 id="judul-jadwal">
          {proposal.state === "COMMITTED"
            ? "Pertukaran yang disahkan"
            : OPEN.has(proposal.state)
              ? "Pertukaran yang diusulkan"
              : "Usulan lama, tidak dipakai"}
        </h2>
        <ul className="changes">
          {impact.orders.map((order) => (
            <li key={order.order_id}>
              <span>
                <span className="who">
                  {formatStore(order.store_id)}, pesanan {order.order_id}
                </span>
                {proposal.state !== "DRAFT" && OPEN.has(proposal.state) && (
                  <span className="muted">
                    {" "}
                    · {order.decision ? CHOICE_LABELS[order.decision] : "Belum menjawab"}
                  </span>
                )}
              </span>
              <ScheduleChange from={order.current_eta_date} to={order.proposed_eta_date} />
            </li>
          ))}
        </ul>
        <p>Selisih biaya {formatRupiah(impact.cost_change_idr)}.</p>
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
