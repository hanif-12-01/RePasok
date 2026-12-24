"use client";

import { use } from "react";
import { ProtectedPage } from "@/components/ProtectedPage";
import { AnalysisScreen } from "@/screens/AnalysisScreen";

export default function AnalisisDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const jobId = decodeURIComponent(id);

  return (
    <ProtectedPage title="Analisis agen" role="DISTRIBUTOR">
      {() => <AnalysisScreen key={jobId} jobId={jobId} />}
    </ProtectedPage>
  );
}
