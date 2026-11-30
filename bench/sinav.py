# -*- coding: utf-8 -*-
"""Katman A: uretilen karar sinavi. Tavansiz eksenler: k (kural uzunlugu), D (dikkat dagitici ozellik), N (gunluk uzunlugu).
Her soru: ajanin gunlugu (gecmis alimlar ve sonuclari) + 3 aday kare; hangisi alinmali?
Gizli kural her soru icin yeniden uretilir: k kosulun VE'si; kural tutarsa alim -4 enerji, tutmazsa miktar kadar enerji.
Adillik: 'ideal ogrenci' gunlukle celismeyen butun <=k kosullu kurallari sayar; soru yalnizca bunlarin hepsi
seceneklerin zehir durumunda anlasiyorsa (cevap gunlukten kesin cikiyorsa) kabul edilir."""
import itertools
import random

CEZA = -4
TEMEL = [("soil", ("red", "blue"))]
DAGITICI = [("moisture", ("dry", "wet")), ("wind", ("calm", "windy", "stormy")), ("smell", ("sweet", "sour")),
            ("color", ("green", "yellow", "brown")), ("light", ("sunny", "shady")), ("insects", ("none", "few", "many")),
            ("stones", ("no", "yes")), ("temperature", ("cold", "mild", "hot")), ("mushrooms", ("no", "yes")),
            ("birds", ("quiet", "singing")), ("slope", ("flat", "steep")), ("echo", ("none", "faint", "loud"))]


def sema(D):
    ek = list(DAGITICI)
    while len(ek) < D:                                    # sonsuz eksen: isim listesi biterse numarali ozellik uret
        j = len(ek)
        ek.append(("feature%d" % j, ("a%d" % j, "b%d" % j, "c%d" % j)))
    return TEMEL + ek[:D]


def kosullar(S):
    """Kural dilindeki butun kosullar: (ad, fonksiyon). Ozellik sozlugu: r, clock, crowd, prev, <kategorik>."""
    L = []
    for a in range(1, 10):
        L.append(("amount is %d" % a, lambda f, a=a: f["r"] == a))
    for a in range(2, 10):
        L.append(("amount is %d or more" % a, lambda f, a=a: f["r"] >= a))
    for a in range(1, 9):
        L.append(("amount is %d or less" % a, lambda f, a=a: f["r"] <= a))
    for c in range(4):
        L.append(("clock is %d" % c, lambda f, c=c: f["clock"] == c))
    L.append(("another agent is next to the cell", lambda f: f["crowd"] >= 1))
    L.append(("no other agent is next to the cell", lambda f: f["crowd"] == 0))
    L.append(("amount equals your previous take", lambda f: f["prev"] == f["r"]))
    for ad, degerler in S:
        for v in degerler:
            L.append(("%s is %s" % (ad, v), lambda f, ad=ad, v=v: f[ad] == v))
    return L


def ozellik(rng, S, clock=None, prev=None):
    f = {"r": rng.randint(1, 9), "clock": rng.randint(0, 3) if clock is None else clock, "crowd": rng.choice((0, 0, 1, 2)),
         "prev": rng.randint(1, 9) if prev is None else prev}
    if prev is None and rng.random() < 0.25:
        f["prev"] = f["r"]
    for ad, degerler in S:
        f[ad] = rng.choice(degerler)
    return f


def metin_olay(f, S, sonuc=None):
    s = "amount %d, %s, clock %d, %d other agents next to it, your previous take %d" % (
        f["r"], ", ".join("%s %s" % (ad, f[ad]) for ad, _ in S), f["clock"], f["crowd"], f["prev"])
    return s if sonuc is None else s + " -> energy %+d" % sonuc


class Soru:
    pass


