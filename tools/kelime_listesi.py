#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Poligon'un hydra ve john gorevlerinde kullanilan parola listesini uretir.

Kullanim (depo kokunden):
  python3 tools/kelime_listesi.py          # config/includes.chroot/usr/share/wordlists/rockyou-mini.txt yazar

Gorev parolalari flag_uretici.parola_uret() ile "kelime + N haneli sayi" biciminde uretilir; liste bu
uzayin tamamini icerir. Sira onemlidir: once kisa sayilar. hydra listeyi bastan denedigi icin kolay (1 hane)
ve orta (2 hane) parolalar ilk 1.500 satirda bulunur. Liste gercek "rockyou" sizinti listesiyle ilgili degildir;
ad, gorev ipuclarinda yillardir kullanildigi icin korunur. Bu betik ISO'ya girmez.
"""
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIKTI = os.path.join(KOK, "config", "includes.chroot", "usr", "share", "wordlists", "rockyou-mini.txt")
sys.path.insert(0, os.path.join(KOK, "config", "includes.chroot", "opt", "carotos", "poligon"))

from flag_uretici import VARSAYILAN_KELIME_LISTESI  # noqa: E402

EN_COK_HANE = 4          # john "zor" duzeyi 4 haneli


def satirlar():
    yield from VARSAYILAN_KELIME_LISTESI
    for hane in range(1, EN_COK_HANE + 1):
        for sayi in range(10 ** (hane - 1), 10 ** hane):
            for kelime in VARSAYILAN_KELIME_LISTESI:
                yield f"{kelime}{sayi}"


def metin() -> str:
    return "".join(s + "\n" for s in satirlar())


if __name__ == "__main__":
    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin())
    print(f"{CIKTI}: {sum(1 for _ in satirlar())} satir, {os.path.getsize(CIKTI)} bayt")
