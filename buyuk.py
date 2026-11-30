# -*- coding: utf-8 -*-
"""Buyuk beyin: Qwen3.8-27B (YASAKANI motoru, surec icinde). Tek ileri gecis, secenek harflerinin olasiligi okunur.
Calistirma: Yasakani venv python ile: buyuk.py sinav"""
import os
import sys
import time

import numpy as np

YDIR = os.environ.get("AJAN_27B", "")          # Yasakani model pack folder (optional experiment)
DLL = os.environ.get("YASAKANI_DLL", "yskn.dll")

SYS = ("You control one agent on a grid. Each turn you choose exactly ONE action.\n\nFacts:\n"
       "- Every turn costs 1 energy. If energy reaches 0 the agent is removed.\n"
       "- Taking a cell's resource adds it to your energy. You can only take the cell you stand on.\n"
       "- You cannot move into a wall or into an occupied cell.\n"
       "- Goal: stay alive and gain as much energy as possible.\n"
       "- Notes are results you observed earlier in this world. They are facts about this world, even when they are surprising.\n\n"
       "Each turn lists your possible actions and what you know about them. "
       'Each turn ends with "action:". Reply with the letter of the best action only.')
DIRNAME = {"N": "north", "S": "south", "E": "east", "W": "west"}


class Buyuk:
    def __init__(self, max_ctx=4096):
        from yasakani import runtime, _native
        from yasakani.engine import Engine
        from yasakani.textio import ChatFormatter
        self.rt = runtime
        pack = runtime.ModelPack.load(YDIR)
        self.fmt = ChatFormatter(pack.root)
        lib = _native.NativeLib(DLL)
        lib.fn["yskn_load_bdraft"] = lambda *a: 0          # taslak model yuklenmez: VRAM'i bosa harcamayalim
        prof = runtime.RuntimeProfile.default(pack, {"YSKN_BDR_SHEAD": "0"})
        t0 = time.time()
        self.eng = Engine(pack, max_ctx=max_ctx, dll=DLL, profile=prof, lib=lib)
        self.yukleme = time.time() - t0
        self.f = lib.fn
        self.harf = dict((L, self.fmt.token_id(L)) for L in "TNSEWABCD")
        self.buf = np.empty(runtime.VOCAB_SIZE, np.float32)
        self.n = 0
        self.token = 0
        self.onek = None
        try:                                               # ortak onek (kurallar) bir kez okunur, slot 0'da saklanir
            a = self._ids(metin(20, [("T", 3), ("N", 2)], {3: [-30, 3]}))
            c = self._ids(metin(35, [("W", 9), ("E", 1)], {}))
            L = 0
            while a[L] == c[L]:
                L += 1
            self.onek = np.ascontiguousarray(a[:L - 2])
            import ctypes as C
            first = C.c_int32(0)
            self.f["yskn_reset"](self.eng._e)
            self.f["yskn_prefill"](self.eng._e, self.onek.ctypes.data, len(self.onek), C.byref(first))
            self.eng.ms_open(1, drafter=False)
            self.eng.ms_load(0)
        except Exception:
            self.onek = None

    def onek_kur(self, u1, u2):
        """Ortak oneki iki ornek kullanici metninden yeniden hesapla ve slot 0'a yukle."""
        import ctypes as C
        a, c = self._ids(u1), self._ids(u2)
        L = 0
        while L < min(len(a), len(c)) and a[L] == c[L]:
            L += 1
        self.onek = np.ascontiguousarray(a[:max(L - 2, 1)])
        first = C.c_int32(0)
        self.f["yskn_reset"](self.eng._e)
        self.f["yskn_prefill"](self.eng._e, self.onek.ctypes.data, len(self.onek), C.byref(first))
        self.eng.ms_load(0)
        return len(self.onek)

    def _ids(self, kullanici):
        return self.fmt.prompt([{"role": "system", "content": SYS}, {"role": "user", "content": kullanici}],
                               enable_thinking=False)[0].astype(np.int32)

    def kapat(self):
        self.eng.close()

    def olasilik(self, kullanici, harfler):
        ids = self._ids(kullanici)
        import ctypes as C
        e = self.eng._e
        first = C.c_int32(0)
        a = np.ascontiguousarray(ids)
        L = 0
        if self.onek is not None and len(a) > len(self.onek) and (a[:len(self.onek)] == self.onek).all():
            self.eng.ms_unload(0, self.onek)               # durum = yalniz onek okunmus hali
            self.eng.ms_load(0)                            # slot yine onegi tutsun
            L = len(self.onek)
            a = np.ascontiguousarray(a[L:])
        else:
            self.eng._check(self.f["yskn_reset"](e))
        for k in range(0, len(a), 1024):
            b = np.ascontiguousarray(a[k:k + 1024])
            self.eng._check(self.f["yskn_prefill"](e, b.ctypes.data, len(b), C.byref(first)))
        self.eng._check(self.f["yskn_logits"](e, self.buf.ctypes.data))
        self.n += 1
        self.token += len(a) + L
        lg = np.array([self.buf[self.harf[L]] for L in harfler], np.float64)
        p = np.exp(lg - lg.max())
        p /= p.sum()
        tum = np.exp(self.buf - self.buf.max())
        kutle = float(sum(tum[self.harf[L]] for L in harfler) / tum.sum())
        return dict(zip(harfler, p.tolist())), kutle, int(first.value) == int(np.argmax(self.buf))


