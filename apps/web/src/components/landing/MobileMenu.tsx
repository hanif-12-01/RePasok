"use client";

import styles from "./hero.module.css";

/** Menu layar kecil. <details> bawaan; ditutup lagi setelah tautan dipilih. */
export function MobileMenu({ items }: { items: { href: string; label: string }[] }) {
  return (
    <details
      className={styles.menu}
      onClick={(event) => {
        if ((event.target as HTMLElement).closest("a")) event.currentTarget.open = false;
      }}
    >
      <summary>Menu</summary>
      <nav aria-label="Navigasi ponsel">
        {items.map((item) => (
          <a key={item.href} href={item.href}>
            {item.label}
          </a>
        ))}
      </nav>
    </details>
  );
}
