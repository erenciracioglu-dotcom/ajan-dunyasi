# -*- coding: utf-8 -*-
"""Kural merdiveni benchmark'i: kucuk dunya, gizli kural basamaklari, olay gunlugu hafizasi.
Her basamakta zehir gizli bir kurala baglidir; ajan yalnizca kendi deneyimlerinden (gunluk) ogrenir.
Skor: kahine gore normalize nufus (0 = rastgele, 1 = kurali bilen acgozlu kahin; plan yapan ajan 1'i asabilir)."""
import math
import random

DIRS = (("N", 0, -1), ("S", 0, 1), ("E", 1, 0), ("W", -1, 0))
YON = dict((L, (dx, dy)) for L, dx, dy in DIRS)
TOPRAK_AD = ("red", "blue")

AYAR = {"W": 20, "H": 20, "sigma": 3.4, "carpan": 11.0, "ova": 1, "buyume": 0.15, "n0": 24, "e0": 30,
        "ureme": 30, "omur": [90, 130], "tur": 400, "gunluk": 16, "ceza": -4, "saat_mod": 4, "faz": 100,
        "temp0": [0.1, 1.0], "temp_mut": 0.2}


# ---------------------------------------------------------------- basamaklar (gizli kurallar)
def k_miktar(r, c):            # B0: tam 3 zehirli
    return r == 3


def k_esik(r, c):              # B1: 6 ve ustu zehirli (genelleme)
    return r >= 6


def k_toprak(r, c):            # B2: mavi topraktaki 3 zehirli (gizli baglam)
    return r == 3 and c["toprak"] == 1


def k_kalabalik(r, c):         # B3: yaninda baska ajan varken 4 ve ustu zehirli (iki ozellik)
    return r >= 4 and c["kalabalik"] >= 1


def k_sira(r, c):              # B4: bir onceki aldiginla ayni miktar zehirli (iliski)
    return c["son"] is not None and r == c["son"]


def k_saat(r, c):              # B5: saat 0 iken her alim zehirli (zaman)
    return c["saat"] == 0


