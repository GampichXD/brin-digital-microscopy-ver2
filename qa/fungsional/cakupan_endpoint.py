#!/usr/bin/env python3
"""Cakupan per endpoint: gabungkan Newman dan uji fungsional, petakan ke pola route.

    python3 qa/fungsional/cakupan_endpoint.py qa/hasil_2026-11-26

Daftar endpoint diambil dari qa/postman/daftar_endpoint.tsv (58 REST + 2 WebSocket). Setiap
request dipetakan ke satu pola route, lalu dikelompokkan:
  fungsional = pernah dijalankan sampai berhasil (2xx/206) dan hasilnya diperiksa
  penolakan  = hanya diuji jalur penolakannya (401/403, validasi 400/422, atau 404)
Keluaran: <dir>/cakupan_endpoint.json
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "hasil")


def load_routes():
    rows = list(csv.DictReader(open(os.path.join(HERE, "..", "postman", "daftar_endpoint.tsv")), delimiter="\t"))
    routes = []
    for r in rows:
        path = r["URL Endpoint"].split("?")[0].strip()
        rx = "^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(path)) + "$"
        routes.append({"no": r["No"], "metode": r["Metode"].strip(), "path": path, "rx": re.compile(rx),
                       "fungsi": r["Deskripsi Fungsi"], "akses": r["Akses"],
                       "newman_ok": 0, "newman_tolak": 0, "fungsional": 0, "fungsional_lulus": 0, "sumber": set()})
    return routes


def match(routes, method, path):
    path = path.split("?")[0].rstrip("/") or "/"
    hits = [r for r in routes if r["metode"].upper() == method.upper() and r["rx"].match(path)]
    # pola paling spesifik (paling sedikit parameter) menang, mis. /config/ai vs /config/{section}/default
    hits.sort(key=lambda r: r["path"].count("{"))
    return hits[0] if hits else None


def main():
    routes = load_routes()
    unmatched = []
    nm = json.load(open(os.path.join(DIR, "newman.json")))
    for ex in nm["run"]["executions"]:
        req = ex["request"]
        path = "/" + "/".join(req["url"]["path"])
        r = match(routes, req["method"], path)
        if r is None:
            unmatched.append(("newman", req["method"], path))
            continue
        code = ex.get("response", {}).get("code", 0)
        failed = any(a.get("error") for a in ex.get("assertions", []))
        if 200 <= code < 300 and not failed:
            r["newman_ok"] += 1
        else:
            r["newman_tolak"] += 1
        r["sumber"].add("Newman")

    for name in ("fungsional_live.json", "fungsional_lokal.json"):
        p = os.path.join(DIR, name)
        if not os.path.exists(p):
            continue
        for row in json.load(open(p))["hasil"]:
            if row["lulus"] is None or row["metode"] == "WS":
                continue
            path = row["endpoint"].replace("{id}", "x").replace("{file}", "f").replace("<tile>", "t")
            if path.startswith("/static/"):
                continue
            r = match(routes, row["metode"], path)
            if r is None:
                unmatched.append((name, row["metode"], row["endpoint"]))
                continue
            r["fungsional"] += 1
            r["fungsional_lulus"] += 1 if row["lulus"] else 0
            r["sumber"].add("Fungsional " + ("lokal" if "lokal" in name else "live"))

    out = []
    for r in routes:
        if r["metode"] == "WS":
            kat = "WebSocket (ws_qos, t03, t04, t07, uji fungsional)"
        elif r["fungsional"] or r["newman_ok"]:
            kat = "fungsional"
        elif r["newman_tolak"]:
            kat = "penolakan saja"
        else:
            kat = "belum"
        out.append({k: (sorted(v) if isinstance(v, set) else v) for k, v in r.items() if k != "rx"} | {"kategori": kat})
    json.dump({"endpoint": out, "tidak_terpetakan": unmatched}, open(os.path.join(DIR, "cakupan_endpoint.json"), "w"),
              indent=1, ensure_ascii=False)
    rest = [o for o in out if o["metode"] != "WS"]
    from collections import Counter
    print(len(rest), "REST;", dict(Counter(o["kategori"] for o in rest)))
    for o in rest:
        if o["kategori"] != "fungsional":
            print("  ", o["kategori"], o["metode"], o["path"])
    if unmatched:
        print("tidak terpetakan:", unmatched[:10])


if __name__ == "__main__":
    main()
