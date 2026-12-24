"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ErrorNotice, SuccessNotice } from "@/components/Notice";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDateTime } from "@/lib/format";
import { useAction, useResource } from "@/lib/hooks";
import {
  ANALYSIS_STATUS_TEXT,
  reasonText,
  stageLabel,
  SUPERSEDED_CODE,
  toolLabel,
} from "@/lib/labels";
import type { AnalysisStatusPayload } from "@/lib/types";

export function AnalysisScreen({ jobId }: { jobId: string }) {
  const router = useRouter();
  const path = `/analyses/${encodeURIComponent(jobId)}`;
  const job = useResource<AnalysisStatusPayload>(path);
  const cancel = useAction(job.reload);
  const replacement = useAction();
  const { data, error, loading, reload } = job;

  const status = data?.status;
  const running = status === "QUEUED" || status === "RUNNING";
  // Gangguan sementara tetap dicoba lagi; 4xx/501 berhenti sampai pengguna memuat ulang.
  const retryable =
    !error || error.status === 0 || (error.status >= 500 && error.status !== 501);

  // Jadwalkan GET berikutnya hanya setelah yang sebelumnya selesai.
  useEffect(() => {
    if (!running || !retryable || loading) return;
    const timer = setTimeout(() => void reload(), APP_CONFIG.analysisPollIntervalMs);
    return () => clearTimeout(timer);
  }, [running, retryable, loading, reload]);

  const superseded = data?.reason_code === SUPERSEDED_CODE;
  const staleDraft = data?.proposal_state === "STALE";
  const text = superseded
    ? { label: "Digantikan data baru", detail: "Jadwal tidak berubah." }
    : status
      ? ANALYSIS_STATUS_TEXT[status]
      : undefined;
  const cancellable = running || status === "WAITING_INPUT";
  const needsNextStep =
    status === "INCOMPLETE" ||
    data?.reason_code === "NO_SAFE_CANDIDATE" ||
    data?.reason_code === "NO_ELIGIBLE_CANDIDATE";

  function handleCancel() {
    void cancel.run(
      "cancel",
      async () => {
        await apiMutate("POST", `${path}/cancel`);
        await reload();
      },
      "Permintaan pembatalan diterima server."
    );
  }

  // Server mengembalikan tugas aktif yang sama untuk pesanan, tujuan, dan data yang sama.
  function openReplacement(order: string) {
    void replacement.run("open", async () => {
      const next = await apiMutate<{ job_id: string }>("POST", "/analyses", {
        order_id: order,
        goal: APP_CONFIG.analysisGoal,
      });
      router.push(`/analisis/${encodeURIComponent(next.job_id)}`);
    });
  }

  return (
    <>
      <p>
        <Link href="/antrean">← Kembali ke Antrean pasokan</Link>
      </p>
      <p className="muted small id-text">Tugas {jobId}</p>
      <ErrorNotice error={error} onRetry={() => void reload()} />
      {!data && loading && <p role="status">Memuat status analisis…</p>}

      {data && (
        <>
          <section className="card" aria-labelledby="judul-status">
            <h2 id="judul-status">Status</h2>
            <div role="status">
              <p>
                <StatusBadge label={text?.label ?? data.status} />
              </p>
              {text && <p>{text.detail}</p>}
              {data.reason_code && (
                <p>
                  Alasan: {reasonText(data.reason_code)}{" "}
                  <span className="muted small">({data.reason_code})</span>
                </p>
              )}
              {data.stage && (
                <p className="muted small">Tahap terakhir tercatat: {stageLabel(data.stage)}</p>
              )}
            </div>
            {running && (
              <p className="muted small">Status diperbarui otomatis setiap 2 detik.</p>
            )}
            {(superseded || staleDraft) && (
              <div className="notice">
                <p>
                  {staleDraft
                    ? "Usulan dari analisis ini sudah tidak berlaku karena data berubah. Jadwal tidak berubah."
                    : "Sistem sudah mengantrekan analisis baru dengan data terbaru."}
                </p>
                <ErrorNotice error={replacement.error} mutation />
                <button
                  type="button"
                  onClick={() => openReplacement(data.order_id)}
                  disabled={replacement.busy !== null}
                >
                  {replacement.busy ? "Membuka…" : "Buka analisis baru"}
                </button>
                <p className="small muted">
                  Bila analisis pengganti sudah selesai, tombol ini memulai analisis baru.
                </p>
              </div>
            )}
            {needsNextStep && (
              <p>
                Langkah berikutnya: perbarui jadwal pasokan atau pertahankan jadwal saat ini.
              </p>
            )}
            {data.proposal_id && (
              <p>
                <Link href={`/usulan/${encodeURIComponent(data.proposal_id)}`}>
                  Lihat usulan {data.proposal_id}
                </Link>{" "}
                (layar tinjauan belum tersedia)
              </p>
            )}
            <ErrorNotice error={cancel.error} mutation />
            <SuccessNotice message={cancel.notice} />
            <div className="button-row">
              <button
                type="button"
                className="button-secondary"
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

          <section className="card" aria-labelledby="judul-log">
            <h2 id="judul-log">Aktivitas alat</h2>
            {data.tools.length === 0 ? (
              <p>Belum ada alat yang tercatat.</p>
            ) : (
              <ol className="tool-log">
                {[...data.tools]
                  .sort((a, b) => a.seq - b.seq)
                  .map((entry) => (
                    <li key={entry.seq}>
                      <strong>{toolLabel(entry.tool)}</strong>{" "}
                      <span className="muted small">({entry.tool})</span>
                      <br />
                      <span className="small">
                        Hasil:{" "}
                        {entry.result_code === "OK"
                          ? "Berhasil"
                          : `${reasonText(entry.result_code)} (${entry.result_code})`}{" "}
                        · {formatDateTime(entry.occurred_at)}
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
