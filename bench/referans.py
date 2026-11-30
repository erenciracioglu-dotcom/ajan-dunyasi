# -*- coding: utf-8 -*-
"""Modelsiz kollarin referans skorlari (10 tohum) -> referans.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merdiven as M
out = {}
for b, ad, _ in M.BASAMAK:
    for k in ("R", "G", "TM", "TF", "K"):
        v = [M.kos(b, k, s)["nufus"] for s in range(1, 11)]
        out["%s_%s" % (b, k)] = v
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "referans.json"), "w"))
print("ok")
