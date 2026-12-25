"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ErrorNotice, SuccessNotice } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate, wakeAgent } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDateTime, formatStore } from "@/lib/format";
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
import type { AnalysisPlan, AnalysisStatusPayload } from "@/lib/types";

function statusTone(status: AnalysisStatusPayload["status"] | undefined): Tone {
  if (status === "COMPLETED") return "ok";
  if (status === "FAILED" || status === "INCOMPLETE") return "bad";
  return status === "CLOSED" || status === "CANCELLED" ? "neutral" : "wait";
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
          <section className="card" aria-labelledby="judul-status">
            <h2 id="judul-status">Pesanan {data.order_id}</h2>
            {data.model_mode === "MOCK" && (
              <p>
                <StatusBadge label="Model tiruan (MOCK)" tone="wait" /> Hasil uji, bukan keputusan
                Gemini.
              </p>
            )}
            <div role="status">
              <p>
                <StatusBadge label={text?.label ?? data.status} tone={statusTone(status)} />
              </p>
              {text && <p>{text.detail}</p>}
              {data.reason_code && (
                <p>
                  Alasan: {reasonText(data.reason_code)}
                </p>
              )}
              {data.stage && (
                <p className="muted">Tahap terakhir tercatat: {stageLabel(data.stage)}</p>
              )}
            </div>
            {running && (
              <p className="muted">Status diperbarui otomatis setiap 2 detik.</p>
            )}
            {data.pending_inputs.length > 0 && (
              <ul>
                {data.pending_inputs.map((input) => (
                  <li key={input.store_id}>
                    {formatStore(input.store_id)}: {reasonText(input.reason_code)}
                  </li>
                ))}
              </ul>
            )}
            {(superseded || staleDraft) && (
              <p className="notice">
                {staleDraft
                  ? "Usulan dari analisis ini tidak berlaku lagi karena data berubah. "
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
              {data.proposal_id && !staleDraft && (
                <Link
                  className="button primary"
                  href={`/usulan/${encodeURIComponent(data.proposal_id)}`}
                >
                  Tinjau usulan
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
              <button
                type="button"
                onClick={() => void reload()}
                disabled={loading && !running}
              >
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

          <section className="card" aria-labelledby="judul-log">
            <h2 id="judul-log">Jejak pemeriksaan</h2>
            {data.tools.length === 0 ? (
              <p>Belum ada alat yang tercatat.</p>
            ) : (
              <ol className="events">
                {[...data.tools]
                  .sort((a, b) => a.seq - b.seq)
                  .map((entry) => (
                    <li key={entry.seq}>
                      <time dateTime={entry.occurred_at}>{formatDateTime(entry.occurred_at)}</time>
                      <strong>{toolLabel(entry.tool)}</strong>
                      <span>
                        Hasil:{" "}
                        {entry.result_code === "OK"
                          ? "Berhasil"
                          : reasonText(entry.result_code)}
                      </span>
                    </li>
                  ))}
              </ol>
            )}
          </section>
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
