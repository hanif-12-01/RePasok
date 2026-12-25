"""Instruksi distributor: nama toko dan pesanan diganti kode samaran sebelum sampai ke model.

Model hanya mengenal `PO-A` (pesanan yang dianalisis) dan `pair_A?` (calon pasangan),
sedangkan distributor menulis "Toko B" atau "PO-B". Penggantian dilakukan server.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

_LETTER_STORE = re.compile(r"^store-([a-z])$")
_PREFIX = r"(?:toko|po)[\s\-_]*"
# "toko b", "PO-C", dan daftar lanjutannya: "toko b, c dan d".
_LETTER_LIST = re.compile(
    rf"\b{_PREFIX}[a-z]\b(?:\s*(?:,|/|&|\bdan\b|\batau\b)\s*(?:{_PREFIX})?[a-z]\b)*", re.IGNORECASE
)
_LETTER_ITEM = re.compile(rf"\b(?:{_PREFIX})?([a-z])\b", re.IGNORECASE)
_JOINERS = re.compile(r"(\s*(?:,|/|&|\bdan\b|\batau\b)\s*)", re.IGNORECASE)


def mask_instruction(text: str, orders: Mapping[str, tuple[str, str]]) -> str:
    """`orders`: order_id -> (store_id, kode samaran). Teks lain dibiarkan apa adanya."""
    exact: dict[str, str] = {}
    letters: dict[str, str] = {}
    for order_id, (store_id, ref) in orders.items():
        exact[order_id.lower()] = ref
        exact.setdefault(store_id.lower(), ref)  # toko dengan beberapa pesanan: kode pertama
        match = _LETTER_STORE.match(store_id.lower())
        if match:
            letters.setdefault(match.group(1), ref)

    # Baris dan kurung sudut dibuang agar teks tidak bisa keluar dari pembungkus <instruksi>.
    cleaned = re.sub(r"[\s<>]+", " ", text).strip()

    def replace_item(item: str) -> str:
        found = _LETTER_ITEM.fullmatch(item)
        return letters.get(found.group(1).lower(), item) if found else item

    def replace_list(match: re.Match[str]) -> str:
        parts = _JOINERS.split(match.group(0))
        return "".join(part if index % 2 else replace_item(part) for index, part in enumerate(parts))

    cleaned = _LETTER_LIST.sub(replace_list, cleaned)
    if exact:
        # Terpanjang lebih dulu, dalam satu lintasan, agar kode samaran tidak diganti lagi.
        pattern = "|".join(re.escape(key) for key in sorted(exact, key=len, reverse=True))
        cleaned = re.sub(
            rf"(?<![\w-])(?:{pattern})(?![\w-])",
            lambda m: exact[m.group(0).lower()],
            cleaned,
            flags=re.IGNORECASE,
        )
    return cleaned
