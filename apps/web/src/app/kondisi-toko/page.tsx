import type { Metadata } from "next";
import { StoreScreen } from "@/screens/StoreScreen";

export const metadata: Metadata = { title: "Kondisi toko | RePasok" };

export default function Page() {
  return <StoreScreen />;
}
