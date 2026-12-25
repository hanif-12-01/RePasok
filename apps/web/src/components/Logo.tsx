/**
 * Logo tim (docs/assets/RePasok-logo-GPT.png), dipangkas dan diperkecil.
 * `dark`: warna terang untuk latar hijau tua. `auto`: keduanya dipasang, CSS pemanggil memilih satu.
 */
export function Logo({ on }: { on: "light" | "dark" | "auto" }) {
  return (
    <>
      {on !== "dark" && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src="/logo/repasok.webp" alt="RePasok" width={650} height={144} data-logo="light" />
      )}
      {on !== "light" && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src="/logo/repasok-terang.webp" alt="RePasok" width={650} height={144} data-logo="dark" />
      )}
    </>
  );
}
