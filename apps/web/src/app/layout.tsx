import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "RePasok — Setup Awal",
  description:
    "Kerangka awal aplikasi web RePasok (sebelumnya TukarGiliran) berdasarkan Draf Teknis 0.1.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  );
}
