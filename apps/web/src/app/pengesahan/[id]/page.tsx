"use client";

import { use } from "react";
import { ProtectedPage } from "@/components/ProtectedPage";
import { Unavailable } from "@/components/Unavailable";

export default function PengesahanDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);

  return (
    <ProtectedPage title="Pengesahan" role="DISTRIBUTOR">
      {() => (
        <>
          <p className="muted small id-text">Usulan {decodeURIComponent(id)}</p>
          <Unavailable>
            Nanti: ringkasan persetujuan kedua toko dan tombol “Sahkan pertukaran”.
          </Unavailable>
        </>
      )}
    </ProtectedPage>
  );
}
