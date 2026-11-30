# -*- coding: utf-8 -*-
"""Tek kosu: dunyayi calistirir, olcer, kaydeder; kaldigi yerden surer."""
import json
import os
import pickle
import sys
import time

import dunya as D

KOK = os.path.dirname(os.path.abspath(__file__))
KAYIT = os.path.join(KOK, "kayit")
SUTUN = ["tur", "nufus", "dogum", "ac", "yasli", "alim", "zehir", "enerji", "gini", "temp",
         "bilen", "kusak", "soy", "dokuz", "tepe", "esik", "danis"]
TOPLAM = ("dogum", "ac", "yasli", "alim", "zehir", "danis")


def bilir(a):
    return int(any(v[0] < 0 for v in a["tablo"].values()))


def olc(d, s):
    aj = list(d.ajanlar.values())
    n = len(aj)
    es = [a["e"] for a in aj]
    return [d.tur, n, s["dogum"], s["ac"], s["yasli"], s["alim"], s["zehir"],
            round(sum(es) / float(n), 2) if n else 0, round(D.gini(es), 3),
            round(sum(a["temp"] for a in aj) / n, 3) if n else 0,
            sum(bilir(a) for a in aj), max([a["kusak"] for a in aj] or [0]),
            len(set(a["kok"] for a in aj)), sum(1 for i, r in enumerate(d.res) if d.kazanc(r, i) < 0),
            sum(1 for a in aj if d.cap[a["y"] * d.W + a["x"]] >= 5),
            round(sum(a.get("esik", 0.0) for a in aj) / n, 3) if n else 0, getattr(d, "tur_danis", 0)]


def kare(d):
    f = []
    for a in d.ajanlar.values():
        f += [a["x"], a["y"], a["e"], a["kok"], a["kusak"], bilir(a)]
    return [d.tur, "".join(map(str, d.res)), f]


def ozetle(S, d):
    yari = S[len(S) // 2:]

    def ort(k):
        i = SUTUN.index(k)
        return sum(r[i] for r in yari) / float(len(yari)) if yari else 0.0

    def top(k, rows):
        i = SUTUN.index(k)
        return sum(r[i] for r in rows)

    nuf = ort("nufus")
    son = S[-1] if S else [0] * len(SUTUN)
    return {"nufus": round(nuf, 1), "nufus_son": son[1],
            "zehir_yuzde": round(100.0 * top("zehir", S) / max(top("alim", S), 1), 2),
            "zehir_yuzde2": round(100.0 * top("zehir", yari) / max(top("alim", yari), 1), 2),
            "zehir": top("zehir", S), "alim": top("alim", S),
            "omur": round(d.olen[1] / float(max(d.olen[0], 1)), 1),
            "bilen": round(100.0 * ort("bilen") / max(nuf, 1e-9), 1),
            "kusak": son[11], "temp": round(ort("temp"), 3), "gini": round(ort("gini"), 3),
            "soy": son[12], "dokuz": round(ort("dokuz"), 1),
            "tepe": round(100.0 * ort("tepe") / max(nuf, 1e-9), 1),
            "dogum": top("dogum", S), "ac": top("ac", S), "yasli": top("yasli", S),
            "yok": None if d.ajanlar else d.tur}


def seri(S, k=10):
    out = []
    for i in range(0, len(S), k):
        b = S[i:i + k]
        row = [b[-1][0]]
        for j in range(1, len(SUTUN)):
            v = [r[j] for r in b]
            if SUTUN[j] in TOPLAM:
                row.append(sum(v))
            elif SUTUN[j] == "kusak":
                row.append(max(v))
            else:
                row.append(round(sum(v) / float(len(v)), 2))
        out.append(row)
    return out


def atomik(yol, veri, ikili=False):
    gec = yol + ".tmp"
    with open(gec, "wb" if ikili else "w") as f:
        f.write(veri)
    os.replace(gec, yol)


def kos(kol, tohum, tur, ad=None, ayar=None, politika=None, kare_her=2, kontrol=None):
    """Bir kosuyu calistirir. kontrol(d, ad) -> None | "dur" (sonra surer) | "sure" (yarim bitir)."""
    ad = ad or "%s_s%d" % (kol, tohum)
    klasor = os.path.join(KAYIT, ad)
    if not os.path.isdir(klasor):
        os.makedirs(klasor)
    son = os.path.join(klasor, "sonuc.json")
    if os.path.exists(son):
        with open(son) as f:
            return json.load(f)
    pk = os.path.join(klasor, "durum.pkl")
    if os.path.exists(pk):
        with open(pk, "rb") as f:
            st = pickle.load(f)
    else:
        st = {"d": D.Dunya(ayar, tohum, D.MIRAS[kol]), "satir": [], "kare": [], "sure": 0.0}
        if kare_her:
            st["kare"].append(kare(st["d"]))
    d = st["d"]
    pol = politika or D.POLITIKA[kol]
    t0 = son_kayit = time.time()
    neden = None
    while d.tur < tur and d.ajanlar:
        s = d.adim(pol)
        st["satir"].append(olc(d, s))
        if kare_her and d.tur % kare_her == 0:
            st["kare"].append(kare(d))
        if kontrol and d.tur % 20 == 0:
            neden = kontrol(d, ad)
        if neden or time.time() - son_kayit > 60:
            st["sure"] += time.time() - t0
            t0 = son_kayit = time.time()
            atomik(pk, pickle.dumps(st, 2), True)
        if neden:
            break
    st["sure"] += time.time() - t0
    if neden == "dur":
        return None
    sonuc = {"ad": ad, "kol": kol, "tohum": tohum, "tur": d.tur, "hedef": tur, "bitti": neden is None,
             "ayar": d.a, "ozet": ozetle(st["satir"], d), "olcum": d.olcum, "sure": round(st["sure"], 1),
             "sutun": SUTUN, "seri": seri(st["satir"]), "kare": bool(st["kare"])}
    if st["kare"]:
        veri = {"ad": ad, "W": d.W, "H": d.H, "cap": "".join(map(str, d.cap)), "kare": st["kare"]}
        atomik(os.path.join(klasor, "kare.js"), "KARE(%s);" % json.dumps(veri, separators=(",", ":")))
    atomik(son, json.dumps(sonuc))
    if os.path.exists(pk):
        os.remove(pk)
    return sonuc


def tara(kollar, n, tur, ayar=None):
    anahtar = ["nufus", "zehir_yuzde", "zehir", "omur", "bilen", "kusak", "gini", "soy", "dokuz", "tepe"]
    for kol in kollar:
        t0 = time.time()
        rows = []
        for tohum in range(1, n + 1):
            d = D.Dunya(ayar, tohum, D.MIRAS[kol])
            S = []
            while d.tur < tur and d.ajanlar:
                S.append(olc(d, d.adim(D.POLITIKA[kol])))
            rows.append(ozetle(S, d))
        print(kol.ljust(3), " ".join("%s=%s" % (k, round(sum(r[k] for r in rows) / float(n), 1)) for k in anahtar),
              "yok=%d/%d" % (sum(1 for r in rows if r["yok"]), n), "%.1fs" % (time.time() - t0))
        sys.stdout.flush()


if __name__ == "__main__":
    tara(sys.argv[1].split(","), int(sys.argv[2]), int(sys.argv[3]),
         json.loads(sys.argv[4]) if len(sys.argv) > 4 else None)
