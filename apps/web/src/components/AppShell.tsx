"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { ErrorNotice } from "@/components/Notice";
import { apiMutate } from "@/lib/api-client";
import { useAction } from "@/lib/hooks";
import type { Me, Role } from "@/lib/types";

const NAV_ITEMS: Record<Role, ReadonlyArray<{ href: string; label: string }>> = {
  STORE: [
    { href: "/kondisi-toko", label: "Kondisi toko" },
    { href: "/riwayat", label: "Riwayat" },
  ],
  DISTRIBUTOR: [
    { href: "/antrean", label: "Antrean pasokan" },
    { href: "/riwayat", label: "Riwayat" },
  ],
};

export function AppShell({
  title,
  me,
  children,
}: {
  title: string;
  me?: Me;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const logout = useAction();

  function handleLogout() {
    void logout.run("logout", async () => {
      await apiMutate("POST", "/auth/logout");
      window.location.assign("/login");
    });
  }

  return (
    <div className="shell">
      <a className="skip-link" href="#konten">
        Lewati ke konten
      </a>
      <header className="shell-header">
        <div className="header-row">
          <p className="brand">RePasok</p>
          {me && (
            <button
              type="button"
              className="button-secondary"
              onClick={handleLogout}
              disabled={logout.busy !== null}
            >
              {logout.busy ? "Keluar…" : "Keluar"}
            </button>
          )}
        </div>
        {me && (
          <>
            <p className="muted small">
              {me.role === "STORE" ? `Akun toko ${me.store_id ?? ""}` : "Akun distributor"}
            </p>
            <nav aria-label="Navigasi utama">
              <ul className="nav-list">
                {NAV_ITEMS[me.role].map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-current={pathname === item.href ? "page" : undefined}
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          </>
        )}
      </header>

      <main id="konten">
        <ErrorNotice error={logout.error} mutation />
        <h1>{title}</h1>
        {children}
      </main>
    </div>
  );
}
