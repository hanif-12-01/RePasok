// Ikon kecil pendamping teks; artinya selalu ditulis juga dengan kata.
const base = { width: 18, height: 18, viewBox: "0 0 20 20", fill: "none", stroke: "currentColor", strokeWidth: 1.8 };

export function WarnIcon() {
  return (
    <svg {...base} strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
      <path d="M10 3 18 17H2Z" />
      <path d="M10 8.5v3.6M10 14.6v.1" />
    </svg>
  );
}

export function CheckIcon() {
  return (
    <svg {...base} strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
      <circle cx="10" cy="10" r="7.6" />
      <path d="m6.6 10.3 2.3 2.3 4.5-4.9" />
    </svg>
  );
}
