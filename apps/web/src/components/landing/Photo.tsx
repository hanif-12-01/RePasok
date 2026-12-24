// Foto halaman publik. Sumber dan fotografernya dicatat di docs/landing-foto.md.
const PHOTOS = {
  "rak-kosong": { alt: "Rak toko yang sebagian besar sudah kosong", height: 1275 },
  "kardus-menumpuk": { alt: "Kardus dan barang menumpuk di lantai depan toko", height: 1200 },
  gudang: { alt: "Lorong gudang dengan rak tinggi berisi kardus", height: 1200 },
} as const;

export type PhotoName = keyof typeof PHOTOS;

type Props = {
  name: PhotoName;
  /** Lebar tampilnya, supaya peramban memilih berkas yang cukup kecil. */
  sizes: string;
};

export function Photo({ name, sizes }: Props) {
  const src = (width: number) => `/landing/foto/${name}-${width}.webp`;
  return (
    <img
      src={src(1800)}
      srcSet={`${src(900)} 900w, ${src(1800)} 1800w`}
      sizes={sizes}
      width={1800}
      height={PHOTOS[name].height}
      alt={PHOTOS[name].alt}
      loading="lazy"
    />
  );
}
