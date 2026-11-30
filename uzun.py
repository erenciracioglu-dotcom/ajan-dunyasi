# -*- coding: utf-8 -*-
"""Uzun kosu: gece plani bitince tek bir LLM dunyasini cok daha uzun calistirir (evrimin uzun vadesi).
Kullanim: pythonw uzun.py [bitis SS:DD]"""
import ctypes
import datetime
import os
import subprocess
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gece as G
import beyin as B
import dunya as D
import kos as K

KOL, TOHUM, HEDEF = "L2U", 7, 20000
D.MIRAS[KOL] = True
GOREV = "ajan_dunyasi_uzun"


def gorev_var(ad):
    return subprocess.run(["schtasks", "/Query", "/TN", ad], capture_output=True,
                          creationflags=0x08000000).returncode == 0


def main():
    saat = sys.argv[1] if len(sys.argv) > 1 else "06:10"
    simdi = datetime.datetime.now()
    bitis = simdi.replace(hour=int(saat[:2]), minute=int(saat[3:5]), second=0, microsecond=0)
    if bitis <= simdi:
        bitis += datetime.timedelta(days=1)
    G.log("uzun kosu: gece planinin bitmesi bekleniyor")
    while gorev_var(G.GOREV) or B.port_acik(B.PORT):
        if os.path.exists(G.DUR) or datetime.datetime.now() >= bitis - datetime.timedelta(minutes=25):
            G.log("uzun kosu: vazgecildi (DUR ya da kalan sure yetersiz)")
            return
        time.sleep(20)
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception:
        pass
    s = B.Sunucu()
    try:
        G.log("uzun kosu: sunucu acildi (%.0f sn)" % s.baslat())
        beyin = B.Beyin(s)
        G.son["t"] = 0.0
        r = K.kos(KOL, TOHUM, HEDEF, ayar=G.AYAR, politika=D.llm_politika(beyin.karar, True),
                  kare_her=4, kontrol=G.denetci(bitis))
        if r is not None:
            G.log("uzun kosu bitti: tur", r["tur"], "ozet", r["ozet"], "olcum", r["olcum"])
    finally:
        s.kapat()
        G.log("uzun kosu: sunucu kapandi; gpu", B.gpu())
    G.ozet_yaz("durduruldu" if os.path.exists(G.DUR) else "tamamlandi")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        G.log("UZUN COKTU", traceback.format_exc())
    subprocess.run(["schtasks", "/Delete", "/TN", GOREV, "/F"], capture_output=True, creationflags=0x08000000)
