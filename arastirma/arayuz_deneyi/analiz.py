"""Arayuz deneyi: onceden yazilmis analiz (bkz. PLAN.md).

Kullanim:
  python analiz.py veri.csv [--maddeler maddeler.csv] [--kayit KLASOR] --cikti sonuc.json [--sekil sekil.png]

veri.csv      ; ile ayrilmis: kod;grup;test_sirasi;sinif;deneyim;on;son;caba1..caba4;caba_test;sure1..sure4;basari1..basari4;yardim
              grup: Panel | Terminal. basari: 1/0. sure: saniye. Bos hucre = eksik veri (tahminle doldurulmaz).
maddeler.csv  ; ile ayrilmis: kod;form;m1..m10 (1 dogru, 0 yanlis). KR-20 icin.
--kayit       Poligon'un KOD.json dosyalari; verilirse sure ve basari oradan okunur ve tabloyla karsilastirilir.
"""
import argparse
import csv
import json
import os

import numpy as np
from scipy import stats

SINIR = 480            # gorev suresi siniri (s)
TOHUM = 20261226       # yeniden ornekleme tohumu (planin tarihi)
YINELEME = 10000
SIRA = ("nmap", "john", "nmap", "john")


def oku(yol):
    with open(yol, encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): (v or "").strip() for k, v in s.items() if k} for s in csv.DictReader(f, delimiter=";")]


def sayi(s):
    return float(s.replace(",", ".")) if s not in ("", None) else np.nan


# ------------------------------------------------------------------ istatistikler
def hedges_g(a, b):
    """Deney - kontrol; ortak standart sapma ve kucuk orneklem duzeltmesi (Hedges, 1981)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n1, n2 = len(a), len(b)
    s = np.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2))
    return float((a.mean() - b.mean()) / s * (1 - 3 / (4 * (n1 + n2) - 9))) if s > 0 else float("nan")


def cliff_delta(a, b):
    """P(deney > kontrol) - P(deney < kontrol)."""
    f = np.sign(np.subtract.outer(np.asarray(a, float), np.asarray(b, float)))
    return float(f.mean())


def guven_araligi(olcu, a, b, r):
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(all="ignore"):
        d = [olcu(r.choice(a, len(a)), r.choice(b, len(b))) for _ in range(YINELEME)]
    return [float(x) for x in np.nanpercentile(d, [2.5, 97.5])]


def karsilastir(a, b, r):
    a, b = np.asarray([x for x in a if not np.isnan(x)]), np.asarray([x for x in b if not np.isnan(x)])
    u = stats.mannwhitneyu(a, b, alternative="two-sided", method="asymptotic")
    # denetim: grup etiketleri karistirilarak ortalama farkinin sinanmasi
    hepsi, fark = np.concatenate([a, b]), abs(a.mean() - b.mean())
    k = 0
    for _ in range(YINELEME):
        r.shuffle(hepsi)
        k += abs(hepsi[:len(a)].mean() - hepsi[len(a):].mean()) >= fark - 1e-12
    return {"n": [len(a), len(b)], "ort": [float(a.mean()), float(b.mean())], "ss": [float(a.std(ddof=1)), float(b.std(ddof=1))],
            "ortanca": [float(np.median(a)), float(np.median(b))], "U": float(u.statistic), "p": float(u.pvalue),
            "p_permutasyon": (k + 1) / (YINELEME + 1), "g": hedges_g(a, b), "g_ga": guven_araligi(hedges_g, a, b, r),
            "delta": cliff_delta(a, b), "delta_ga": guven_araligi(cliff_delta, a, b, r)}


def ekk(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    k = y - X @ b
    return b, float(k @ k), k


def ancova(on, son, grup):
    """son = sabit + on + grup. Grup etkisi ic ice iki modelin artik kareleri farkiyla sinanir."""
    m = ~(np.isnan(on) | np.isnan(son))
    x, y, g = on[m], son[m], grup[m].astype(float)
    bir = np.ones_like(x)
    b, tam, artik = ekk(np.column_stack([bir, x, g]), y)
    _, dar, _ = ekk(np.column_stack([bir, x]), y)
    _, egim, _ = ekk(np.column_stack([bir, x, g, x * g]), y)
    sd = len(y) - 3
    F, Fe = (dar - tam) / (tam / sd), (tam - egim) / (egim / (sd - 1))
    o = x.mean()
    return {"duz_ort": [float(b[0] + b[1] * o + b[2]), float(b[0] + b[1] * o)], "fark": float(b[2]), "F": float(F), "sd": [1, sd],
            "p": float(stats.f.sf(F, 1, sd)), "kismi_eta2": float((dar - tam) / dar), "egim_p": float(stats.f.sf(Fe, 1, sd - 1)),
            "shapiro_p": float(stats.shapiro(artik).pvalue), "levene_p": float(stats.levene(artik[g == 1], artik[g == 0]).pvalue)}


def kr20(M):
    """Kuder ve Richardson (1937), 20 numarali esitlik; toplam puanin anakutle varyansiyla."""
    M = np.asarray(M, float)
    k, p, v = M.shape[1], M.mean(0), M.sum(1).var()
    return float(k / (k - 1) * (1 - (p * (1 - p)).sum() / v)) if v > 0 else float("nan")


# ------------------------------------------------------------------ Poligon kayitlari
def kayit_oku(yol):
    """gecmis.json: 'basladi' ile acilan her deneme bir gorevdir; sirasi SIRA'ya uymalidir."""
    denemeler = []
    with open(yol, encoding="utf-8") as f:
        olaylar = json.load(f)
    for o in olaylar:
        if o.get("durum") == "basladi":
            denemeler.append({"arac": o.get("arac"), "basari": 0, "sure": float(SINIR), "yanlis": 0})
        elif denemeler and o.get("durum") == "yanlis_denedi":
            denemeler[-1]["yanlis"] += 1
        elif denemeler and o.get("durum") == "tamamlandi" and not denemeler[-1]["basari"]:
            sure = float(o.get("sure_sn", SINIR))
            if sure <= SINIR:   # sinirdan sonra gelen cevap basari sayilmaz
                denemeler[-1]["basari"], denemeler[-1]["sure"] = 1, sure
    return denemeler


