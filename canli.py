# -*- coding: utf-8 -*-
"""Canli dunya: karar modelini acar, yeni bir dunyayi surekli calistirir ve tarayicida canli gosterir.
Kullanim: python canli.py [kol=L2] [tohum]. Pencere kapatilinca model sunucusu da kapanir."""
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beyin as B
import dunya as D
import kos as K

AYAR = {"sonuc": {"3": -10}, "temp0": [0.1, 1.0]}


def main():
    kol = sys.argv[1] if len(sys.argv) > 1 else "L2"
    tohum = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(1000, 9999)
    klasor = os.path.join(K.KAYIT, "canli")
    if not os.path.isdir(klasor):
        os.makedirs(klasor)
    print("Ajan Dunyasi - canli dunya (kol %s, tohum %d)" % (kol, tohum))
    s = None
    if kol.startswith("L"):
        s = B.Sunucu()
        print("Karar modeli yukleniyor...")
        try:
            s.baslat(gizli=False)
        except RuntimeError as e:
            print("Baslatilamadi:", e)
            print("Baska bir model sunucusu calisiyor olabilir (ornegin gece deneyi). Once onu kapatin.")
            return
        pol = D.llm_politika(B.Beyin(s).karar, kol != "L0")
    else:
        pol = D.POLITIKA[kol]
    try:
        d = D.Dunya(AYAR, tohum, D.MIRAS[kol])
        kareler = [K.kare(d)]
        if os.environ.get("AJAN_TARAYICI") != "0":
            os.startfile(os.path.join(K.KOK, "canli.html"))
        print("Tarayici aciliyor. Durdurmak icin bu pencereyi kapatin.")
        t0 = time.time()
        sinir = int(os.environ.get("AJAN_TUR_SINIRI", "0"))      # yalnizca deneme icin
        while d.ajanlar and not (sinir and d.tur >= sinir):
            sayac = d.adim(pol)
            kareler.append(K.kare(d))
            del kareler[:-600]
            veri = {"ad": "canli", "canli": True, "kol": kol, "tohum": tohum, "W": d.W, "H": d.H, "kare": kareler}
            try:
                K.atomik(os.path.join(klasor, "kare.js"), "KARE(%s);" % json.dumps(veri, separators=(",", ":")))
            except OSError:
                pass
            if s is None:
                time.sleep(0.25)
            if d.tur % 10 == 0:
                print("tur %5d | nufus %3d | dogum %d olum %d | %.1f tur/sn" % (
                    d.tur, len(d.ajanlar), sayac["dogum"], sayac["ac"] + sayac["yasli"], d.tur / (time.time() - t0)))
        if not d.ajanlar:
            print("Nufus tukendi; dunya bitti.")
    finally:
        if s is not None:
            s.kapat()


if __name__ == "__main__":
    main()
