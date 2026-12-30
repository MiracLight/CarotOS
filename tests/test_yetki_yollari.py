# -*- coding: utf-8 -*-
"""pkexec ve sudo her uygulamada tam yoluyla cagrilir.

Goreli adla cagrilirsa ~/.local/bin gibi kullanici klasorune birakilmis ayni adli bir program calisir;
sahte sudo, Poligon'da yazilan parolayi okuyabilirdi. Bu test butun uygulamalari tarar.
"""
import ast
import os
import unittest

KOK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "config", "includes.chroot", "opt", "carotos")
# Bunlar komut calistirmaz: sozcuk listelerinde "sudo" gecer
METIN_KLASORLERI = {"acikla", "gsd", "former"}
ARACLAR = {"pkexec", "sudo"}


def _sabit(dugum):
    return dugum.value if isinstance(dugum, ast.Constant) else None


def goreli_cagrilar(kaynak):
    satirlar = []
    for d in ast.walk(ast.parse(kaynak)):
        if isinstance(d, ast.List) and d.elts and _sabit(d.elts[0]) in ARACLAR:
            satirlar.append(d.lineno)
        elif isinstance(d, ast.Call) and d.args and _sabit(d.args[0]) in ARACLAR:
            ad = d.func.attr if isinstance(d.func, ast.Attribute) else getattr(d.func, "id", "")
            if ad == "which":
                satirlar.append(d.lineno)
    return sorted(satirlar)


class YetkiYollari(unittest.TestCase):
    def test_tarayici_goreli_adi_yakalar(self):
        self.assertEqual(goreli_cagrilar('run(["pkexec", X])\nshutil.which("sudo")\nrun(["/usr/bin/sudo"])'), [1, 2])

    def test_uygulamalarda_goreli_ad_yok(self):
        bulunan, taranan = [], 0
        for dizin, alt, dosyalar in os.walk(KOK):
            alt[:] = [a for a in alt if a not in METIN_KLASORLERI and a != "__pycache__"]
            for ad in dosyalar:
                if ad.endswith(".py"):
                    yol = os.path.join(dizin, ad)
                    with open(yol, encoding="utf-8") as fh:
                        kaynak = fh.read()
                    taranan += 1
                    bulunan += ["%s:%d" % (os.path.relpath(yol, KOK), n) for n in goreli_cagrilar(kaynak)]
        self.assertGreater(taranan, 50)
        self.assertEqual(bulunan, [])


if __name__ == "__main__":
    unittest.main()
