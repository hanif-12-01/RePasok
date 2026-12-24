"use client";

import { ProtectedPage } from "@/components/ProtectedPage";
import { Unavailable } from "@/components/Unavailable";

export default function RiwayatPage() {
  return (
    <ProtectedPage title="Riwayat perubahan">
      {() => (
        <Unavailable>
          Nanti: peristiwa berdasarkan waktu dan jadwal yang benar-benar tersimpan, sesuai hak
          akses akun.
        </Unavailable>
      )}
    </ProtectedPage>
  );
}
