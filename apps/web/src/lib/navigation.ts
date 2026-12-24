import type { Role } from "@/lib/types";

export const HOME: Record<Role, string> = { DISTRIBUTOR: "/antrean", STORE: "/usulan" };

export const NAV_ITEMS: Record<Role, ReadonlyArray<{ href: string; label: string }>> = {
  DISTRIBUTOR: [
    { href: "/antrean", label: "Antrean" },
    { href: "/usulan", label: "Usulan" },
    { href: "/riwayat", label: "Riwayat" },
  ],
  STORE: [
    { href: "/usulan", label: "Usulan" },
    { href: "/kondisi-toko", label: "Kondisi toko" },
    { href: "/riwayat", label: "Riwayat" },
  ],
};

/** Tujuan setelah masuk. Hanya layar aplikasi yang diterima, jadi tautan luar tidak bisa disisipkan. */
export function afterLogin(requested: string | null, role: Role): string {
  const allowed = /^\/(antrean|kondisi-toko|riwayat|(analisis|usulan|pengesahan)(\/[\w-]+)?)$/;
  return requested && allowed.test(requested) ? requested : HOME[role];
}
