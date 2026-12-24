"use client";

import type { ApiClientError } from "@/lib/api-client";

export function ErrorNotice({
  error,
  onRetry,
  mutation = false,
}: {
  error: ApiClientError | null;
  onRetry?: () => void;
  /** Kesalahan berasal dari aksi ubah data. */
  mutation?: boolean;
}) {
  if (!error) return null;
  const notImplemented = error.status === 501;

  return (
    <div className="notice notice-error" role="alert">
      <p>
        <strong>{notImplemented ? "Belum tersedia: " : "Gagal: "}</strong>
        {error.message}
      </p>
      {mutation && error.outcomeUnknown && !notImplemented && (
        <p>
          Hasilnya belum pasti. Tekan tombol yang sama tanpa mengubah isian untuk mencoba lagi;
          kunci pengulangan yang sama dipakai.
        </p>
      )}
      <p className="muted small">
        Kode {error.payload.code}
        {error.payload.trace_id ? ` · Jejak ${error.payload.trace_id}` : ""}
      </p>
      {onRetry && (
        <button type="button" className="button-secondary" onClick={onRetry}>
          Coba muat lagi
        </button>
      )}
    </div>
  );
}

/** Wilayah status selalu ada di DOM agar pembaca layar mengumumkan isinya. */
export function SuccessNotice({ message }: { message: string | null }) {
  return (
    <div role="status">
      {message && <p className="notice notice-success">Berhasil: {message}</p>}
    </div>
  );
}

export function Warning({ children }: { children: React.ReactNode }) {
  return (
    <p className="notice notice-warning">
      <strong>Peringatan: </strong>
      {children}
    </p>
  );
}
