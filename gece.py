# -*- coding: utf-8 -*-
"""Gece deneyi: plan.json icindeki kosulari sirayla calistirir, kaldigi yerden surer, guvenlik denetimleri yapar.
Kullanim: pythonw gece.py [bitis SS:DD]. plan.json calisirken degistirilebilir (her kosudan once yeniden okunur)."""
import ctypes
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beyin as B
import dunya as D
import kos as K

AYAR = {"sonuc": {"3": -10}, "temp0": [0.1, 1.0]}
TUR = 1500
H_KOLLAR, H_TOHUM = ("R", "G", "K", "T", "TM"), 10
# LLM kollari: (tecrube notlari gosterilsin mi, ek dunya ayari)
L_KOLLAR = {"L2": (True, {}), "L1": (True, {}), "L0": (False, {}),
            "L2K": (True, {"temp0": [0.05, 0.05], "temp_mut": 0.0})}
D.MIRAS["L2K"] = True
PLAN = os.path.join(K.KOK, "plan.json")
LOG = os.path.join(K.KAYIT, "gece.log")
DUR = os.path.join(K.KOK, "DUR")
GOREV = "ajan_dunyasi_gece"
son = {"gpu": 0.0, "log": 0.0, "t": 0.0, "tur": 0}


def log(*a):
    with open(LOG, "a") as f:
        f.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


def ozet_yaz(durum):
    kosular = []
    for ad in sorted(os.listdir(K.KAYIT)):
        yol = os.path.join(K.KAYIT, ad, "sonuc.json")
        if os.path.exists(yol):
            with open(yol) as f:
                s = json.load(f)
            s.pop("ayar", None)
            kosular.append(s)
    ayar = dict(D.VARSAYILAN)
    ayar.update(AYAR)
    veri = {"zaman": time.strftime("%d.%m.%Y %H:%M"), "durum": durum, "ayar": ayar, "tur": TUR,
            "model": os.path.basename(B.MODEL), "kosular": kosular}
    K.atomik(os.path.join(K.KAYIT, "ozet.js"), "OZET(%s);" % json.dumps(veri, separators=(",", ":")))


def siradaki():
    with open(PLAN) as f:
        plan = json.load(f)
    for kol, tohum in plan:
        if kol in L_KOLLAR and not os.path.exists(os.path.join(K.KAYIT, "%s_s%d" % (kol, tohum), "sonuc.json")):
            return kol, tohum
    return None


def denetci(bitis):
    def kontrol(d, ad):
        simdi = time.time()
        if os.path.exists(DUR):
            log("DUR dosyasi goruldu; duruluyor")
            return "dur"
        if datetime.datetime.now() >= bitis:
            log("sure doldu;", ad, "tur", d.tur, "yarim birakildi")
            return "sure"
        if simdi - son["gpu"] > 60:
            son["gpu"] = simdi
            if shutil.disk_usage(K.KOK).free < 5 * 2 ** 30:
                log("disk dolmak uzere; duruluyor")
                return "dur"
            g = B.gpu()
            bekle = 0
            while g and g[1] >= 87 and bekle < 20:
                log("GPU sicak (%d C); 30 sn bekleniyor" % g[1])
                time.sleep(30)
                bekle += 1
                g = B.gpu()
            if simdi - son["log"] > 300:
                hiz = (d.tur - son["tur"]) / max(simdi - son["t"], 1e-9) if son["t"] else 0
                log(ad, "tur %d/%d nufus %d | %.2f tur/sn | gpu %s | %s" % (d.tur, TUR, len(d.ajanlar), hiz, g, d.olcum))
                son["log"], son["t"], son["tur"] = simdi, simdi, d.tur
                ozet_yaz("%s: tur %d/%d" % (ad, d.tur, TUR))
        return None
    return kontrol


def main():
    saat = sys.argv[1] if len(sys.argv) > 1 else "06:10"
    simdi = datetime.datetime.now()
    bitis = simdi.replace(hour=int(saat[:2]), minute=int(saat[3:5]), second=0, microsecond=0)
    if bitis <= simdi:
        bitis += datetime.timedelta(days=1)
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)   # is surerken uyuma
    except Exception:
        pass
    log("=== basladi; bitis", bitis.strftime("%d.%m %H:%M"), "ayar", AYAR)
    kontrol = denetci(bitis)
    for kol in H_KOLLAR:
        for tohum in range(1, H_TOHUM + 1):
            if K.kos(kol, tohum, TUR, ayar=AYAR, kare_her=2 if tohum == 1 else 0, kontrol=kontrol) is None:
                return
    ozet_yaz("model kollari suruyor")
    s = B.Sunucu()
    try:
        log("sunucu acildi (%.0f sn); gpu %s" % (s.baslat(), B.gpu()))
        beyin = B.Beyin(s)
        hata = 0
        while datetime.datetime.now() < bitis and hata < 3:
            sira = siradaki()
            if sira is None:
                log("plan bitti")
                return
            kol, tohum = sira
            ad = "%s_s%d" % (kol, tohum)
            ayar = dict(AYAR)
            ayar.update(L_KOLLAR[kol][1])
            t0 = time.time()
            son["t"] = 0.0
            log("basliyor", ad)
            try:
                r = K.kos(kol, tohum, TUR, ayar=ayar, politika=D.llm_politika(beyin.karar, L_KOLLAR[kol][0]),
                          kare_her=2, kontrol=kontrol)
            except Exception:
                hata += 1
                log("HATA", ad, traceback.format_exc())
                continue
            if r is None:
                return
            log("bitti", ad, "tur", r["tur"], "sure %.0f sn" % (time.time() - t0), "ozet", r["ozet"], "olcum", r["olcum"],
                "onbellek boyu", len(beyin.bellek))
            ozet_yaz("%s bitti; siradaki kosu suruyor" % ad)
    finally:
        s.kapat()
        log("sunucu kapandi; gpu", B.gpu())


if __name__ == "__main__":
    try:
        main()
        ozet_yaz("durduruldu" if os.path.exists(DUR) else "tamamlandi")
        log("=== bitti")
        subprocess.run(["schtasks", "/Delete", "/TN", GOREV, "/F"], capture_output=True, creationflags=0x08000000)
    except Exception:
        log("COKTU", traceback.format_exc())
        raise
