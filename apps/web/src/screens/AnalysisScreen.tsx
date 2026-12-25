"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ErrorNotice, SuccessNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { ScheduleChange } from "@/components/ScheduleChange";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate, wakeAgent } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDateTime, formatRupiah, formatStore } from "@/lib/format";
import { useAction, usePolling, useResource } from "@/lib/hooks";
import {
  ANALYSIS_STATUS_TEXT,
  describePlan,
  notAllowedText,
  reasonText,
  stageLabel,
  SUPERSEDED_CODE,
  toolLabel,
  type Tone,
} from "@/lib/labels";
import type {
  AnalysisPlan,
  AnalysisStatusPayload,
  DistributorImpact,
  ProposalSummary,
} from "@/lib/types";

function statusTone(status: AnalysisStatusPayload["status"] | undefined): Tone {
  if (status === "COMPLETED") return "ok";
  if (status === "FAILED" || status === "INCOMPLETE") return "bad";
  return status === "CLOSED" || status === "CANCELLED" ? "neutral" : "wait";
}

/** Jawaban singkat "lalu bagaimana?" untuk tiap keadaan tugas. */
type ToolEntry = AnalysisStatusPayload["tools"][number];

/** Panggilan berurutan ke alat yang sama dengan hasil yang sama ditulis satu baris. */
function groupTools(tools: ToolEntry[]): { entry: ToolEntry; times: number }[] {
  const groups: { entry: ToolEntry; times: number }[] = [];
  for (const entry of [...tools].sort((a, b) => a.seq - b.seq)) {
    const last = groups.at(-1);
    if (last && last.entry.tool === entry.tool && last.entry.result_code === entry.result_code) last.times++;
    else groups.push({ entry, times: 1 });
  }
  return groups;
}

function headline(data: AnalysisStatusPayload): string {
  if (data.reason_code === SUPERSEDED_CODE) return "Analisis ini diganti karena ada data baru.";
  if (data.proposal_state === "STALE") return "Usulan dari analisis ini tidak berlaku lagi.";
  if (data.proposal_state === "DRAFT") return "Draf usulan siap ditinjau.";
  if (data.proposal_id) return "Usulan tersedia.";
  switch (data.status) {
    case "QUEUED":
    case "RUNNING":
      return "Agen sedang memeriksa jadwal.";
    case "WAITING_INPUT":
      return "Stok terbaru dari toko dibutuhkan.";
    case "CLOSED":
      return data.reason_code === "BASELINE_ALREADY_SAFE" || data.reason_code === "NO_BASELINE_RISK"
        ? "Jadwal sekarang sudah aman."
        : "Belum ada jadwal pengganti yang aman.";
    case "INCOMPLETE":
    case "FAILED":
      return "Analisis belum menghasilkan usulan.";
    case "CANCELLED":
      return "Analisis dihentikan.";
    default:
      return "Analisis selesai.";
  }
}

/** Dua tanggal yang diusulkan, dibaca dari usulan milik distributor (tanpa angka stok). */
function ProposedChanges({ proposalId }: { proposalId: string }) {
  const proposal = useResource<ProposalSummary<DistributorImpact>>(
    `/proposals/${encodeURIComponent(proposalId)}`
  );
  const impact = proposal.data?.my_impact;
  if (!impact) {
    return (
      <>
        <ErrorNotice error={proposal.error} onRetry={() => void proposal.reload()} />
        {proposal.loading && <p role="status">Memuat tanggal usulan…</p>}
      </>
    );
  }
  return (
    <>
      <ul className="changes">
        {impact.orders.map((order) => (
          <li key={order.order_id}>
            <span>
              <span className="who">{formatStore(order.store_id)}</span>{" "}
              <span className="muted">Pesanan {order.order_id}</span>
            </span>
            <ScheduleChange from={order.current_eta_date} to={order.proposed_eta_date} />
          </li>
        ))}
      </ul>
      <p className="muted">
        Selisih biaya {formatRupiah(impact.cost_change_idr)}. Tanggal ini masih usulan.
      </p>
    </>
  );
}

function AgentPlan({ plan, orderId }: { plan: AnalysisPlan; orderId: string }) {
  const { summary, steps } = describePlan(plan, orderId);
  return (
    <>
      <p>
        <strong>{summary}</strong>
      </p>
      <ol>
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      {plan.not_allowed.map((code) => (
        <p key={code} className="notice">
          {notAllowedText(code)}
        </p>
      ))}
      <p className="muted">
        Instruksi hanya bisa mempersempit pilihan. Syarat kelayakan dan persetujuan tetap berlaku.
      </p>
    </>
  );
}

