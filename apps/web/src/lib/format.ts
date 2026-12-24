const dateTime = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  timeZoneName: "short",
});
const dateOnly = new Intl.DateTimeFormat("id-ID", {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const rupiah = new Intl.NumberFormat("id-ID", {
  style: "currency",
  currency: "IDR",
  maximumFractionDigits: 0,
});

/** Stempel waktu pada zona waktu perangkat, dengan nama zonanya (mis. WITA). */
export function formatDateTime(value: string): string {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : dateTime.format(parsed);
}

/** Tanggal kalender (YYYY-MM-DD) tanpa pergeseran zona waktu. */
export function formatDate(value: string): string {
  const parsed = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(parsed.getTime()) ? value : dateOnly.format(parsed);
}

export function formatRupiah(value: number): string {
  return rupiah.format(value);
}

/** Nilai untuk <input type="datetime-local"> pada waktu perangkat. */
export function toLocalInputValue(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

/** "store-a" menjadi "Toko A". Nama toko belum ada di data, jadi ID lain ditampilkan apa adanya. */
export function formatStore(storeId: string): string {
  const match = /^store-([a-z])$/.exec(storeId);
  return match ? `Toko ${match[1].toUpperCase()}` : storeId;
}
