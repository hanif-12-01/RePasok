import type { Metadata } from "next";
import { CommitScreen } from "@/screens/CommitScreen";

export const metadata: Metadata = { title: "Pengesahan | RePasok" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <CommitScreen proposalId={id} />;
}