def coz(veri_yolu, madde_yolu=None, kayit_klasoru=None):
    r = np.random.default_rng(TOHUM)
    satir, uyari = [s for s in oku(veri_yolu) if s.get("kod")], []
    kodlar = [s["kod"] for s in satir]
    assert len(set(kodlar)) == len(kodlar), "ayni kod iki kez girilmis"
    for s in satir:
        assert s["grup"] in ("Panel", "Terminal"), "grup Panel ya da Terminal olmali: " + s["kod"]
        for k in ["caba%d" % i for i in range(1, 5)] + ["caba_test"]:
            v = sayi(s.get(k, ""))
            assert np.isnan(v) or (1 <= v <= 9 and v == int(v)), "caba 1-9 olmali: %s %s" % (s["kod"], k)
        for k in ("on", "son"):
            v = sayi(s.get(k, ""))
            assert np.isnan(v) or (0 <= v <= 10 and v == int(v)), "test 0-10 olmali: %s %s" % (s["kod"], k)
        if kayit_klasoru:
            y = os.path.join(kayit_klasoru, s["kod"] + ".json")
            if not os.path.exists(y):
                uyari.append("kayit yok: " + s["kod"])
                continue
            d = kayit_oku(y)
            if [x["arac"] for x in d[-4:]] != list(SIRA):
                uyari.append("kayit sirasi beklenenden farkli, tablo kullanildi: " + s["kod"])
                continue
            for i, x in enumerate(d[-4:], 1):
                if s.get("basari%d" % i) not in ("", None) and int(sayi(s["basari%d" % i])) != x["basari"]:
                    uyari.append("tablo ile kayit farkli (kayit alindi): %s gorev %d" % (s["kod"], i))
                s["basari%d" % i], s["sure%d" % i], s["yanlis%d" % i] = str(x["basari"]), str(x["sure"]), str(x["yanlis"])

    al = lambda on, n: np.array([[sayi(s.get("%s%d" % (on, i), "")) for i in range(1, n + 1)] for s in satir])
    caba, sure, basari = al("caba", 4), al("sure", 4), al("basari", 4)
    # Plan: iki ya da daha cok caba puani eksik olan ogrenci ana analize girmez; tek eksikte kalanlarin ortalamasi
    eksik = np.isnan(caba).sum(1)
    cikan = [k for k, e in zip(kodlar, eksik) if e >= 2]
    ort = np.where(eksik < 2, np.nanmean(np.where(eksik[:, None] < 4, caba, 0), 1), np.nan)
    sure = np.where(basari == 0, SINIR, np.minimum(sure, SINIR))
    P = np.array([s["grup"] == "Panel" for s in satir])
    on, son = np.array([sayi(s["on"]) for s in satir]), np.array([sayi(s["son"]) for s in satir])
    test = np.array([sayi(s.get("caba_test", "")) for s in satir])
    z = lambda x: (x - np.nanmean(x)) / np.nanstd(x, ddof=1)
    E = (z(son) - z(ort)) / np.sqrt(2)
    grupla = lambda f: [f(P), f(~P)]
    say = lambda anahtar, deger: grupla(lambda m: int(sum(s.get(anahtar, "") == deger for s, x in zip(satir, m) if x)))
    basarili = np.where(basari == 1, sure, np.nan)

    S = {"n": grupla(lambda m: int(m.sum())), "cikan": cikan, "uyari": uyari,
         "sinif": {"9": say("sinif", "9"), "10": say("sinif", "10")},
         "deneyim": {d: say("deneyim", d) for d in ("hic", "birkac", "sik")},
         "on": karsilastir(on[P], on[~P], r), "son": karsilastir(son[P], son[~P], r),
         "caba": karsilastir(ort[P], ort[~P], r),
         "caba_gorev": [{"ort": grupla(lambda m: float(np.nanmean(caba[m, i]))), "ss": grupla(lambda m: float(np.nanstd(caba[m, i], ddof=1)))} for i in range(4)],
         "caba_test": karsilastir(test[P], test[~P], r), "E": karsilastir(E[P], E[~P], r), "ancova": ancova(on, son, P),
         "basari": {"oran": grupla(lambda m: float(np.nanmean(basari[m]))), "gorev": [grupla(lambda m: float(np.nanmean(basari[m, i]))) for i in range(4)],
                    "ogrenci": karsilastir(np.nansum(basari[P], 1), np.nansum(basari[~P], 1), r)},
         "sure": {"ortanca": grupla(lambda m: float(np.nanmedian(sure[m]))), "ortanca_basarili": grupla(lambda m: float(np.nanmedian(basarili[m])) if np.isfinite(basarili[m]).any() else None),
                  "ogrenci": karsilastir(np.nanmedian(sure[P], 1), np.nanmedian(sure[~P], 1), r)},
         "tekrar": {ad: {"caba": grupla(lambda m: float(np.nanmedian(caba[m, j] - caba[m, i]))), "sure": grupla(lambda m: float(np.nanmedian(sure[m, j] - sure[m, i])))}
                    for ad, i, j in (("nmap", 0, 2), ("john", 1, 3))}}
    if madde_yolu:
        M = oku(madde_yolu)
        S["kr20"] = {f: kr20([[sayi(s["m%d" % i]) for i in range(1, 11)] for s in M if s["form"] == f]) for f in ("A", "B")}
        toplam = {(s["kod"], s["form"]): sum(sayi(s["m%d" % i]) for i in range(1, 11)) for s in M}
        for s in satir:
            ilk, ikinci = s["test_sirasi"].replace("→", ">").replace("->", ">").split(">")
            for alan, f in (("on", ilk.strip()), ("son", ikinci.strip())):
                if (s["kod"], f) in toplam and toplam[(s["kod"], f)] != sayi(s[alan]):
                    uyari.append("madde toplami ile %s puani farkli: %s" % (alan, s["kod"]))
    S["_ham"] = {"ort": [None if np.isnan(x) else float(x) for x in ort], "panel": [bool(x) for x in P], "caba": np.where(np.isnan(caba), -1, caba).tolist()}
    return S


