// Rute uji 3D (tahap B1). Bukan halaman akhir; dipindah ke `/` setelah disetujui tim.
import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import Link from "next/link";

import HeroExperience from "@/components/landing/HeroExperience";
import styles from "@/components/landing/hero3d.module.css";

const font = Plus_Jakarta_Sans({ subsets: ["latin"], display: "swap" });

export const metadata: Metadata = {
  title: "Uji 3D — RePasok",
  robots: { index: false, follow: false },
};

export default function Lab3dPage() {
  return (
    <div className={`${styles.page} ${font.className}`}>
      <header className={styles.header}>
        <Link href="/" className={styles.brand}>RePasok</Link>
        <p className={styles.badge}>Uji 3D · bukan halaman akhir</p>
      </header>
      <main className={styles.hero}>
        <div className={styles.copy}>
          <h1>
            Barang harus tiba <span>sebelum rak kosong.</span>
          </h1>
          <p className={styles.lead}>
            RePasok membantu toko dan distributor menemukan jadwal pasokan yang lebih aman berdasarkan kondisi stok,
            kebutuhan penjualan, dan kapasitas penyimpanan.
          </p>
          <div className={styles.actions}>
            <Link href="/#coba" className={styles.button}>Coba simulasi</Link>
            <Link href="/#cara-kerja" className={styles.ghost}>Lihat cara kerja</Link>
          </div>
        </div>
        <HeroExperience />
      </main>
    </div>
  );
}
