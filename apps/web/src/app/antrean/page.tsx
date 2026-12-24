"use client";

import { ProtectedPage } from "@/components/ProtectedPage";
import { QueueScreen } from "@/screens/QueueScreen";

export default function AntreanPage() {
  return (
    <ProtectedPage title="Antrean pasokan" role="DISTRIBUTOR">
      {() => <QueueScreen />}
    </ProtectedPage>
  );
}
