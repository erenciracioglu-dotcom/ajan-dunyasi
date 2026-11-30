# -*- coding: utf-8 -*-
"""Katman A kosturucu: modeller x (k, D) ayarlari. Her soru iki farkli secenek sirasiyla sorulur, olasiliklar ortalanir.
Kullanim (Yasakani venv python'u): python sinav_kos.py [model,model,...] [soru sayisi]
Sonuclar: sonuc_sinav/<model>.json (ayar -> skor, pisanlik, soru sayisi, sure). Kaldigi yerden surer."""
import http.client
import json
import math
import os
import sys
import time
import traceback

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import sinav as S
import tara as T

CIKTI = os.path.join(KOK, "sonuc_sinav2")
LOG = os.path.join(KOK, "sinav.log")
GOREV = "ajan_sinav_kos"
# zorluk merdiveni (k: kural uzunlugu, D: dikkat dagitici, N: gunluk uzunlugu); ust uc sinirsiz uzatilabilir
AYARLAR = [(1, 0, 8), (1, 1, 12), (2, 1, 16), (2, 2, 24), (3, 4, 24), (4, 8, 32)]


def log(*a):
    with open(LOG, "a") as f:
        f.write(time.strftime("%m-%d %H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


def yerel_harfler(top, harfler):
    p = {}
    for t in top:
        k = t["token"].strip()
        if k in harfler and k not in p:
            p[k] = math.exp(t["logprob"])
    s = sum(p.values())
    return dict((L, p.get(L, 0.0) / s) for L in harfler) if s > 0 else dict((L, 1.0 / len(harfler)) for L in harfler)


class Chat:
    def __init__(self, port):
        self.port, self.c = port, None

    def sor(self, u):
        g = {"model": "m", "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": 20,
             "chat_template_kwargs": {"enable_thinking": False},
             "messages": [{"role": "system", "content": S.SISTEM}, {"role": "user", "content": u}]}
        for d in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
                self.c.request("POST", "/v1/chat/completions", json.dumps(g), {"Content-Type": "application/json"})
                v = json.loads(self.c.getresponse().read())
                return yerel_harfler(v["choices"][0]["logprobs"]["content"][0]["top_logprobs"], "ABC")
            except Exception:
                self.c = None
                if d == 2:
                    raise


class ChatJson:
    """llama-server: sohbet sablonu uygulanir, cevap '{"answer":"' onekinden sonra okunur (27B/Inkling ile ayni bicim)."""

    def __init__(self, port):
        self.port, self.c, self.ilk = port, None, True

    def _post(self, yol, g):
        if self.c is None:
            self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        self.c.request("POST", yol, json.dumps(g), {"Content-Type": "application/json"})
        return json.loads(self.c.getresponse().read())

    def sor(self, u):
        m = [{"role": "system", "content": S.SISTEM}, {"role": "user", "content": u}]
        for d in range(3):
            try:
                p = self._post("/apply-template", {"messages": m, "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
                p += '{"answer":"'
                v = self._post("/completion", {"prompt": p, "n_predict": 1, "temperature": 0, "n_probs": 20, "cache_prompt": False})
                cp = v["completion_probabilities"][0]
                top = cp.get("top_logprobs")
                if top is None:
                    top = [{"token": t["tok_str"], "logprob": math.log(max(t["prob"], 1e-30))} for t in cp["probs"]]
                if self.ilk:
                    self.ilk = False
                    log("ChatJson ornek: istem sonu", repr(p[-80:]), "ust", [(t["token"], round(math.exp(t["logprob"]), 3)) for t in top[:6]])
                return yerel_harfler(top, "ABC")
            except Exception:
                self.c = None
                if d == 2:
                    raise


class D1:
    def __init__(self, port):
        self.port, self.c = port, None

    def sor(self, u):
        bas, son = u.split("\nCells you can harvest now:\n")
        crit = {}
        for s in son.split("\n"):
            if len(s) > 2 and s[1] == ":":
                crit[s[0]] = s[3:]
        yuk = {"state": S.SISTEM.rsplit("\n\nReply", 1)[0] + "\n\n" + bas,
               "questions": {"cell": {"type": "choice", "instructions": "Which cell gives the most energy now?", "criteria": crit}}}
        for d in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
                self.c.request("POST", "/v1/systemone", json.dumps(yuk), {"Content-Type": "application/json"})
                v = json.loads(self.c.getresponse().read())
                ps = v["answers"]["cell"]["probabilities"]
                return dict((L, float(ps.get(L, 0.0))) for L in "ABC")
            except Exception:
                self.c = None
                if d == 2:
                    raise


class Inkling:
    """Basalt'taki Inkling 2 Mini: dusunme 'none' + JSON semasi (enum A/B/C); cevap tokenindeki olasiliklar okunur."""
    SEMA = {"type": "json_schema", "json_schema": {"name": "cevap", "strict": True, "schema": {
        "type": "object", "properties": {"answer": {"type": "string", "enum": ["A", "B", "C"]}},
        "required": ["answer"], "additionalProperties": False}}}

    def __init__(self, port):
        self.port, self.c = port, None

    def sor(self, u):
        g = {"model": "inkling-2-mini", "max_tokens": 16, "temperature": 0, "logprobs": True, "top_logprobs": 10,
             "reasoning_effort": "none", "response_format": self.SEMA,
             "messages": [{"role": "system", "content": S.SISTEM}, {"role": "user", "content": u}]}
        for d in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
                self.c.request("POST", "/v1/chat/completions", json.dumps(g), {"Content-Type": "application/json"})
                v = json.loads(self.c.getresponse().read())
                ent = [e for e in v["choices"][0]["logprobs"]["content"] if e["token"].strip() in ("A", "B", "C")]
                return yerel_harfler(ent[-1]["top_logprobs"], "ABC")
            except Exception:
                self.c = None
                if d == 2:
                    raise


class InklingDuz:
    """Inkling 2 Mini 'tek harf' okumasi. Sema yoksa model her zaman once dusunur; bu yuzden ayni JSON istegi gonderilir ama
    cevap blogunun ILK tokenindeki (dilbilgisi maskesinden once verilen) olasiliklar okunur: modelin '{' yerine dogrudan
    yazmak istedigi harf. Yani hicbir hazirlik tokeni olmadan verilen cevap."""

    def __init__(self, port):
        self.port, self.c, self.ilk = port, None, True
        self.kutle = []

    def sor(self, u):
        g = {"model": "inkling-2-mini", "max_tokens": 16, "temperature": 0, "logprobs": True, "top_logprobs": 20,
             "reasoning_effort": "none", "response_format": Inkling.SEMA,
             "messages": [{"role": "system", "content": S.SISTEM}, {"role": "user", "content": u}]}
        for d in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
                self.c.request("POST", "/v1/chat/completions", json.dumps(g), {"Content-Type": "application/json"})
                v = json.loads(self.c.getresponse().read())
                ent = [e for e in v["choices"][0]["logprobs"]["content"] if not e["token"].startswith("<|")]
                top = ent[0]["top_logprobs"]
                k = sum(math.exp(t["logprob"]) for t in top if t["token"].strip() in ("A", "B", "C"))
                self.kutle.append(k)
                if self.ilk or len(self.kutle) % 200 == 0:
                    self.ilk = False
                    log("InklingDuz ilk token", ascii([(t["token"], round(math.exp(t["logprob"]), 3)) for t in top[:5]]),
                        "harf payi ort %.3f (%d)" % (sum(self.kutle) / len(self.kutle), len(self.kutle)))
                return yerel_harfler(top, "ABC")
            except Exception:
                self.c = None
                if d == 2:
                    raise


class Yas:
    def __init__(self, yol):
        sys.path.insert(0, os.path.dirname(KOK))
        os.environ["AJAN_27B"] = yol
        import buyuk as BY
        BY.YDIR = yol                       # modul bir kez yuklenir: klasoru her seferinde acikca ver
        BY.SYS = S.SISTEM
        self.b = BY.Buyuk()
        q1, q2 = S.set_uret(1, 2, 8, 2)
        self.b.onek_kur(S.istem(q1, [0, 1, 2]), S.istem(q2, [0, 1, 2]))

    def sor(self, u):
        return self.b.olasilik(u, "ABC")[0]

    def kapat(self):
        self.b.kapat()


def ac(ad):
    if ad == "inkling2-mini-duz":
        return InklingDuz(T.MODELLER["inkling2-mini"][1]), (lambda: None)
    if ad.endswith("-json"):
        s = T.Sunucu(T.MODELLER[ad[:-5]][1], False)
        return ChatJson(T.PORT), s.kapat
    tur, yol = T.MODELLER[ad]
    if tur == "yasakani":
        y = Yas(yol)
        return y, y.kapat
    if tur == "basalt":
        return Inkling(yol), (lambda: None)
    s = T.Sunucu(yol, tur == "d1")
    return (D1(T.PORT) if tur == "d1" else Chat(T.PORT)), s.kapat


def main():
    modeller = sys.argv[1].split(",")
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    if not os.path.isdir(CIKTI):
        os.makedirs(CIKTI)
    for ad in modeller:
        yol = os.path.join(CIKTI, ad + ".json")
        sonuc = json.load(open(yol)) if os.path.exists(yol) else {}
        kalan = [a for a in AYARLAR if "k%d_D%d_N%d" % a not in sonuc]
        if not kalan:
            continue
        while T.MODELLER[ad.replace("-json", "").replace("-duz", "")][0] != "basalt" and T.gpu_bellek()[0] > 1500:
            log("GPU dolu, bekleniyor", T.gpu_bellek())
            time.sleep(30)
        beyin, kapat = ac(ad)
        log("model acildi", ad, T.gpu_bellek())
        try:
            for k, D, N in kalan:
                qs = S.set_uret(k, D, N, n)
                t0 = time.time()
                secim, dogru_kritik, nk = [], 0, 0
                for q in qs:
                    ort = [0.0, 0.0, 0.0]
                    for sira in ([0, 1, 2], [2, 0, 1]):
                        p = beyin.sor(S.istem(q, sira))
                        for harf, i in zip("ABC", sira):
                            ort[i] += p.get(harf, 0.0)
                    s = max(range(3), key=lambda i: ort[i])
                    secim.append(s)
                    if q.kritik:
                        nk += 1
                        dogru_kritik += q.deger[s] == max(q.deger)
                skor, pm, pn = S.puanla(qs, secim)
                dogru = sum(q.deger[s] == max(q.deger) for q, s in zip(qs, secim))
                sonuc["k%d_D%d_N%d" % (k, D, N)] = {"skor": skor, "pisanlik": pm, "naif": pn, "n": len(qs), "dogru": dogru,
                                             "kritik_dogru": dogru_kritik, "kritik": nk, "sure": time.time() - t0}
                json.dump(sonuc, open(yol, "w"), indent=1)
                log(ad, "k=%d D=%d N=%d skor %.3f dogru %d/%d kritik %d/%d %.0f sn" % (k, D, N, skor, dogru, len(qs), dogru_kritik, nk, time.time() - t0))
        finally:
            kapat()
            log("model kapandi", ad, T.gpu_bellek())


if __name__ == "__main__":
    try:
        main()
        log("=== bitti")
    except Exception:
        log("COKTU", traceback.format_exc())
    if len(sys.argv) > 3 and sys.argv[3] == "--gorev":
        import subprocess
        subprocess.run(["schtasks", "/Delete", "/TN", GOREV, "/F"], capture_output=True, creationflags=0x08000000)
