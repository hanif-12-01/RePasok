import type { Metadata } from "next";
import { ProposalScreen } from "@/screens/ProposalScreen";

export const metadata: Metadata = { title: "Tinjau usulan | RePasok" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ProposalScreen proposalId={id} />;
}
