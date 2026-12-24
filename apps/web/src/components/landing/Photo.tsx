// Foto halaman publik. Sumber dan fotografernya dicatat di docs/landing-foto.md.
const PHOTOS = {
  toko: { alt: "Toko kelontong dengan rak penuh barang sampai ke langit-langit", height: 1197 },
  "rak-kosong": { alt: "Rak toko yang sebagian besar sudah kosong", height: 1275 },
  "kardus-menumpuk": { alt: "Kardus dan barang menumpuk di lantai depan toko", height: 1200 },
  "cek-stok": { alt: "Pemilik toko memeriksa catatan di antara rak barangnya", height: 1200 },
  gudang: { alt: "Lorong gudang dengan rak tinggi berisi kardus", height: 1200 },
  "daftar-periksa": { alt: "Petugas gudang mengisi daftar periksa", height: 1200 },
  "tanda-tangan": { alt: "Tangan menandatangani dokumen di atas kardus kiriman", height: 1200 },
  "kendaraan-dimuat": { alt: "Mobil boks berhenti dengan pintu terbuka dan kardus di dalamnya", height: 1202 },
  "kendaraan-jalan": { alt: "Truk boks melaju di jalan kota", height: 1275 },
  pembeli: { alt: "Pembeli berbelanja di toko yang raknya terisi", height: 1200 },
} as const;

export type PhotoName = keyof typeof PHOTOS;

type Props = {
  name: PhotoName;
  /** Lebar tampilnya, supaya peramban memilih berkas yang cukup kecil. */
  sizes: string;
  className?: string;
  priority?: boolean;
  /** Foto yang sedang tidak tampil pada tumpukan: disembunyikan dari pembaca layar. */
  hidden?: boolean;
};

export function Photo({ name, sizes, className, priority, hidden }: Props) {
  const src = (width: number) => `/landing/foto/${name}-${width}.webp`;
  return (
    <img
      className={className}
      src={src(1800)}
      srcSet={`${src(900)} 900w, ${src(1800)} 1800w`}
      sizes={sizes}
      width={1800}
      height={PHOTOS[name].height}
      alt={hidden ? "" : PHOTOS[name].alt}
      aria-hidden={hidden || undefined}
      data-on={!hidden}
      loading={priority ? undefined : "lazy"}
      fetchPriority={priority ? "high" : undefined}
    />
  );
}
