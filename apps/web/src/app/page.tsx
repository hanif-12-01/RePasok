import Link from "next/link";
import { AppShell } from "@/components/AppShell";

const SCREENS = [
  {
    href: "/kondisi-toko",
    title: "1. Kondisi toko",
    summary: "Input stok, kapasitas, kebutuhan harian, dan peringatan data >24 jam.",
  },
  {
    href: "/antrean",
    title: "2. Antrean pasokan",
    summary: "Daftar pesanan distributor, status label, batas perubahan, dan pemicu analisis.",
  },
  {
    href: "/analisis/contoh",
    title: "3. Analisis agen",
    summary: "Aktivitas alat tersaring, jumlah kandidat, perbandingan tanggal, dan tombol batal.",
  },
  {
    href: "/usulan/contoh",
    title: "4. Tinjau usulan",
    summary: "Keputusan Setuju/Tolak oleh masing-masing toko dan pemuatan ulang bila revisi berubah.",
  },
  {
    href: "/pengesahan/contoh",
    title: "5. Pengesahan",
    summary: "Ringkasan persetujuan dan aksi 'Sahkan pertukaran' khusus distributor.",
  },
  {
    href: "/riwayat",
    title: "6. Riwayat",
    summary: "Catatan peristiwa berdasarkan waktu, aktor, dan alasan pembatalan sesuai hak akses.",
  },
] as const;

export default function HomePage() {
  return (
    <AppShell title="Kerangka Antarmuka RePasok" screenLabel="Ringkasan">
      <p className="muted">
        Setup awal enam layar utama RePasok (sebelumnya TukarGiliran) dari laporan sumber
        TukarGiliran / Draf Teknis 0.1 (hlm. 2). Seluruh interaksi bisnis menunggu
        penyelesaian asumsi, autentikasi, dan backend.
      </p>
      <section className="card">
        <h2>Peta Layar</h2>
        <ul>
          {SCREENS.map((screen) => (
            <li key={screen.href}>
              <Link href={screen.href}>{screen.title}</Link> — {screen.summary}
            </li>
          ))}
        </ul>
      </section>
    </AppShell>
  );
}