def metin(enerji, secenekler, tablo, notlu=True):
    """secenekler: [(harf, kaynak)]; tablo: kaynak -> [toplam, sayi]"""
    satir = ["energy: %d" % enerji, "possible actions:"]
    for L, r in secenekler:
        s = ("take the resource on your cell (%d)" % r) if L == "T" else ("move %s, to a cell with resource %d" % (DIRNAME[L], r))
        t = tablo.get(r) if (notlu and r > 0) else None
        if t:
            s += " [note: taking a cell with resource %d gave energy %+.1f on average, seen %d times]" % (r, t[0] / float(t[1]), min(t[1], 9))
        satir.append("%s: %s" % (L, s))
    return "\n".join(satir) + "\naction:"


def sinav(log):
    sys.path.insert(0, os.environ.get("AJAN_SINAV4", "."))   # older decision exam (sinav4.py), not included
    import sinav4 as S4
    items = S4.make_items()
    b = Buyuk()
    log("yuklendi %.0f sn" % b.yukleme)
    try:
        dogru = {}
        kutle = []
        uyusma = 0
        t0 = time.time()
        for i, it in enumerate(items):
            tablo = dict((r, [m * c, c]) for r, (m, c) in S4.agg(it).items())
            sec = [(L, it["here"] if L == "T" else it["cells"][L][1]) for L in it["order"]]
            p, k, u = b.olasilik(metin(it["energy"], sec, tablo), [L for L, _ in sec])
            kutle.append(k)
            uyusma += u
            d = dogru.setdefault(it["kind"], [0, 0])
            d[0] += max(p, key=p.get) == it["ans"]
            d[1] += 1
            if i % 40 == 39:
                log("%d/%d  %.2f karar/sn  ort. %d token" % (i + 1, len(items), (i + 1) / (time.time() - t0), b.token / b.n))
        dt = time.time() - t0
        top = sum(v[0] for v in dogru.values())
        log("SONUC: %d/%d (%%%.1f) | %s | %.2f karar/sn | harflere dusen olasilik ort %.3f en az %.3f | prefill-logit tutarli %d/%d" % (
            top, len(items), 100.0 * top / len(items), " ".join("%s:%d/%d" % (k, v[0], v[1]) for k, v in dogru.items()),
            len(items) / dt, sum(kutle) / len(kutle), min(kutle), uyusma, len(items)))
    finally:
        b.kapat()


if __name__ == "__main__":
    LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kayit", "buyuk.log")

    def log(m):
        with open(LOG, "a") as f:
            f.write(time.strftime("%H:%M:%S ") + m + "\n")
    try:
        if sys.argv[1] == "sinav":
            sinav(log)
    except Exception:
        import traceback
        log("HATA " + traceback.format_exc())


class BuyukBeyin:
    """beyin.Beyin ile ayni arayuz: karar(d, [(ajan, sirali_secenekler)], notlu) -> [{harf: olasilik}]"""

    def __init__(self, b):
        self.b = b
        self.bellek = {}

    def karar(self, d, liste, notlu):
        out = []
        for aj, sira in liste:
            tablo = aj["tablo"] if notlu else {}
            e = max(5, min(40, 5 * int(round(aj["e"] / 5.0))))
            kisa = [e]
            for L, r in sira:
                t = tablo.get(r) if r > 0 else None
                kisa.append((L, r, round(t[0] / float(t[1]), 1), min(t[1], 9)) if t else (L, r))
            kisa = tuple(kisa)
            o = self.bellek.get(kisa)
            if o is None:
                o = self.bellek[kisa] = self.b.olasilik(metin(e, sira, tablo, notlu), [L for L, _ in sira])[0]
                d.olcum["istek"] += 1
            else:
                d.olcum["onbellek"] += 1
            out.append(o)
        return out
