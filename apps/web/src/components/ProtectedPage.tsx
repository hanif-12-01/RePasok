"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { AppShell } from "@/components/AppShell";
import { ErrorNotice } from "@/components/Notice";
import { setCsrfToken } from "@/lib/api-client";
import { useResource } from "@/lib/hooks";
import type { Me, Role } from "@/lib/types";

/**
 * Penjaga sesi/peran di sisi antarmuka. Otorisasi sebenarnya tetap tugas API.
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

  if (role && me.role !== role) {
    return (
      <AppShell title={title} me={me}>
        <p className="notice notice-warning">
          Layar ini hanya untuk akun {role === "STORE" ? "toko" : "distributor"}.{" "}
          <Link href="/">Buka layar Anda</Link>.
        </p>
      </AppShell>
    );
  }

  return (
    <AppShell title={title} me={me}>
      {children(me)}
    </AppShell>
  );
}
