import type { Metadata } from "next";
import { QueueScreen } from "@/screens/QueueScreen";

export const metadata: Metadata = { title: "Antrean pasokan | RePasok" };

export default function Page() {
  return <QueueScreen />;
}
