# -*- coding: utf-8 -*-
"""Ajan dunyasi v0 cekirdegi. Kurallari kod uygular; beyin (politika) yalnizca hamle secer."""
import math
import random

DIRS = (("N", 0, -1), ("S", 0, 1), ("E", 1, 0), ("W", -1, 0))
YON = dict((L, (dx, dy)) for L, dx, dy in DIRS)

VARSAYILAN = {
    "W": 32, "H": 32, "sigma": 5.5, "carpan": 11.0, "ova": 1, "buyume": 0.12,
    "n0": 40, "e0": 20, "ureme": 40, "omur": [150, 250],
    "sonuc": {"9": -10}, "temp0": [0.3, 1.0], "temp_mut": 0.2, "toplu": 8,
}


def gini(xs):
    xs = sorted(x for x in xs if x > 0)
    n = len(xs)
    if n < 2:
        return 0.0
    c = sum((i + 1) * x for i, x in enumerate(xs))
    return (2.0 * c) / (n * float(sum(xs))) - (n + 1.0) / n


class Dunya:
    def __init__(self, ayar=None, tohum=0, miras=False):
        self.a = dict(VARSAYILAN)
        self.a.update(ayar or {})
        self.rng = random.Random(tohum)
        self.miras = miras
        self.W, self.H = self.a["W"], self.a["H"]
        self.sonuc = dict((int(k), v) for k, v in self.a["sonuc"].items())
        W, H = self.W, self.H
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
        self.res = [self.rng.randint(0, c) for c in self.cap]
        # toprak: 4x4 bloklar halinde mavi (1) / kirmizi (0); ajanlar gorur. Kural merdiveni basamak 2 icin.
        self.toprak = [((x // 4) + (y // 4)) % 2 for y in range(H) for x in range(W)]
        self.kural = self.a.get("kural")
        self.ajanlar = {}
        self.dolu = {}
        self.sonraki = 0
        self.tur = 0
        self.olen = [0, 0]
        self.olcum = {"llm": 0, "uyum": 0, "refleks": 0, "onbellek": 0, "istek": 0}
        bos = [(x, y) for y in range(H) for x in range(W)]
        self.rng.shuffle(bos)
        for x, y in bos[: self.a["n0"]]:
            self.yeni_ajan(x, y, self.a["e0"], None)

    def yeni_ajan(self, x, y, e, ebeveyn):
        i = self.sonraki
        self.sonraki += 1
        if ebeveyn is None:
            temp = self.rng.uniform(*self.a["temp0"])
            esik = self.rng.uniform(*self.a["esik0"]) if "esik0" in self.a else 0.0
            tablo, tablo2, kusak, kok = {}, {}, 0, i
        else:
            temp = ebeveyn["temp"] * math.exp(self.rng.gauss(0, self.a["temp_mut"]))
            temp = min(2.0, max(0.05, temp))
            esik = min(1.0, max(0.0, ebeveyn["esik"] + self.rng.gauss(0, self.a.get("esik_mut", 0.05)))) if "esik0" in self.a else 0.0
            tablo = dict((k, list(v)) for k, v in ebeveyn["tablo"].items()) if self.miras else {}
            tablo2 = dict((k, list(v)) for k, v in ebeveyn.get("tablo2", {}).items()) if self.miras else {}
            kusak, kok = ebeveyn["kusak"] + 1, ebeveyn["kok"]
        aj = {"id": i, "x": x, "y": y, "e": e, "yas": 0, "omur": self.rng.randint(*self.a["omur"]),
              "temp": temp, "esik": esik, "tablo": tablo, "tablo2": tablo2, "kusak": kusak, "kok": kok}
        self.ajanlar[i] = aj
        self.dolu[(x, y)] = i
        return aj

    def kazanc(self, r, i=None):
        k = getattr(self, "kural", None)            # eski kayitlardan surdurulen dunyalarda yok
        if k:
            if k["tip"] == "esik" and r >= k["min"]:
                return k["deger"]
            if k["tip"] == "toprak" and r == k["miktar"] and i is not None and self.toprak[i] == k["toprak"]:
                return k["deger"]
            return r
        return self.sonuc.get(r, r)

    def hucre(self, aj, L):
        if L == "T":
            return aj["y"] * self.W + aj["x"]
        x = (aj["x"] + YON[L][0]) % self.W
        y = (aj["y"] + YON[L][1]) % self.H
        return y * self.W + x

    def secenekler(self, aj):
        out = []
        r = self.res[aj["y"] * self.W + aj["x"]]
        if r > 0:
            out.append(("T", r))
        for L, dx, dy in DIRS:
            x = (aj["x"] + dx) % self.W
            y = (aj["y"] + dy) % self.H
            if (x, y) not in self.dolu:
                out.append((L, self.res[y * self.W + x]))
        return out

    def uzak(self, a, b):
        dx = abs(a["x"] - b["x"])
        dy = abs(a["y"] - b["y"])
        return min(dx, self.W - dx) + min(dy, self.H - dy) >= 3

    def isle(self, aj, h, sayac):
        if h == "T":
            i = aj["y"] * self.W + aj["x"]
            r = self.res[i]
            if r > 0:
                delta = self.kazanc(r, i)
                aj["e"] += delta
                self.res[i] = 0
                t = aj["tablo"].setdefault(r, [0, 0])
                t[0] += delta
                t[1] += 1
                t = aj.setdefault("tablo2", {}).setdefault((r, self.toprak[i] if hasattr(self, "toprak") else 0), [0, 0])
                t[0] += delta
                t[1] += 1
                sayac["alim"] += 1
                if delta < 0:
                    sayac["zehir"] += 1
        elif h in YON:
            x = (aj["x"] + YON[h][0]) % self.W
            y = (aj["y"] + YON[h][1]) % self.H
            if (x, y) not in self.dolu:
                del self.dolu[(aj["x"], aj["y"])]
                aj["x"], aj["y"] = x, y
                self.dolu[(x, y)] = aj["id"]
        aj["e"] -= 1
        aj["yas"] += 1
        if aj["e"] <= 0 or aj["yas"] >= aj["omur"]:
            sayac["ac" if aj["e"] <= 0 else "yasli"] += 1
            del self.dolu[(aj["x"], aj["y"])]
            del self.ajanlar[aj["id"]]
            self.olen[0] += 1
            self.olen[1] += aj["yas"]
            return
        if aj["e"] >= self.a["ureme"]:
            bos = []
            for L, dx, dy in DIRS:
                x = (aj["x"] + dx) % self.W
                y = (aj["y"] + dy) % self.H
                if (x, y) not in self.dolu:
                    bos.append((x, y))
            if bos:
                x, y = self.rng.choice(bos)
                ce = aj["e"] // 2
                aj["e"] -= ce
                self.yeni_ajan(x, y, ce, aj)
                sayac["dogum"] += 1

    def adim(self, politika):
        self.tur += 1
        self.tur_danis = 0
        buy, rng, res, cap = self.a["buyume"], self.rng, self.res, self.cap
        for i in range(len(res)):
            if res[i] < cap[i] and rng.random() < buy:
                res[i] += 1
        ids = list(self.ajanlar)
        rng.shuffle(ids)
        sayac = {"dogum": 0, "ac": 0, "yasli": 0, "alim": 0, "zehir": 0}
        B = self.a["toplu"]
        while ids:
            grup, kalan = [], []
            for i in ids:
                aj = self.ajanlar[i]
                if len(grup) < B and all(self.uzak(aj, g[0]) for g in grup):
                    grup.append((aj, self.secenekler(aj)))
                else:
                    kalan.append(i)
            for (aj, sec), h in zip(grup, politika(self, grup)):
                self.isle(aj, h, sayac)
            ids = kalan
        return sayac


# ------------------------------------------------------------ politikalar
def bilgi_saf(d, aj, r, L=None):
    return r


def bilgi_kahin(d, aj, r, L=None):
    return d.kazanc(r, d.hucre(aj, L) if L else None)


def bilgi_tablo(d, aj, r, L=None):
    t = aj["tablo"].get(r)
    return t[0] / float(t[1]) if t else r


def bilgi_tablo2(d, aj, r, L=None):
    t = aj["tablo2"].get((r, d.toprak[d.hucre(aj, L)])) if L else None
    return t[0] / float(t[1]) if t else r


def degerler(bilgi, d, aj, sec):
    out = []
    for L, r in sec:
        g = bilgi(d, aj, r, L)
        out.append(g if L == "T" else max(g, 0.0) - 0.5)
    return out


def tekli(f):
    def p(d, grup):
        return [f(d, aj, sec) if sec else None for aj, sec in grup]
    return p


def rastgele(d, aj, sec):
    return d.rng.choice(sec)[0]


def acgozlu(bilgi):
    def f(d, aj, sec):
        vs = degerler(bilgi, d, aj, sec)
        en = max(vs)
        return d.rng.choice([L for (L, _), v in zip(sec, vs) if v == en])
    return f


def ayni(sec):
    return all(L != "T" and r == sec[0][1] for L, r in sec)


def llm_politika(karar, notlu, danis=None, maliyet=0.0):
    """karar(d, [(ajan, sirali_secenekler)], notlu) -> [{harf: olasilik}]
    danis: ikinci (buyuk) beyin. Kucuk beynin en guclu onerisi ajanin 'esik' geninden dusukse buyuk beyne sorulur;
    her danisma ajana 'maliyet' kadar enerjiye mal olur."""
    bilgi = bilgi_tablo if notlu else bilgi_saf

    def p(d, grup):
        out = [None] * len(grup)
        sor = []
        for k, (aj, sec) in enumerate(grup):
            if not sec:
                continue
            if len(sec) == 1 or ayni(sec):
                out[k] = d.rng.choice(sec)[0]
                d.olcum["refleks"] += 1
                continue
            j = d.rng.randrange(len(sec))
            sor.append((k, aj, sec[j:] + sec[:j]))
        if sor:
            cevap = karar(d, [(aj, sira) for _, aj, sira in sor], notlu)
            if danis is not None:
                kim = [j for j, ((k, aj, sira), o) in enumerate(zip(sor, cevap))
                       if max([o.get(L, 0.0) for L, _ in sira] or [1.0]) < aj["esik"]]
                if kim:
                    yeni = danis(d, [(sor[j][1], sor[j][2]) for j in kim], notlu)
                    for j, o in zip(kim, yeni):
                        cevap[j] = o
                        sor[j][1]["e"] -= maliyet
                        d.olcum["danis"] = d.olcum.get("danis", 0) + 1
                        d.tur_danis += 1
            for (k, aj, sira), olas in zip(sor, cevap):
                ps = [max(olas.get(L, 0.0), 1e-9) for L, _ in sira]
                vs = degerler(bilgi, d, aj, sira)
                d.olcum["llm"] += 1
                if vs[ps.index(max(ps))] == max(vs):
                    d.olcum["uyum"] += 1
                t = 1.0 / max(aj["temp"], 0.05)
                ws = [q ** t for q in ps]
                x = d.rng.random() * sum(ws)
                L = sira[-1][0]
                for (L, _), w in zip(sira, ws):
                    x -= w
                    if x <= 0:
                        break
                out[k] = L
        return out
    return p


POLITIKA = {"R": tekli(rastgele), "G": tekli(acgozlu(bilgi_saf)), "K": tekli(acgozlu(bilgi_kahin)),
            "T": tekli(acgozlu(bilgi_tablo)), "TM": tekli(acgozlu(bilgi_tablo)),
            "TS": tekli(acgozlu(bilgi_tablo2)), "TSM": tekli(acgozlu(bilgi_tablo2))}
MIRAS = {"TS": False, "TSM": True, "R": False, "G": False, "K": False, "T": False, "TM": True, "L0": False, "L1": False, "L2": True}
KOL_ADI = {"R": "Rastgele", "G": "Acgozlu (saf)", "K": "Kahin (kurali bilen)", "T": "Tecrube tablosu",
           "TM": "Tablo + miras", "L0": "LLM, hafizasiz", "L1": "LLM, tecrubeli", "L2": "LLM, tecrube + miras"}
