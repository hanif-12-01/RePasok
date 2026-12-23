// Status selalu menampilkan teks eksplisit agar makna tetap terbaca tanpa warna
// (Draf Teknis 0.1 hlm. 2).
export function StatusBadge({ label }: { label: string }) {
  return <span className="status-badge">{label}</span>;
}
