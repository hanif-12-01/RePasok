"use client";

import { use } from "react";
import { ProtectedPage } from "@/components/ProtectedPage";
import { Unavailable } from "@/components/Unavailable";

export default function UsulanDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);

  return (
    <ProtectedPage title="Tinjau usulan">
      {() => (
        <>
          <p className="muted small id-text">Usulan {decodeURIComponent(id)}</p>
          <Unavailable>
            Nanti: tanggal lama dan baru, dampak untuk toko sendiri, batas jawab, biaya, versi,
            serta keputusan Setuju atau Tolak.
          </Unavailable>
        </>
      )}
    </ProtectedPage>
  );
}