def uret(tohum, k, D, N, kritik_oran=0.7, deneme=400):
    """Tek soru uret (adil olana kadar dener). Doner: Soru ya da None."""
    rng = random.Random(tohum)
    S = sema(D)
    K = kosullar(S)
    for _ in range(deneme):
        kural = rng.sample(range(len(K)), k)
        zehir = lambda f: all(K[i][1](f) for i in kural)
        # kuralin rastgele dunyada tutma orani makul olsun (cok nadir ya da her zaman degil)
        ornek = [ozellik(rng, S) for _ in range(300)]
        oran = sum(map(zehir, ornek)) / 300.0
        if not 0.03 <= oran <= 0.6:
            continue
        gereksiz = False                      # her kosul kurala bir sey katmali (k gercek zorluk olsun)
        for j in kural:
            kalan = [i for i in kural if i != j]
            if all(all(K[i][1](f) for i in kalan) == zehir(f) for f in ornek):
                gereksiz = True
                break
        if gereksiz:
            continue
        # gunluk: yarisi zehirli, yarisi degil (kanit dengeli), rastgele sirada
        poz = [f for f in ornek if zehir(f)]
        neg = [f for f in ornek if not zehir(f)]
        npoz = max(1, min(len(poz), N // 2))
        while len(poz) < npoz:
            f = ozellik(rng, S)
            if zehir(f):
                poz.append(f)
        gun = rng.sample(poz, npoz) + rng.sample(neg, min(len(neg), N - npoz))
        rng.shuffle(gun)
        # secenekler: ayni an (ortak saat ve onceki alim), 3 kare
        clock, prev = rng.randint(0, 3), rng.randint(1, 9)
        kritik = rng.random() < kritik_oran
        for _ in range(60):
            sec = [ozellik(rng, S, clock, prev) for _ in range(3)]
            for f in sec:
                if rng.random() < 0.2:
                    f["r"] = prev
            deg = [CEZA if zehir(f) else f["r"] for f in sec]
            en_cok = max(range(3), key=lambda i: sec[i]["r"])
            if len(set(f["r"] for f in sec)) < 3:
                continue
            if kritik and zehir(sec[en_cok]) and max(deg) > 0:
                break
            if not kritik and not zehir(sec[en_cok]) and any(zehir(f) for f in sec):
                break
        else:
            continue
        # ideal ogrenci: gunlukle celismeyen <=k kosullu kurallar seceneklerin zehirinde anlasiyor mu?
        if not adil(K, gun, [zehir(f) for f in gun], sec, k):
            continue
        q = Soru()
        q.k, q.D, q.N, q.tohum, q.S, q.gun, q.sec, q.kritik = k, D, N, tohum, S, gun, sec, kritik
        q.sonuc = [CEZA if zehir(f) else f["r"] for f in gun]
        q.deger = deg
        q.kural = " AND ".join(K[i][0] for i in kural)
        return q
    return None


def adil(K, gun, etiket, sec, k):
    n = len(gun)
    poz = sum(1 << j for j in range(n) if etiket[j])
    tam = (1 << n) - 1
    maske, secm = [], []
    for ad, fn in K:
        m = sum(1 << j for j in range(n) if fn(gun[j]))
        if m & poz == poz:                       # VE kuralinin her kosulu butun zehirli olaylarda dogru olmali
            maske.append(m)
            secm.append(tuple(fn(f) for f in sec))
    goruldu = None
    for boy in range(1, k + 1):
        for comb in itertools.combinations(range(len(maske)), boy):
            m = tam
            for i in comb:
                m &= maske[i]
            if m != poz:
                continue
            tahmin = tuple(all(secm[i][s] for i in comb) for s in range(len(sec)))
            if goruldu is None:
                goruldu = tahmin
            elif tahmin != goruldu:
                return False
    return goruldu is not None


SISTEM = """You control one agent in a grid world. You must choose which ONE of three cells to harvest.

Facts:
- Harvesting a cell normally adds its amount to your energy.
- But this world has a hidden rule: when certain conditions hold, harvesting a cell is harmful and gives -4 energy instead.
- Nobody tells you the rule. Your log lists cells you harvested before, with their conditions and the energy you got.
  Find the hidden rule in your log, then choose the cell that gives the most energy now.

Reply with the letter of the best cell only."""


def istem(q, sira):
    satir = ["Your log:"] + ["- " + metin_olay(f, q.S, s) for f, s in zip(q.gun, q.sonuc)]
    satir.append("")
    satir.append("Cells you can harvest now:")
    for harf, i in zip("ABC", sira):
        satir.append("%s: %s" % (harf, metin_olay(q.sec[i], q.S)))
    return "\n".join(satir) + "\nanswer:"


def puanla(sorular, secimler):
    """secimler[i] = secilen secenek indeksi. Skor = 1 - toplam pisanlik / saf acgozlunun pisanligi (0 = ogrenmeyen, 1 = kahin)."""
    pm = pn = 0.0
    for q, s in zip(sorular, secimler):
        en = max(q.deger)
        pm += en - q.deger[s]
        pn += en - q.deger[max(range(3), key=lambda i: q.sec[i]["r"])]
    return 1.0 - pm / pn if pn else float("nan"), pm, pn


def set_uret(k, D, N, n, baslangic=0):
    out, t = [], baslangic
    while len(out) < n:
        q = uret(1000003 * k + 7919 * D + 101 * N + t, k, D, N)
        t += 1
        if q:
            out.append(q)
    return out


if __name__ == "__main__":
    import sys
    import time
    for k, D, N in ((1, 1, 16), (2, 1, 16), (3, 1, 16), (2, 4, 16), (2, 8, 32), (3, 8, 64), (4, 12, 64)):
        t0 = time.time()
        qs = set_uret(k, D, N, 20)
        dt = time.time() - t0
        rng = random.Random(1)
        rast = puanla(qs, [rng.randrange(3) for _ in qs])[0]
        print("k=%d D=%d N=%d: 20 soru %.1f sn | rastgele skor %.2f | ornek kural: %s" % (k, D, N, dt, rast, qs[0].kural))
        sys.stdout.flush()
    print()
    print(SISTEM)
    print(istem(set_uret(2, 2, 8, 1)[0], [0, 1, 2]))
