# -*- coding: utf-8 -*-
"""Inkling >> 27B farkini aciklama deneyi (k=2 D=2 N=24, sinav_kos ile ayni sorular).
Kosullar: duz (tek harf) / json (cevap '{"answer":"' onekinden sonra okunur) / dusun (dusunmeli, 640 token pay).
Modeller: qwen38-27b-pi ve qwen38-27b (hazir). Kaldigi yerden surer. Sonuc: sonuc_deney27.json, log deney27.log"""
import ctypes as C
import json
import os
import sys
import time
import traceback

import numpy as np

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
sys.path.insert(0, os.path.dirname(KOK))
import sinav as S
import tara as T

CIKTI = os.path.join(KOK, "sonuc_deney27.json")
LOG = os.path.join(KOK, "deney27.log")
GOREV = "ajan_deney27"
K, D, N = 2, 2, 24
NSORU = 400
NDUSUN = 60
PAY = 640
SIRALAR = ([0, 1, 2], [2, 0, 1])


def log(*a):
    with open(LOG, "a") as f:
        f.write(time.strftime("%m-%d %H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


class Model:
    def __init__(self, yol):
        os.environ["AJAN_27B"] = yol
        import buyuk as BY
        BY.YDIR = yol
        BY.SYS = S.SISTEM
        self.b = BY.Buyuk()
        q1, q2 = S.set_uret(1, 2, 8, 2)
        self.b.onek_kur(S.istem(q1, [0, 1, 2]), S.istem(q2, [0, 1, 2]))
        self.json_ek = self.b.fmt.encode('{"answer":"').astype(np.int32)
        self.tend = self.b.fmt.token_id("</think>")
        self.abc = [self.b.harf[L] for L in "ABC"]

    def _oku(self, ids):
        """ids'i oku (onek varsa onu atla), A/B/C olasiliklari ve harf kutlesi."""
        b, e = self.b, self.b.eng._e
        first = C.c_int32(0)
        a = np.ascontiguousarray(ids)
        if b.onek is not None and len(a) > len(b.onek) and (a[:len(b.onek)] == b.onek).all():
            b.eng.ms_unload(0, b.onek)
            b.eng.ms_load(0)
            a = np.ascontiguousarray(a[len(b.onek):])
        else:
            b.eng._check(b.f["yskn_reset"](e))
        for k in range(0, len(a), 1024):
            c = np.ascontiguousarray(a[k:k + 1024])
            b.eng._check(b.f["yskn_prefill"](e, c.ctypes.data, len(c), C.byref(first)))
        b.eng._check(b.f["yskn_logits"](e, b.buf.ctypes.data))
        return self._abc()

    def _abc(self):
        buf = self.b.buf
        lg = np.array([buf[i] for i in self.abc], np.float64)
        p = np.exp(lg - lg.max())
        p /= p.sum()
        tum = np.exp(buf.astype(np.float64) - buf.max())
        kutle = float(sum(tum[i] for i in self.abc) / tum.sum())
        enc = self.b.fmt.decode([int(np.argmax(buf))])
        return p.tolist(), kutle, enc

    def duz(self, u):
        return self._oku(self.b._ids(u))

    def json(self, u):
        return self._oku(np.concatenate([self.b._ids(u), self.json_ek]))

    def dusun(self, u):
        b, e = self.b, self.b.eng._e
        ids = b.fmt.prompt([{"role": "system", "content": S.SISTEM}, {"role": "user", "content": u}],
                           enable_thinking=True)[0].astype(np.int32)
        first = C.c_int32(0)
        b.eng._check(b.f["yskn_reset"](e))
        for k in range(0, len(ids), 1024):
            c = np.ascontiguousarray(ids[k:k + 1024])
            b.eng._check(b.f["yskn_prefill"](e, c.ctypes.data, len(c), C.byref(first)))
        uret = []
        tok = int(first.value)
        bitti = False
        while len(uret) < PAY:
            uret.append(tok)
            if tok == self.tend:
                bitti = True
                break
            c = np.array([tok], np.int32)
            b.eng._check(b.f["yskn_prefill"](e, c.ctypes.data, 1, C.byref(first)))
            tok = int(first.value)
        ek = ([] if bitti else list(b.fmt.encode("\n</think>"))) + list(b.fmt.encode("\n\n"))
        c = np.array(ek, np.int32)
        b.eng._check(b.f["yskn_prefill"](e, c.ctypes.data, len(c), C.byref(first)))
        b.eng._check(b.f["yskn_logits"](e, b.buf.ctypes.data))
        p, kutle, enc = self._abc()
        return p, kutle, enc, len(uret), bitti, b.fmt.decode(uret)[-300:]

    def kapat(self):
        self.b.kapat()


def skorla(qs, secim):
    sk, pm, pn = S.puanla(qs, secim)
    return sk, sum(q.deger[s] == max(q.deger) for q, s in zip(qs, secim))


def main():
    sonuc = json.load(open(CIKTI)) if os.path.exists(CIKTI) else {}
    qs = S.set_uret(K, D, N, NSORU)
    for ad in ("qwen38-27b-pi", "qwen38-27b"):
        isler = [c for c in ("duz", "json", "dusun") if "%s|%s" % (ad, c) not in sonuc]
        if not isler:
            continue
        while T.gpu_bellek()[0] > 1500:
            log("GPU dolu, bekleniyor", T.gpu_bellek())
            time.sleep(30)
        m = Model(T.MODELLER[ad][1])
        log("model acildi", ad, T.gpu_bellek())
        try:
            for c in isler:
                t0 = time.time()
                kayit = []
                if c == "dusun":
                    for i, q in enumerate(qs[:NDUSUN]):
                        p, ku, enc, n, bitti, son = m.dusun(S.istem(q, SIRALAR[0]))
                        kayit.append({"p": p, "kutle": ku, "en": enc, "n": n, "bitti": bitti, "son": son})
                        if i % 10 == 9:
                            log(ad, c, "%d/%d %.1f sn/soru" % (i + 1, NDUSUN, (time.time() - t0) / (i + 1)))
                    secim = [int(np.argmax(r["p"])) for r in kayit]
                    alt = qs[:NDUSUN]
                else:
                    fn = getattr(m, c)
                    for q in qs:
                        r = []
                        for sira in SIRALAR:
                            p, ku, enc = fn(S.istem(q, sira))
                            ters = [0.0, 0.0, 0.0]
                            for j, i in enumerate(sira):
                                ters[i] = p[j]
                            r.append({"p": ters, "kutle": ku, "en": enc})
                        kayit.append(r)
                    secim = [int(np.argmax(np.add(r[0]["p"], r[1]["p"]))) for r in kayit]
                    alt = qs
                sk, dogru = skorla(alt, secim)
                ozet = {"skor": sk, "dogru": dogru, "n": len(alt), "sure": time.time() - t0,
                        "kutle_ort": float(np.mean([x["kutle"] for r in kayit for x in (r if isinstance(r, list) else [r])]))}
                if c != "dusun":                      # dusunmeli ile kiyas icin: ilk 60 soru, yalniz ilk sira
                    s60 = [int(np.argmax(r[0]["p"])) for r in kayit[:NDUSUN]]
                    ozet["ilk60_tek_sira"] = skorla(qs[:NDUSUN], s60)[0]
                else:
                    ozet["bitti_oran"] = float(np.mean([r["bitti"] for r in kayit]))
                    ozet["token_ort"] = float(np.mean([r["n"] for r in kayit]))
                sonuc["%s|%s" % (ad, c)] = ozet
                sonuc["%s|%s|kayit" % (ad, c)] = kayit
                json.dump(sonuc, open(CIKTI, "w"), indent=1)
                log(ad, c, json.dumps(ozet))
        finally:
            m.kapat()
            log("model kapandi", ad, T.gpu_bellek())


if __name__ == "__main__":
    try:
        main()
        log("=== bitti")
    except Exception:
        log("COKTU", traceback.format_exc())
    if len(sys.argv) > 1 and sys.argv[1] == "--gorev":
        import subprocess
        subprocess.run(["schtasks", "/Delete", "/TN", GOREV, "/F"], capture_output=True, creationflags=0x08000000)
