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

/**
 * Satu aksi ubah data pada satu waktu. Pada 409, `onConflict` memuat data
 * terbaru lalu pengguna diberi tahu.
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
      if (apiError.status === 409 && onConflict) {
        const reloaded = await onConflict();
        setError(
          new ApiClientError(409, {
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
