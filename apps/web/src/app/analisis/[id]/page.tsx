import type { Metadata } from "next";
import { AnalysisScreen } from "@/screens/AnalysisScreen";

export const metadata: Metadata = { title: "Analisis agen | RePasok" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <AnalysisScreen jobId={id} />;
}
