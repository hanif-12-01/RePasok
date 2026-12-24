"use client";

import { useRef } from "react";

import styles from "./hero.module.css";

type Props = { items: { href: string; label: string }[]; current: string };

/** Menu layar kecil. <details> bawaan; ditutup lagi setelah tautan dipilih atau Escape ditekan. */
export function MobileMenu({ items, current }: Props) {
  const menu = useRef<HTMLDetailsElement>(null);
  return (
    <details
      ref={menu}
      className={styles.menu}
      onClick={(event) => {
        if ((event.target as HTMLElement).closest("a")) event.currentTarget.open = false;
      }}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !menu.current?.open) return;
        menu.current.open = false;
        menu.current.querySelector("summary")?.focus();
      }}
    >
      <summary>Menu</summary>
      <nav aria-label="Navigasi ponsel">
        {items.map((item) => (
          <a key={item.href} href={item.href} aria-current={item.href === `#${current}` ? "location" : undefined}>
            {item.label}
          </a>
        ))}
      </nav>
    </details>
  );
}