def ciz(S, yol):
    """Sol: ogrenci ortalamalari ve grup ortancasi. Sag: gorevlere gore ortalama ve %95 GA."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    mavi, turuncu = "#1f5f99", "#c8641b"
    ort = np.array([np.nan if x is None else x for x in S["_ham"]["ort"]])
    P, C = np.array(S["_ham"]["panel"]), np.array(S["_ham"]["caba"], float)
    C[C < 0] = np.nan
    r = np.random.default_rng(1)
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.6, 3.1), gridspec_kw={"width_ratios": [1, 1.35]})
    for x, m, renk, isaret in ((0, P, mavi, "o"), (1, ~P, turuncu, "s")):
        v = ort[m & ~np.isnan(ort)]
        a.boxplot([v], positions=[x], widths=.5, showfliers=False, medianprops={"color": "black", "lw": 1.6}, boxprops={"color": "#777"}, whiskerprops={"color": "#777"}, capprops={"color": "#777"})
        a.scatter(x + r.uniform(-.13, .13, len(v)), v, s=20, c=renk, marker=isaret, alpha=.85, zorder=3, edgecolors="white", linewidths=.4)
        o = np.nanmean(C[m], 0)
        n = (~np.isnan(C[m])).sum(0)
        h = stats.t.ppf(.975, n - 1) * np.nanstd(C[m], 0, ddof=1) / np.sqrt(n)
        b.errorbar(np.arange(4) + (-.05 if x == 0 else .05), o, yerr=h, color=renk, marker=isaret, ms=5, lw=1.6, capsize=3, label="Deney (form)" if x == 0 else "Kontrol (komut satırı)")
    a.set_xticks([0, 1], ["Deney\n(form)", "Kontrol\n(komut satırı)"]), a.set_xlim(-.6, 1.6)
    b.set_xticks(range(4), ["1: port", "2: parola", "3: port", "4: parola"]), b.legend(frameon=False, fontsize=8, loc="best")
    for e, t in ((a, "(a) Öğrencilerin ortalama çabası"), (b, "(b) Görevlere göre çaba (ortalama, %95 GA)")):
        e.set_ylim(.7, 9.3), e.set_yticks(range(1, 10)), e.set_title(t, fontsize=9), e.grid(axis="y", color="#ddd", lw=.6), e.set_axisbelow(True)
        for k in ("top", "right"):
            e.spines[k].set_visible(False)
    a.set_ylabel("Zihinsel çaba (1–9)")
    fig.tight_layout()
    fig.savefig(yol, dpi=220)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("veri")
    p.add_argument("--maddeler")
    p.add_argument("--kayit")
    p.add_argument("--cikti", required=True)
    p.add_argument("--sekil")
    a = p.parse_args()
    S = coz(a.veri, a.maddeler, a.kayit)
    if a.sekil:
        ciz(S, a.sekil)
    with open(a.cikti, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in S.items() if k != "_ham"}, f, ensure_ascii=False, indent=1)
    c = S["caba"]
    print("n =", S["n"], "| cikan:", S["cikan"] or "yok", "| uyari:", S["uyari"] or "yok")
    print("caba: %.2f / %.2f  U = %.1f  p = %.4f  g = %.2f [%.2f; %.2f]" % (c["ort"][0], c["ort"][1], c["U"], c["p"], c["g"], *c["g_ga"]))
