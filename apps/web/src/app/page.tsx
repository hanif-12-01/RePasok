"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ProtectedPage } from "@/components/ProtectedPage";
import type { Role } from "@/lib/types";

function RoleRedirect({ role }: { role: Role }) {
  const router = useRouter();
  useEffect(() => {
    router.replace(role === "STORE" ? "/kondisi-toko" : "/antrean");
  }, [role, router]);
  return <p role="status">Membuka layar Anda…</p>;
}

export default function HomePage() {
  return (
    <ProtectedPage title="RePasok">{(me) => <RoleRedirect role={me.role} />}</ProtectedPage>
  );
}
