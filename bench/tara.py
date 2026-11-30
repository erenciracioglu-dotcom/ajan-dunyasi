# -*- coding: utf-8 -*-
"""Merdiven taramasi: modeller x basamaklar x tohumlar. Kaldigi yerden surer (her sonuc ayri dosya).
Kullanim (Yasakani venv python'u ile; diger modeller icin de calisir): python tara.py [plan.json] [bitis SS:DD]
Bagimsiz gorev olarak calistirilir; DUR dosyasi gorulunce kaydedip durur; model sunucularini kendisi acar/kapatir."""
import datetime
import json
import os
import socket
import subprocess
import sys
import time
import traceback

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import merdiven as M
import beyinler as BB

SONUC = os.path.join(KOK, "sonuc")
LOG = os.path.join(KOK, "tara.log")
DUR = os.path.join(os.path.dirname(KOK), "DUR")
SERVER = os.environ.get("LLAMA_SERVER", "llama-server")
PORT = 8114
GOREV = "ajan_merdiven_tara"
MDIR = os.environ.get("AJAN_MODELS", os.path.join(os.path.dirname(KOK), "models"))
# Model yollari AJAN_MODELS klasorune gore; kendi dosya adlarina gore duzenle.
# Model paths are relative to AJAN_MODELS; edit to match your files.
MODELLER = {
    "qwen35-0.8b": ("llama", os.path.join(MDIR, "Qwen3.5-0.8B-Q8_0.gguf")),
    "qwen35-2b": ("llama", os.path.join(MDIR, "Qwen3.5-2B-Q8_0.gguf")),
    "qwen35-4b": ("llama", os.path.join(MDIR, "Qwen3.5-4B-Q8_0.gguf")),
    "d1-2b": ("d1", os.path.join(MDIR, "d1-2B-Q8_0.gguf")),
    "qwen38-27b-pi": ("yasakani", os.path.join(MDIR, "qwen38-pi-speed")),   # Yasakani engine (optional)
    "qwen38-27b": ("yasakani", os.path.join(MDIR, "qwen38-speed")),         # Yasakani engine (optional)
    "inkling2-mini": ("basalt", 8115),      # Basalt server started separately (optional)
}


def log(*a):
    with open(LOG, "a") as f:
        f.write(time.strftime("%m-%d %H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


def port_acik(p):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", p)) == 0
    finally:
        s.close()


def gpu_bellek():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,temperature.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=20, creationflags=0x08000000).stdout
        return tuple(int(x) for x in out.strip().split(","))
    except Exception:
        return (-1, -1)


class Sunucu:
    def __init__(self, yol, d1):
        args = [SERVER, "-m", yol, "-ngl", "99", "-np", "1", "-c", "8192", "-b", "4096", "-ub", "4096", "-no-kvu",
                "--host", "127.0.0.1", "--port", str(PORT), "--no-webui", "--cache-ram", "0", "-lv", "2"]
        if not d1:
            args += ["--jinja"]
        self.lf = open(os.path.join(KOK, "sunucu.log"), "ab")
        self.p = subprocess.Popen(args, stdout=self.lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                  creationflags=0x08000000)
        t0 = time.time()
        import http.client
        while time.time() - t0 < 240:
            if self.p.poll() is not None:
                raise RuntimeError("llama-server acilmadi")
            try:
                c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
                c.request("GET", "/health")
                r = c.getresponse()
                r.read()
                if r.status == 200:
                    return
            except Exception:
                pass
            time.sleep(1)
        self.kapat()
        raise RuntimeError("llama-server hazir olmadi")

    def kapat(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(20)
            except Exception:
                self.p.kill()
        self.p = None
        try:
            self.lf.close()
        except Exception:
            pass


def beyin_ac(ad):
    tur, yol = MODELLER[ad]
    if tur == "yasakani":
        b = BB.Yasakani(yol)
        return b, b.kapat
    s = Sunucu(yol, tur == "d1")
    return (BB.D1(PORT) if tur == "d1" else BB.LlamaChat(PORT)), s.kapat


def main():
    plan = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(KOK, "plan.json")))
    saat = sys.argv[2] if len(sys.argv) > 2 else None
    bitis = None
    if saat:
        n = datetime.datetime.now()
        bitis = n.replace(hour=int(saat[:2]), minute=int(saat[3:5]), second=0, microsecond=0)
        if bitis <= n:
            bitis += datetime.timedelta(days=1)
    if not os.path.isdir(SONUC):
        os.makedirs(SONUC)
    log("=== tarama basladi", plan)
    for ad, basamaklar, tohumlar in plan:
        isler = [(b, t) for t in tohumlar for b in basamaklar
                 if not os.path.exists(os.path.join(SONUC, "%s_%s_s%d.json" % (ad, b, t)))]
        if not isler:
            continue
        if os.path.exists(DUR) or (bitis and datetime.datetime.now() >= bitis):
            break
        g = gpu_bellek()
        if g[0] > 1500 or port_acik(PORT):
            log("GPU ya da port dolu %s; bekleniyor" % (g,))
            while gpu_bellek()[0] > 1500:
                if os.path.exists(DUR):
                    return
                time.sleep(30)
        t0 = time.time()
        beyin, kapat = beyin_ac(ad)
        log("model acildi", ad, "%.0f sn" % (time.time() - t0), "gpu", gpu_bellek())
        try:
            pol = BB.politika(beyin)
            for b, t in isler:
                if os.path.exists(DUR) or (bitis and datetime.datetime.now() >= bitis):
                    log("durduruldu")
                    return
                t1 = time.time()

                def kontrol(d):
                    if d.tur % 50 == 0:
                        g = gpu_bellek()
                        while g[1] >= 87:
                            log("GPU sicak", g)
                            time.sleep(30)
                            g = gpu_bellek()
                    return os.path.exists(DUR)
                r = M.kos(b, ad, t, politika=pol, kontrol=kontrol)
                if r is None:
                    log("durduruldu (kosu yarim)", ad, b, t)
                    return
                r["sure"] = round(time.time() - t1, 1)
                with open(os.path.join(SONUC, "%s_%s_s%d.json" % (ad, b, t)), "w") as f:
                    json.dump(r, f)
                log("bitti", ad, b, "s%d" % t, "nufus %.1f zehir %.1f%%" % (r["nufus"], r["zehir"]),
                    "sure %.0f sn" % r["sure"], r["olcum"])
        finally:
            kapat()
            log("model kapandi", ad, "gpu", gpu_bellek())


if __name__ == "__main__":
    try:
        main()
        log("=== tarama bitti")
    except Exception:
        log("COKTU", traceback.format_exc())
    subprocess.run(["schtasks", "/Delete", "/TN", GOREV, "/F"], capture_output=True, creationflags=0x08000000)
