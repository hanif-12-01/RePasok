"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { AppShell } from "@/components/AppShell";
import { ErrorNotice } from "@/components/Notice";
import { setCsrfToken } from "@/lib/api-client";
import { useResource } from "@/lib/hooks";
import { HOME } from "@/lib/navigation";
import type { Me, Role } from "@/lib/types";

/**
 * Penjaga sesi dan peran di sisi antarmuka. Otorisasi sebenarnya tetap tugas API.
 * 401 diarahkan ke /login oleh klien HTTP.
 */
export function ProtectedPage({
  title,
  role,
  children,
}: {
  title: string;
  role?: Role;
  children: (me: Me) => ReactNode;
}) {
  const session = useResource<Me>("/auth/me");
  const me = session.data;

  if (!me) {
    return (
      <AppShell title={title}>
        {session.error && session.error.status !== 401 ? (
          <ErrorNotice error={session.error} onRetry={() => void session.reload()} />
        ) : (
          <p role="status">Memeriksa sesi…</p>
        )}
      </AppShell>
    );
  }

  // Idempoten; dipasang saat render agar ada sebelum anak bisa memicu aksi.
  setCsrfToken(me.csrf_token);

  return (
    <AppShell title={title} me={me}>
      {role && me.role !== role ? (
        <p className="notice">
          Layar ini hanya untuk akun {role === "STORE" ? "toko" : "distributor"}.{" "}
          <Link href={HOME[me.role]}>Buka layar Anda</Link>.
        </p>
      ) : (
        children(me)
      )}
    </AppShell>
  );
}
