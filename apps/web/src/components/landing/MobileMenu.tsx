"use client";

import styles from "@/app/landing.module.css";

/** Menu layar kecil. <details> bawaan; ditutup lagi setelah tautan dipilih. */
export function MobileMenu() {
  return (
    <details
      className={styles.menu}
      onClick={(event) => {
        if ((event.target as HTMLElement).closest("a")) event.currentTarget.open = false;
      }}
    >
      <summary>Menu</summary>
      <nav aria-label="Navigasi ponsel">
        <a href="#cara-kerja">Cara kerja</a>
        <a href="#teknologi">Teknologi</a>
        <span className={styles.soon}>
          Masuk <small>segera</small>
        </span>
      </nav>
    </details>
  );
}
