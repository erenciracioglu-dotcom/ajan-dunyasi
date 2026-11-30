# -*- coding: utf-8 -*-
"""Merdiven icin ortak istem ve model adaptorleri. Her beyin: olasilik(sistem, kullanici, harfler) -> {harf: p}.
Karar: modelin en yuksek olasilikli secenegi (sicaklik yok; benchmark kararli olsun). Secenek sirasi tohumla dondurulur."""
import http.client
import json
import math
import os
import sys

TOPRAK = ("red", "blue")
DIRNAME = {"N": "north", "S": "south", "E": "east", "W": "west"}

SISTEM = """You control one agent in a grid world. Each turn you choose exactly ONE action.

Facts:
- Every turn costs 1 energy. If energy reaches 0 the agent dies. Agents with enough energy have offspring.
- Taking the resource of the cell you stand on normally adds that amount to your energy.
- But this world has a hidden rule: under some conditions taking a resource is harmful and costs energy instead.
- Nobody tells you the rule. Your log shows what happened each time you took a resource before
  (the turn, the clock, the amount, the soil, how many other agents stood next to the cell, the amount you took the time before, and the energy change).
  Your log may also contain lessons from your parents. Use it to find the hidden rule.
- The clock counts 0, 1, 2, 3 and then starts again.
- Goal: stay alive and gain as much energy as possible.

Each turn ends with "action:". Reply with the letter of the best action only."""


def olay(ev):
    tur, saat, r, toprak, kal, son, d = ev
    return "- turn %d, clock %d: took %d on %s soil, %d agents next to it, previous take %s -> energy %+d" % (
        tur, saat, r, TOPRAK[toprak], kal, "none" if son is None else str(son), d)


def secenek(L, c):
    if L == "T":
        return "%s: take the resource on your cell (amount %d, %s soil, %d other agents next to it)" % (
            L, c["r"], TOPRAK[c["toprak"]], c["kalabalik"])
    return "%s: move %s to a cell with amount %d (%s soil, %d other agents next to it)" % (
        L, DIRNAME[L], c["r"], TOPRAK[c["toprak"]], c["kalabalik"])


def kullanici(d, aj, sira):
    satir = ["turn: %d, clock: %d" % (d.tur, d.tur % d.a["saat_mod"]), "your energy: %d" % aj["e"],
             "the amount you took last time: %s" % ("none" if aj["son"] is None else aj["son"]),
             "your log (oldest first):"]
    satir += [olay(ev) for ev in aj["gun"]] or ["- (empty)"]
    satir.append("possible actions:")
    satir += [secenek(L, c) for L, c in sira]
    return "\n".join(satir) + "\naction:"


def politika(beyin, d_olcum_anahtar="istek"):
    """Merdiven dunyasi icin politika: secenekleri dondur, modele sor, en olasiyi sec. Ayni istem bir kez sorulur."""
    bellek = {}

    def p(d, aj, sec):
        if len(sec) == 1:
            d.olcum["refleks"] += 1
            return sec[0][0]
        k = d.rng.randrange(len(sec))
        sira = sec[k:] + sec[:k]
        u = kullanici(d, aj, sira)
        harfler = [L for L, _ in sira]
        o = bellek.get(u)
        if o is None:
            o = bellek[u] = beyin.olasilik(SISTEM, u, harfler)
            d.olcum["istek"] += 1
        else:
            d.olcum["onbellek"] += 1
        d.olcum["llm"] += 1
        return max(harfler, key=lambda L: o.get(L, 0.0))
    return p


# ---------------------------------------------------------------- adaptorler
class LlamaChat:
    """llama-server (OpenAI sohbet) ile: tek token, top_logprobs."""

    def __init__(self, port, model="m"):
        self.port, self.model, self.c = port, model, None

    def olasilik(self, sistem, kullanici, harfler):
        govde = {"model": self.model, "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": 20,
                 "chat_template_kwargs": {"enable_thinking": False},
                 "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": kullanici}]}
        for deneme in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
                self.c.request("POST", "/v1/chat/completions", json.dumps(govde), {"Content-Type": "application/json"})
                v = json.loads(self.c.getresponse().read())
                break
            except Exception:
                self.c = None
                if deneme == 2:
                    raise
        top = v["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
        p = {}
        for t in top:
            k = t["token"].strip()
            if k in harfler and k not in p:
                p[k] = math.exp(t["logprob"])
        s = sum(p.values())
        return dict((L, p.get(L, 0.0) / s) for L in harfler) if s > 0 else dict((L, 1.0 / len(harfler)) for L in harfler)


class D1:
    """Liquid d1 karar modeli (llama-server /v1/systemone)."""

    def __init__(self, port):
        self.port, self.c = port, None

    def olasilik(self, sistem, kullanici, harfler):
        satir = kullanici.split("\n")
        i = satir.index("possible actions:")
        crit = {}
        for s in satir[i + 1:]:
            if len(s) > 2 and s[1] == ":":
                crit[s[0]] = s[3:]
        yuk = {"state": sistem.split("\n\nEach turn ends")[0] + "\n\n" + "\n".join(satir[:i]),
               "questions": {"action": {"type": "choice", "instructions": "Which action is best for the agent this turn?",
                                        "criteria": crit}}}
        for deneme in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
                self.c.request("POST", "/v1/systemone", json.dumps(yuk), {"Content-Type": "application/json"})
                v = json.loads(self.c.getresponse().read())
                break
            except Exception:
                self.c = None
                if deneme == 2:
                    raise
        ps = ((v.get("answers") or {}).get("action") or {}).get("probabilities") or {}
        return dict((L, float(ps.get(L, 0.0))) for L in harfler)


class Yasakani:
    """Qwen3.8-27B (YASAKANI, surec icinde). Ortak sistem istemi bir kez okunur, slotta saklanir."""

    def __init__(self, model_dir):
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        os.environ["AJAN_27B"] = model_dir
        import buyuk as BY
        BY.SYS = SISTEM
        self.b = BY.Buyuk()
        self.onek = self.b.onek_kur("turn: 12, clock: 0\nyour energy: 20", "turn: 377, clock: 3\nyour energy: 41")

    def olasilik(self, sistem, kullanici, harfler):
        return self.b.olasilik(kullanici, harfler)[0]

    def kapat(self):
        self.b.kapat()
