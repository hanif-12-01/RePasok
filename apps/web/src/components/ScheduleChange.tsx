import { formatDate } from "@/lib/format";

/** Tanggal tiba sebelum dan sesudah; terbaca juga oleh pembaca layar. */
export function ScheduleChange({ from, to }: { from: string; to: string }) {
  return (
    <span className="change">
      <span className="sr-only">dari </span>
      <span>{formatDate(from)}</span>
      <span aria-hidden="true"> → </span>
      <span className="sr-only"> menjadi </span>
      <strong>{formatDate(to)}</strong>
    </span>
  );
}
