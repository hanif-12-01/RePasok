import { StatusBadge } from "@/components/StatusBadge";

export function Unavailable({ children }: { children: React.ReactNode }) {
  return (
    <section className="card">
      <p>
        <StatusBadge label="BELUM TERSEDIA" />
      </p>
      <p>
        API usulan belum diimplementasikan (menjawab 501). Layar ini belum mengambil atau
        mengubah data apa pun.
      </p>
      <p className="muted">{children}</p>
    </section>
  );
}