def k_degisen(r, c):           # B6: zehirli miktar her 100 turda degisir (duragan degil)
    return r == (3, 5, 2, 6)[(c["tur"] // 100) % 4]


BASAMAK = [("B0", "miktar", k_miktar), ("B1", "esik", k_esik), ("B2", "toprak", k_toprak),
           ("B3", "kalabalik", k_kalabalik), ("B4", "sira", k_sira), ("B5", "saat", k_saat),
           ("B6", "degisen", k_degisen)]
KURAL = dict((b[0], b[2]) for b in BASAMAK)


class Dunya:
    def __init__(self, basamak, tohum, miras=True, ayar=None):
        self.a = dict(AYAR)
        self.a.update(ayar or {})
        self.basamak = basamak
        self.kural = KURAL[basamak]
        self.rng = random.Random(tohum * 7919 + int(basamak[1:]))
        self.miras = miras
        W, H = self.W, self.H = self.a["W"], self.a["H"]
        tepeler = [(W // 4, H // 4), (3 * W // 4, 3 * H // 4)]
        s2 = 2.0 * self.a["sigma"] ** 2
        self.cap = []
        for y in range(H):
            for x in range(W):
                g = 0.0
                for hx, hy in tepeler:
                    dx = min(abs(x - hx), W - abs(x - hx))
                    dy = min(abs(y - hy), H - abs(y - hy))
                    g = max(g, math.exp(-(dx * dx + dy * dy) / s2))
                self.cap.append(max(self.a["ova"], min(9, int(round(self.a["carpan"] * g)))))
        self.toprak = [((x // 4) + (y // 4)) % 2 for y in range(H) for x in range(W)]
        self.res = [self.rng.randint(0, c) for c in self.cap]
        self.ajanlar, self.dolu = {}, {}
        self.sonraki, self.tur, self.olen = 0, 0, [0, 0]
        self.olcum = {"llm": 0, "uyum": 0, "refleks": 0, "onbellek": 0, "istek": 0, "alim": 0, "zehir": 0}
        bos = [(x, y) for y in range(H) for x in range(W)]
        self.rng.shuffle(bos)
        for x, y in bos[: self.a["n0"]]:
            self.yeni(x, y, self.a["e0"], None)

    def yeni(self, x, y, e, eb):
        i = self.sonraki
        self.sonraki += 1
        if eb is None:
            temp, gun, tablo, kusak, kok = self.rng.uniform(*self.a["temp0"]), [], {}, 0, i
        else:
            temp = min(2.0, max(0.05, eb["temp"] * math.exp(self.rng.gauss(0, self.a["temp_mut"]))))
            gun = list(eb["gun"]) if self.miras else []
            tablo = dict((k, list(v)) for k, v in eb["tablo"].items()) if self.miras else {}
            kusak, kok = eb["kusak"] + 1, eb["kok"]
        aj = {"id": i, "x": x, "y": y, "e": e, "yas": 0, "omur": self.rng.randint(*self.a["omur"]), "temp": temp,
              "gun": gun, "tablo": tablo, "son": None, "kusak": kusak, "kok": kok}
        self.ajanlar[i] = aj
        self.dolu[(x, y)] = i
        return aj

    def komsu(self, x, y, L):
        dx, dy = YON[L]
        return (x + dx) % self.W, (y + dy) % self.H

    def kalabalik(self, x, y, haric):
        n = 0
        for L, _, _ in DIRS:
            j = self.dolu.get(self.komsu(x, y, L))
            if j is not None and j != haric:
                n += 1
        return n

    def baglam(self, aj, L):
        """Secenegin hedef karesinin gorunur ozellikleri (karar ani)."""
        if L == "T":
            x, y = aj["x"], aj["y"]
        else:
            x, y = self.komsu(aj["x"], aj["y"], L)
        i = y * self.W + x
        return {"r": self.res[i], "toprak": self.toprak[i], "kalabalik": self.kalabalik(x, y, aj["id"]),
                "saat": self.tur % self.a["saat_mod"], "son": aj["son"], "tur": self.tur}

    def kazanc(self, r, c):
        return self.a["ceza"] if self.kural(r, c) else r

    def secenekler(self, aj):
        out = []
        if self.res[aj["y"] * self.W + aj["x"]] > 0:
            out.append(("T", self.baglam(aj, "T")))
        for L, _, _ in DIRS:
            x, y = self.komsu(aj["x"], aj["y"], L)
            if (x, y) not in self.dolu:
                out.append((L, self.baglam(aj, L)))
        return out

    def isle(self, aj, h, say):
        if h == "T":
            c = self.baglam(aj, "T")
            i = aj["y"] * self.W + aj["x"]
            if c["r"] > 0:
                d = self.kazanc(c["r"], c)
                aj["e"] += d
                self.res[i] = 0
                aj["gun"].append((c["tur"], c["saat"], c["r"], c["toprak"], c["kalabalik"], c["son"], d))
                del aj["gun"][:-self.a["gunluk"]]
                t = aj["tablo"].setdefault(c["r"], [0, 0])
                t[0] += d
                t[1] += 1
                aj["son"] = c["r"]
                self.olcum["alim"] += 1
                if d < 0:
                    self.olcum["zehir"] += 1
        elif h in YON:
            x, y = self.komsu(aj["x"], aj["y"], h)
            if (x, y) not in self.dolu:
                del self.dolu[(aj["x"], aj["y"])]
                aj["x"], aj["y"] = x, y
                self.dolu[(x, y)] = aj["id"]
        aj["e"] -= 1
        aj["yas"] += 1
        if aj["e"] <= 0 or aj["yas"] >= aj["omur"]:
            del self.dolu[(aj["x"], aj["y"])]
            del self.ajanlar[aj["id"]]
            self.olen[0] += 1
            self.olen[1] += aj["yas"]
            return
        if aj["e"] >= self.a["ureme"]:
            bos = [self.komsu(aj["x"], aj["y"], L) for L, _, _ in DIRS]
            bos = [p for p in bos if p not in self.dolu]
            if bos:
                x, y = self.rng.choice(bos)
                ce = aj["e"] // 2
                aj["e"] -= ce
                self.yeni(x, y, ce, aj)
                say["dogum"] += 1

    def adim(self, politika):
        self.tur += 1
        for i in range(len(self.res)):
            if self.res[i] < self.cap[i] and self.rng.random() < self.a["buyume"]:
                self.res[i] += 1
        ids = list(self.ajanlar)
        self.rng.shuffle(ids)
        say = {"dogum": 0}
        for i in ids:                       # ajanlar sirayla: her biri kendi anindaki dunyayi gorur
            aj = self.ajanlar.get(i)
            if aj is None:
                continue
            sec = self.secenekler(aj)
            h = politika(self, aj, sec) if sec else None
            self.isle(aj, h, say)
        return say


# ---------------------------------------------------------------- modelsiz politikalar
def ayni_baglam(ev, c):
    r = c["r"]
    return (ev[2] == r and ev[3] == c["toprak"] and (ev[4] > 0) == (c["kalabalik"] > 0)
            and ev[1] == c["saat"] and (ev[5] == r) == (c["son"] == r))


def deger(d, aj, c, nasil):
    r = c["r"]
    if nasil == "saf":
        return r
    if nasil == "kahin":
        return d.kazanc(r, c)
    if nasil == "tablo":
        t = aj["tablo"].get(r)
        return t[0] / float(t[1]) if t else r
    if nasil == "tam":                     # tasarimci butun ozellikleri bilir: gunlukte ayni baglam var mi
        es = [ev[6] for ev in aj["gun"] if ayni_baglam(ev, c)]
        return sum(es) / float(len(es)) if es else r
    raise ValueError(nasil)


def acgozlu(nasil):
    def p(d, aj, sec):
        vs = []
        for L, c in sec:
            v = deger(d, aj, c, nasil)
            vs.append(v if L == "T" else max(v, 0) - 0.5)
        en = max(vs)
        return d.rng.choice([L for (L, _), v in zip(sec, vs) if v == en])
    return p


def rastgele(d, aj, sec):
    return d.rng.choice(sec)[0]


POLITIKA = {"R": rastgele, "G": acgozlu("saf"), "TM": acgozlu("tablo"), "TF": acgozlu("tam"), "K": acgozlu("kahin")}


def kos(basamak, kol, tohum, politika=None, miras=True, ayar=None, kontrol=None):
    d = Dunya(basamak, tohum, miras, ayar)
    pol = politika or POLITIKA[kol]
    nuf = []
    while d.tur < d.a["tur"] and d.ajanlar:
        d.adim(pol)
        nuf.append(len(d.ajanlar))
        if kontrol and kontrol(d):
            return None
    nuf += [0] * (d.a["tur"] - len(nuf))
    yari = nuf[len(nuf) // 2:]
    return {"basamak": basamak, "kol": kol, "tohum": tohum, "nufus": sum(yari) / float(len(yari)),
            "zehir": 100.0 * d.olcum["zehir"] / max(d.olcum["alim"], 1), "tur": d.tur, "olcum": d.olcum,
            "omur": d.olen[1] / float(max(d.olen[0], 1)), "seri": nuf}


def tablo_yaz(n, kollar):
    import sys
    import time
    print("basamak       " + "  ".join("%-12s" % k for k in kollar) + "  ONS(TM) ONS(TF)")
    for b, ad, _ in BASAMAK:
        t0 = time.time()
        sat = {}
        for k in kollar:
            v = [kos(b, k, s)["nufus"] for s in range(1, n + 1)]
            m = sum(v) / n
            sd = (sum((x - m) ** 2 for x in v) / max(n - 1, 1)) ** 0.5
            sat[k] = (m, sd)
        R, K = sat.get("R", (0, 0))[0], sat.get("K", (1, 0))[0]

        def ons(k):
            return (sat[k][0] - R) / max(K - R, 1e-9) if k in sat else float("nan")
        print("%-3s %-9s " % (b, ad) + "  ".join("%5.1f +-%4.1f " % sat[k] for k in kollar)
              + "  %5.2f   %5.2f  (%.0fs)" % (ons("TM"), ons("TF"), time.time() - t0))
        sys.stdout.flush()


if __name__ == "__main__":
    import sys
    tablo_yaz(int(sys.argv[1]) if len(sys.argv) > 1 else 6,
              sys.argv[2].split(",") if len(sys.argv) > 2 else ["R", "G", "TM", "TF", "K"])
