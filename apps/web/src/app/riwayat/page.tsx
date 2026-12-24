import type { Metadata } from "next";
import { HistoryScreen } from "@/screens/HistoryScreen";

export const metadata: Metadata = { title: "Riwayat | RePasok" };

export default function Page() {
  return <HistoryScreen />;
}
