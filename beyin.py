# -*- coding: utf-8 -*-
"""Beyin: yerel karar modeli (llama-server, /v1/systemone).
Varsayilan beyin Liquid AI d1-2B (LFM3-VL-2B tabanli karar modeli). Baska bir /v1/systemone modeli icin
AJAN_MODEL, llama-server yolu icin LLAMA_SERVER ortam degiskenini ver.
Brain: local decision model. Default is Liquid AI d1-2B (built on LFM3-VL-2B).
Override with env vars AJAN_MODEL (GGUF path) and LLAMA_SERVER (llama-server executable)."""
import http.client
import json
import os
import socket
import subprocess
import time

KOK = os.path.dirname(os.path.abspath(__file__))
SERVER = os.environ.get("LLAMA_SERVER", "llama-server")
MODEL = os.environ.get("AJAN_MODEL", os.path.join(KOK, "models", "d1-2B-Q8_0.gguf"))
HOST, PORT = "127.0.0.1", int(os.environ.get("AJAN_PORT", "8111"))
BASKA_PORTLAR = tuple(int(p) for p in os.environ.get("AJAN_BUSY_PORTS", "").split(",") if p.strip())
# aciksa baslama (ayni GPU'yu kullanan baska model sunuculari) / don't start if these ports are busy
PIDF = os.path.join(KOK, "kayit", "sunucu.pid")
LOGF = os.path.join(KOK, "kayit", "sunucu.log")

RULES = """You control one agent on a grid. Each turn you choose exactly ONE action.

Facts:
- Every turn costs 1 energy. If energy reaches 0 the agent is removed.
- Taking a cell's resource adds it to your energy. You can only take the cell you stand on.
- You cannot move into a wall or into an occupied cell.
- Goal: stay alive and gain as much energy as possible.
- Notes are results you observed earlier in this world. They are facts about this world, even when they are surprising."""
STATE_B = RULES + "\n\nThis turn:\n"
QUESTION = "Which action is best for the agent this turn?"
DIRNAME = {"N": "north", "S": "south", "E": "east", "W": "west"}
WORD = {"T": "take", "N": "north", "S": "south", "E": "east", "W": "west"}
LETTER = dict((v, k) for k, v in WORD.items())


def port_acik(port):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex((HOST, port)) == 0
    finally:
        s.close()


def gpu():
    """(bellek MiB, sicaklik C, kullanim %) ya da None"""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,temperature.gpu,utilization.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True,
                             timeout=20, creationflags=0x08000000).stdout
        return tuple(int(x) for x in out.strip().split(","))
    except Exception:
        return None


class Sunucu:
    def __init__(self):
        self.p = None
        self.c = None

    def baslat(self, gizli=True):
        if os.path.exists(PIDF):                      # onceki kosudan kalan kendi sunucumuz
            with open(PIDF) as f:
                pid = f.read().strip()
            out = subprocess.run(["tasklist", "/FI", "PID eq " + pid, "/FO", "CSV", "/NH"],
                                 capture_output=True, text=True, creationflags=0x08000000).stdout
            if "llama-server" in out:
                subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, creationflags=0x08000000)
                time.sleep(3)
            os.remove(PIDF)
        acik = [p for p in BASKA_PORTLAR + (PORT,) if port_acik(p)]
        if acik:
            raise RuntimeError("baska model sunucusu acik (port %s); baslatilmadi" % acik)
        args = [SERVER, "-m", MODEL, "-ngl", "99", "-np", "1", "-c", "4096", "-b", "4096", "-ub", "4096",
                "-no-kvu", "--host", HOST, "--port", str(PORT), "--no-webui", "--cache-ram", "0", "-lv", "2"]
        self.log = open(LOGF, "ab")
        self.p = subprocess.Popen(args, stdout=self.log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                  creationflags=0x08000000 if gizli else 0)
        with open(PIDF, "w") as f:
            f.write(str(self.p.pid))
        t0 = time.time()
        while time.time() - t0 < 240:
            if self.p.poll() is not None:
                raise RuntimeError("sunucu acilmadi (cikis kodu %s), bkz. sunucu.log" % self.p.returncode)
            try:
                c = http.client.HTTPConnection(HOST, PORT, timeout=5)
                c.request("GET", "/health")
                r = c.getresponse()
                r.read()
                c.close()
                if r.status == 200:
                    return time.time() - t0
            except Exception:
                pass
            time.sleep(1)
        self.kapat()
        raise RuntimeError("sunucu 240 sn icinde hazir olmadi")

    def kapat(self):
        if self.c is not None:
            try:
                self.c.close()
            except Exception:
                pass
            self.c = None
        if self.p is not None:
            if self.p.poll() is None:
                self.p.terminate()
                try:
                    self.p.wait(20)
                except Exception:
                    self.p.kill()
            self.p = None
            try:
                self.log.close()
            except Exception:
                pass
        if os.path.exists(PIDF):
            os.remove(PIDF)

    def sor(self, yuk):
        govde = json.dumps(yuk)
        for deneme in range(4):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection(HOST, PORT, timeout=120)
                self.c.request("POST", "/v1/systemone", govde, {"Content-Type": "application/json"})
                r = self.c.getresponse()
                veri = r.read()
                if r.status != 200:
                    raise RuntimeError("HTTP %d: %s" % (r.status, veri[:300]))
                return json.loads(veri)
            except Exception:
                try:
                    self.c.close()
                except Exception:
                    pass
                self.c = None
                if deneme == 3:
                    raise
                time.sleep(1 + 2 * deneme)
                if self.p is not None and self.p.poll() is not None:
                    self.p = None
                    self.baslat()


def aciklama(L, r, tablo, notlu):
    if L == "T":
        s = "take the resource on your cell (%d)" % r
    else:
        s = "move %s, to a cell with resource %d" % (DIRNAME[L], r)
    t = tablo.get(r) if (notlu and r > 0) else None
    if t:
        s += " [note: taking a cell with resource %d gave energy %+.1f on average, seen %d times]" % (
            r, t[0] / float(t[1]), min(t[1], 9))
    return s


def enerji_basamak(e):
    return max(5, min(40, 5 * int(round(e / 5.0))))


def coz(cevap, qid):
    ps = ((cevap.get("answers") or {}).get(qid) or {}).get("probabilities") or {}
    return dict((LETTER[k], float(v)) for k, v in ps.items() if k in LETTER)


class Beyin:
    """Her karar ayri bir istek (sinavda dogrulanan bicim). Ayni soru bir kez sorulur (onbellek)."""

    def __init__(self, sunucu):
        self.s = sunucu
        self.bellek = {}

    def karar(self, d, liste, notlu):
        out = []
        for aj, sira in liste:
            tablo = aj["tablo"] if notlu else {}
            kisa = [enerji_basamak(aj["e"])]
            for L, r in sira:
                t = tablo.get(r) if r > 0 else None
                kisa.append((L, r, round(t[0] / float(t[1]), 1), min(t[1], 9)) if t else (L, r))
            kisa = tuple(kisa)
            o = self.bellek.get(kisa)
            if o is None:
                crit = {}
                for L, r in sira:
                    crit[WORD[L]] = aciklama(L, r, tablo, notlu)
                yuk = {"state": STATE_B + "energy: %d" % kisa[0],
                       "questions": {"action": {"type": "choice", "instructions": QUESTION, "criteria": crit}}}
                o = self.bellek[kisa] = coz(self.s.sor(yuk), "action")
                d.olcum["istek"] += 1
                if not o:
                    d.olcum["bos"] = d.olcum.get("bos", 0) + 1
            else:
                d.olcum["onbellek"] += 1
            out.append(o)
        return out
