import type { Tone } from "@/lib/labels";

// Status selalu berupa teks; warna hanya penguat (Draf Teknis 0.1 hlm. 2).
export function StatusBadge({ label, tone = "neutral" }: { label: string; tone?: Tone }) {
  return (
    <span className="badge" data-tone={tone}>
      {label}
    </span>
  );
}
