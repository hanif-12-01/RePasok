import Link from "next/link";
import type { ReactNode } from "react";
import { StatusBadge } from "@/components/StatusBadge";

const NAV_ITEMS = [
  { href: "/", label: "Beranda" },
  { href: "/kondisi-toko", label: "1. Kondisi toko" },
  { href: "/antrean", label: "2. Antrean pasokan" },
  { href: "/analisis/contoh", label: "3. Analisis agen" },
  { href: "/usulan/contoh", label: "4. Tinjau usulan" },
  { href: "/pengesahan/contoh", label: "5. Pengesahan" },
  { href: "/riwayat", label: "6. Riwayat" },
] as const;

export function AppShell({
  title,
  screenLabel,
  children,
}: {
  title: string;
  screenLabel: string;
  children: ReactNode;
}) {
  return (
    <div className="shell">
      <header className="shell-header">
        <p className="brand">RePasok — {screenLabel}</p>
        <nav aria-label="Navigasi kerangka layar">
          <ul className="nav-list">
            {NAV_ITEMS.map((item) => (
              <li key={item.href}>
                <Link href={item.href}>{item.label}</Link>
              </li>
            ))}
          </ul>
        </nav>
      </header>

      <div className="scaffold-banner" role="note">
        <StatusBadge label="KERANGKA AWAL — BELUM TERHUBUNG" />{" "}
        Layar ini adalah placeholder struktur sesuai Draf Teknis 0.1. Belum terhubung
        ke sesi autentikasi, API FastAPI, basis data PostgreSQL, maupun agen Gemini.
      </div>

      <main>
        <h1>{title}</h1>
        {children}
      </main>
    </div>
  );
}
