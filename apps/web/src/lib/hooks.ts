"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiClientError, apiGet, toApiError } from "@/lib/api-client";

/** GET dengan muat ulang. Data lama tetap tampil selama memuat ulang. */
export function useResource<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [loading, setLoading] = useState(true);
  const latest = useRef(0);

  const reload = useCallback(async (): Promise<boolean> => {
    const request = ++latest.current;
    setLoading(true);
    try {
      const result = await apiGet<T>(path);
      if (request === latest.current) {
        setData(result);
        setError(null);
        setLoading(false);
      }
      return true;
    } catch (caught) {
      if (request === latest.current) {
        setError(toApiError(caught));
        setLoading(false);
      }
      return false;
    }
  }, [path]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, error, loading, reload };
}

/** Muat ulang berkala selama `active`. GET berikutnya dijadwalkan setelah yang sebelumnya selesai. */
export function usePolling(
  active: boolean,
  { error, loading, reload }: Pick<ReturnType<typeof useResource>, "error" | "loading" | "reload">,
  intervalMs: number
) {
  // Gangguan sementara dicoba lagi; 4xx berhenti sampai pengguna memuat ulang.
  const retryable = !error || error.status === 0 || error.status >= 500;
  useEffect(() => {
    if (!active || !retryable || loading) return;
    const timer = setTimeout(() => void reload(), intervalMs);
    return () => clearTimeout(timer);
  }, [active, retryable, loading, reload, intervalMs]);
}

/**
 * Satu aksi ubah data pada satu waktu. Bila data sudah berubah (409/410) atau hasilnya
 * belum pasti (jaringan/5xx), `onConflict` memuat keadaan terbaru dari server.
 */
export function useAction(onConflict?: () => Promise<boolean>) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const running = useRef(false);

  async function run(
    id: string,
    action: () => Promise<void>,
    successMessage?: string
  ): Promise<boolean> {
    if (running.current) return false;
    running.current = true;
    setBusy(id);
    setError(null);
    setNotice(null);
    try {
      await action();
      if (successMessage) setNotice(successMessage);
      return true;
    } catch (caught) {
      const apiError = toApiError(caught);
      const changed = apiError.status === 409 || apiError.status === 410;
      const reloaded = onConflict && (changed || apiError.outcomeUnknown) ? await onConflict() : null;
      if (changed && reloaded !== null) {
        setError(
          new ApiClientError(apiError.status, {
            ...apiError.payload,
            message: `${apiError.message} ${
              reloaded
                ? "Data terbaru sudah dimuat. Periksa lalu ulangi bila masih perlu."
                : "Data terbaru gagal dimuat. Muat ulang halaman sebelum mengulang."
            }`,
          })
        );
      } else {
        setError(apiError);
      }
      return false;
    } finally {
      running.current = false;
      setBusy(null);
    }
  }

  return { busy, error, notice, run };
}
