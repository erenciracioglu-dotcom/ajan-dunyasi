# -*- coding: utf-8 -*-
"""Kayitli karelerden soy ve yerlesim desenlerini cikarir: python desen.py [kosu adlari...]"""
import io
import json
import os
import sys

import kos as K


def oku(ad):
    yol = os.path.join(K.KAYIT, ad, "kare.js")
    if not os.path.exists(yol):
        return None
    s = io.open(yol, encoding="utf-8").read()
    return json.loads(s[s.index("(") + 1:s.rindex(")")])


def tepe(x, y, W, H):
    """0: birinci tepe (sol ust), 1: ikinci tepe (sag alt)"""
    def uz(hx, hy):
        dx = min(abs(x - hx), W - abs(x - hx))
        dy = min(abs(y - hy), H - abs(y - hy))
        return dx * dx + dy * dy
    return 0 if uz(W // 4, H // 4) <= uz(3 * W // 4, 3 * H // 4) else 1


def incele(v, i=-1):
    W, H = v["W"], v["H"]
    a = v["kare"][i][2]
    soy = {}
    for j in range(0, len(a), 6):
        t = tepe(a[j], a[j + 1], W, H)
        soy.setdefault(a[j + 3], [0, 0])[t] += 1
    n = float(sum(sum(c) for c in soy.values()) or 1)
    sirali = sorted(soy.items(), key=lambda q: -sum(q[1]))
    tepeN = [sum(c[0] for c in soy.values()), sum(c[1] for c in soy.values())]
    bas = [max(soy.items(), key=lambda q: q[1][t])[0] if tepeN[t] else None for t in (0, 1)]
    basPay = [soy[bas[t]][t] / float(tepeN[t]) if tepeN[t] else 0 for t in (0, 1)]
    tek = sum(sum(c) for c in soy.values() if max(c) >= 0.9 * sum(c)) / n
    return {"tur": v["kare"][i][0], "n": int(n), "soy": len(soy), "enbuyuk": sum(sirali[0][1]) / n if sirali else 0,
            "tepeN": tepeN, "bas": bas, "basPay": basPay, "tek": tek,
            "ilk3": [(k, c) for k, c in sirali[:3]]}


def main():
    adlar = sys.argv[1:] or sorted(d for d in os.listdir(K.KAYIT) if os.path.exists(os.path.join(K.KAYIT, d, "kare.js")))
    print("kosu      tur   n  soy  enbuyuk%  tepeA/B   A-basi(pay)  B-basi(pay)  ayniBas  tekTepeli%  ilk 3 soy [A,B]")
    for ad in adlar:
        v = oku(ad)
        if not v or not v["kare"][-1][2]:
            continue
        r = incele(v)
        print("%-8s %5d %3d %3d   %5.0f    %2d/%-2d    %4s(%3.0f%%)   %4s(%3.0f%%)   %-5s   %5.0f     %s" % (
            ad, r["tur"], r["n"], r["soy"], 100 * r["enbuyuk"], r["tepeN"][0], r["tepeN"][1],
            r["bas"][0], 100 * r["basPay"][0], r["bas"][1], 100 * r["basPay"][1],
            "evet" if r["bas"][0] == r["bas"][1] else "hayir", 100 * r["tek"], r["ilk3"]))


if __name__ == "__main__":
    main()
