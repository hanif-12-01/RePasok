"use client";

import { ProtectedPage } from "@/components/ProtectedPage";
import { StoreScreen } from "@/screens/StoreScreen";

export default function KondisiTokoPage() {
  return (
    <ProtectedPage title="Kondisi toko" role="STORE">
      {() => <StoreScreen />}
    </ProtectedPage>
  );
}
