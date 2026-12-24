import type { Metadata } from "next";
import { ProposalListScreen } from "@/screens/ProposalListScreen";

export const metadata: Metadata = { title: "Usulan | RePasok" };

export default function Page() {
  return <ProposalListScreen />;
}
