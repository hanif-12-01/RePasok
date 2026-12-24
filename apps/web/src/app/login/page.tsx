import type { Metadata } from "next";
import { LoginScreen } from "@/screens/LoginScreen";

export const metadata: Metadata = { title: "Masuk | RePasok" };

export default function Page() {
  return <LoginScreen />;
}
