# -*- coding: utf-8 -*-
"""Kayitli kosularin kol bazinda ozet tablosunu yazdirir: python ozetle.py"""
import json
import os

import kos as K

SIRA = ["R", "G", "T", "TM", "K", "L0", "L1", "L2", "L2K"]


def ort(v):
    v = [x for x in v if x is not None]
    return sum(v) / float(len(v)) if v else 0.0


def ss(v):
    m = ort(v)
    return (ort([(x - m) ** 2 for x in v])) ** 0.5 if len(v) > 1 else 0.0


def yukle():
    kol = {}
    for ad in sorted(os.listdir(K.KAYIT)):
        yol = os.path.join(K.KAYIT, ad, "sonuc.json")
        if os.path.exists(yol):
            with open(yol) as f:
                s = json.load(f)
            kol.setdefault(s["kol"], []).append(s)
    return kol


def main():
    kol = yukle()
    print("kol   n  nufus        zehir%  omur   bilen%  kusak  soy   gini  tepe%  temp ilk>son   uyum%  cagri    refleks% onbellek% dk")
    for k in SIRA:
        r = kol.get(k)
        if not r:
            continue
        o = lambda a: [x["ozet"][a] for x in r]
        nuf = [0 if x["ozet"]["yok"] else x["ozet"]["nufus"] for x in r]
        it = K.SUTUN.index("temp")
        t0 = ort([x["seri"][0][it] for x in r])
        t1 = ort([x["seri"][-1][it] for x in r if not x["ozet"]["yok"]])
        llm = sum(x["olcum"]["llm"] for x in r)
        ref = sum(x["olcum"]["refleks"] for x in r)
        onb = sum(x["olcum"]["onbellek"] for x in r)
        uy = 100.0 * sum(x["olcum"]["uyum"] for x in r) / llm if llm else 0
        yarim = sum(1 for x in r if not x["bitti"] and not x["ozet"]["yok"])
        yok = sum(1 for x in r if x["ozet"]["yok"])
        print("%-4s %2d  %5.1f +-%4.1f  %5.1f  %5.1f  %5.1f   %4.1f  %4.1f  %.2f  %4.1f   %.2f > %.2f   %5.1f  %7d  %5.1f    %5.1f    %4.1f %s%s" % (
            k, len(r), ort(nuf), ss(nuf), ort(o("zehir_yuzde")), ort(o("omur")), ort(o("bilen")), ort(o("kusak")),
            ort(o("soy")), ort(o("gini")), ort(o("tepe")), t0, t1, uy, llm / len(r),
            100.0 * ref / max(llm + ref, 1), 100.0 * onb / max(llm, 1), ort([x["sure"] for x in r]) / 60.0,
            (" yarim:%d" % yarim) if yarim else "", (" yok:%d" % yok) if yok else ""))


if __name__ == "__main__":
    main()
