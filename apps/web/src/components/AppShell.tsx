"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import "@/components/app.css";
import { Logo } from "@/components/Logo";
import { ErrorNotice } from "@/components/Notice";
import { apiMutate } from "@/lib/api-client";
import { appFont } from "@/lib/font";
import { formatStore } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { HOME, NAV_ITEMS } from "@/lib/navigation";
import type { Me } from "@/lib/types";

export function AppShell({ title, me, children }: { title: string; me?: Me; children: ReactNode }) {
  const pathname = usePathname();
  const logout = useAction();

  function handleLogout() {
    void logout.run("logout", async () => {
      await apiMutate("POST", "/auth/logout");
      window.location.assign("/login");
    });
  }

  return (
    <div className={`app ${appFont.className}`} data-role={me?.role}>
      <a className="skip-link" href="#konten">
        Lewati ke konten
      </a>
      <header>
        <div className="bar">
          <Link href={me ? HOME[me.role] : "/"} className="brand">
            <Logo on={me ? "dark" : "auto"} />
          </Link>
          {me && (
            <>
              <nav aria-label="Navigasi utama">
                <ul>
                  {NAV_ITEMS[me.role].map((item) => (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        aria-current={
                          pathname === item.href
                            ? "page"
                            : pathname.startsWith(`${item.href}/`)
                              ? "true"
                              : undefined
                        }
                      >
                        {item.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </nav>
              <div className="account">
                <span>{me.store_id ? formatStore(me.store_id) : "Distributor"}</span>
                <button type="button" onClick={handleLogout} disabled={logout.busy !== null}>
                  {logout.busy ? "Keluar…" : "Keluar"}
                </button>
              </div>
            </>
          )}
        </div>
      </header>
      <main id="konten">
        <ErrorNotice error={logout.error} mutation />
        <h1>{title}</h1>
        {children}
      </main>
    </div>
  );
}