function Analysis({ jobId }: { jobId: string }) {
  const router = useRouter();
  const path = `/analyses/${encodeURIComponent(jobId)}`;
  const job = useResource<AnalysisStatusPayload>(path);
  const cancel = useAction(job.reload);
  const again = useAction();
  const { data, error, loading, reload } = job;

  const status = data?.status;
  const running = status === "QUEUED" || status === "RUNNING";
  const finished = data !== null && !running && status !== "WAITING_INPUT";
  // WAITING_INPUT ikut dipantau: jawaban toko melahirkan tugas pengganti.
  usePolling(data !== null && !finished, job, APP_CONFIG.analysisPollIntervalMs);

  // Di server tanpa pekerja, analisis yang masih menunggu atau terputus dijalankan dari sini.
  useEffect(() => {
    if (running) wakeAgent({ onlyIfIdle: true });
  }, [running, data]);

  const superseded = data?.reason_code === SUPERSEDED_CODE;
  const staleDraft = data?.proposal_state === "STALE";
  const text = superseded
    ? { label: "Digantikan data baru", detail: "Jadwal tidak berubah." }
    : status
      ? ANALYSIS_STATUS_TEXT[status]
      : undefined;
  const cancellable = running || status === "WAITING_INPUT";
  const canRetry =
    status === "INCOMPLETE" || status === "FAILED" || (status === "CANCELLED" && !superseded);
  const hasProposal = Boolean(data?.proposal_id) && !staleDraft;

  function handleCancel() {
    void cancel.run(
      "cancel",
      async () => {
        await apiMutate("POST", `${path}/cancel`);
        await reload();
      },
      "analisis dihentikan."
    );
  }

  function analyseAgain(orderId: string, instruction: string | null) {
    void again.run("again", async () => {
      const next = await apiMutate<{ job_id: string }>("POST", "/analyses", {
        order_id: orderId,
        goal: instruction ?? APP_CONFIG.analysisGoal,
      });
      router.push(`/analisis/${encodeURIComponent(next.job_id)}`);
    });
  }

  return (
    <>
      <p>
        <Link href="/antrean">← Kembali ke Antrean pasokan</Link>
      </p>
      <ErrorNotice error={error} onRetry={() => void reload()} />
      {!data && loading && <p role="status">Memuat status analisis…</p>}

      {data && (
        <>
          {data.model_mode === "MOCK" && (
            <p className="notice">
              <StatusBadge label="Model tiruan (MOCK)" tone="wait" /> Hasil uji, bukan keputusan
              Gemini.
            </p>
          )}

          <section className="card" aria-labelledby="judul-status">
            <div className="card-head">
              <h2 id="judul-status">Pesanan {data.order_id}</h2>
              <StatusBadge label={text?.label ?? data.status} tone={statusTone(status)} />
            </div>
            <div role="status">
              <p>
                <strong>{headline(data)}</strong> {text?.detail}
              </p>
              {data.reason_code && <p>Alasan: {reasonText(data.reason_code)}</p>}
              {data.pending_inputs.length > 0 && (
                <ul>
                  {data.pending_inputs.map((input) => (
                    <li key={input.store_id}>
                      {formatStore(input.store_id)}: {reasonText(input.reason_code)}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            {running && <p className="muted">Status diperbarui otomatis setiap 2 detik.</p>}

            {hasProposal && data.proposal_id && <ProposedChanges proposalId={data.proposal_id} />}

            {(superseded || staleDraft) && (
              <p className="notice">
                {staleDraft
                  ? "Data berubah setelah usulan dibuat, jadi usulan lama tidak bisa dipakai. "
                  : "Data baru masuk, jadi analisis ini diganti. "}
                {data.replacement_job_id && (
                  <Link href={`/analisis/${encodeURIComponent(data.replacement_job_id)}`}>
                    Buka analisis terbaru
                  </Link>
                )}
              </p>
            )}
            <ErrorNotice error={again.error} mutation />
            <ErrorNotice error={cancel.error} mutation />
            <SuccessNotice message={cancel.notice} />
            <div className="actions">
              {hasProposal && data.proposal_id && (
                <Link className="button primary" href={`/usulan/${encodeURIComponent(data.proposal_id)}`}>
                  {data.proposal_state === "DRAFT" ? "Tinjau draf usulan" : "Buka usulan"}
                </Link>
              )}
              {canRetry && (
                <button
                  type="button"
                  className="primary"
                  onClick={() => analyseAgain(data.order_id, data.instruction)}
                  disabled={again.busy !== null}
                >
                  {again.busy ? "Mengirim…" : "Coba analisis lagi"}
                </button>
              )}
              <button type="button" onClick={() => void reload()} disabled={loading && !running}>
                Muat ulang status
              </button>
              {cancellable && (
                <button type="button" onClick={handleCancel} disabled={cancel.busy !== null}>
                  {cancel.busy ? "Membatalkan…" : "Hentikan analisis"}
                </button>
              )}
            </div>
          </section>

          {data.instruction && (
            <section className="card" aria-labelledby="judul-rencana">
              <h2 id="judul-rencana">Rencana agen</h2>
              <p className="muted">Instruksi Anda: “{data.instruction}”</p>
              {data.plan ? (
                <AgentPlan plan={data.plan} orderId={data.order_id} />
              ) : (
                <p>
                  {running ? "Agen sedang membaca instruksi…" : "Agen belum sempat menyusun rencana."}
                </p>
              )}
            </section>
          )}

          <details className="card" open>
            <summary>
              <h2>Jejak tindakan agen</h2>
            </summary>
            {data.tools.length === 0 ? (
              <p>Belum ada alat yang tercatat.</p>
            ) : (
              <ol className="events">
                {groupTools(data.tools).map(({ entry, times }) => (
                  <li key={entry.seq}>
                    <time dateTime={entry.occurred_at}>{formatDateTime(entry.occurred_at)}</time>
                    <span>
                      <strong>
                        {toolLabel(entry.tool)}
                        {times > 1 && ` (${times} kali)`}
                      </strong>{" "}
                      <code>{entry.tool}</code>
                    </span>
                    <span>
                      Hasil:{" "}
                      {entry.result_code === "OK" ? "Berhasil" : reasonText(entry.result_code)}
                    </span>
                  </li>
                ))}
              </ol>
            )}
            {data.stage && <p className="muted">Tahap terakhir tercatat: {stageLabel(data.stage)}</p>}
          </details>
        </>
      )}
    </>
  );
}

export function AnalysisScreen({ jobId }: { jobId: string }) {
  return (
    <ProtectedPage title="Analisis agen" role="DISTRIBUTOR">
      {() => <Analysis key={jobId} jobId={jobId} />}
    </ProtectedPage>
  );
}
