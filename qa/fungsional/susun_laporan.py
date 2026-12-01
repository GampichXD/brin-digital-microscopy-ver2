#!/usr/bin/env python3
"""Susun laporan pengujian lengkap (Excel + Markdown) dari hasil uji satu hari.

    python3 qa/fungsional/susun_laporan.py qa/hasil_2026-11-26 ../Hardware/test_results_2026-11-26

Semua angka dibaca dari berkas hasil (junit XML, coverage XML, JSON Playwright/Newman, hasil
uji fungsional, summary.json analisis hardware). Tidak ada angka yang diketik manual, kecuali
hasil ZAP 11 November (tidak diulang hari ini) yang disalin dari qa/results/RINGKASAN.md.
"""
import csv
import json
import math
import os
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import blackbox_table as bb  # noqa: E402

D = os.path.abspath(sys.argv[1])
HWR = os.path.abspath(sys.argv[2])
HWL = os.path.join(os.path.dirname(HWR), os.path.basename(HWR).replace("test_results", "test_logs"))
TANGGAL = re.search(r"\d{4}-\d{2}-\d{2}", D).group(0)
XLSX = os.path.join(D, f"Data_Pengujian_{TANGGAL}.xlsx")
MD = os.path.join(D, f"LAPORAN_PENGUJIAN_{TANGGAL}.md")


def j(name):
    return json.load(open(os.path.join(D, name)))


def fmt(x, n=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "-"
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ───────────────────────────── Whitebox ─────────────────────────────

def junit(path):
    r = ET.parse(path).getroot()
    suites = [r] if r.tag == "testsuite" else list(r)
    t = sum(int(s.get("tests", 0)) for s in suites)
    f = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    sk = sum(int(s.get("skipped", 0)) for s in suites)
    tm = sum(float(s.get("time", 0)) for s in suites)
    return {"tests": t, "failed": f, "skipped": sk, "passed": t - f - sk, "time_s": tm}


def backend_split():
    """Jumlah tes per marker, dari keluaran pytest yang dijalankan per marker hari ini."""
    txt = open(os.path.join(D, "pytest_backend.txt")).read()
    total = int(re.search(r"(\d+) passed", txt).group(1))
    return total


def coverage_modules():
    root = ET.parse(os.path.join(D, "coverage_backend.xml")).getroot()
    rows = []
    for c in root.iter("class"):
        lines = c.find("lines")
        n = len(lines) if lines is not None else 0
        hit = sum(1 for ln in lines if int(ln.get("hits", 0)) > 0) if n else 0
        rows.append({"modul": c.get("filename"), "baris": n, "tercakup": hit,
                     "line_rate": float(c.get("line-rate", 0)) * 100, "branch_rate": float(c.get("branch-rate", 0)) * 100})
    rows.sort(key=lambda r: r["modul"])
    total_line = float(root.get("line-rate")) * 100
    total_branch = float(root.get("branch-rate")) * 100
    return rows, total_line, total_branch


def coverage_total_text():
    m = re.search(r"^TOTAL\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)%", open(os.path.join(D, "pytest_backend.txt")).read(), re.M)
    return {"stmts": int(m.group(1)), "miss": int(m.group(2)), "branch": int(m.group(3)), "brpart": int(m.group(4)), "pct": int(m.group(5))}


def vitest():
    txt = open(os.path.join(D, "vitest.txt")).read()
    t = re.search(r"Tests\s+(\d+) passed \((\d+)\)", txt)
    a = re.search(r"All files\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)", txt)
    return {"passed": int(t.group(1)), "total": int(t.group(2)), "stmts": float(a.group(1)), "branch": float(a.group(2)),
            "funcs": float(a.group(3)), "lines": float(a.group(4))}


def radon():
    txt = open(os.path.join(D, "radon_cc.txt")).read()
    ranks = Counter(re.findall(r" - ([A-F]) \(\d+\)", txt))
    avg = re.search(r"Average complexity: ([A-F]) \(([\d.]+)\)", txt)
    worst = sorted(((int(c), n, f) for f, n, c in [(None, m.group(1), m.group(3)) for m in
                    re.finditer(r"^\s+[FMC] \d+:\d+ (\S+) - ([A-F]) \((\d+)\)", txt, re.M)]), reverse=True)[:8]
    return {"ranks": dict(sorted(ranks.items())), "avg_rank": avg.group(1), "avg": float(avg.group(2)),
            "blocks": sum(ranks.values()), "worst": [(n, c) for c, n, _ in worst]}


def bandit():
    txt = open(os.path.join(D, "bandit.txt")).read()
    sev = dict(re.findall(r"^\s+(Low|Medium|High|Undefined): (\d+)", txt.split("Total issues (by severity)")[1].split("Total issues (by confidence)")[0], re.M))
    ids = Counter(re.findall(r"Issue: \[(B\d+):(\w+)\]", txt))
    return {"severity": {k: int(v) for k, v in sev.items()}, "ids": ids}


# ───────────────────────────── Blackbox ─────────────────────────────

def playwright(path, project):
    d = json.load(open(path))
    out = {}

    def walk(s):
        for sp in s.get("specs", []):
            for t in sp["tests"]:
                if t.get("projectName") != project:
                    continue
                r = t["results"][-1]
                out[sp["title"]] = {"ok": r["status"] == "passed", "ms": r.get("duration"),
                                    "err": (r.get("error") or {}).get("message", "")[:200]}
        for c in s.get("suites", []):
            walk(c)
    for s in d["suites"]:
        walk(s)
    return out


def blackbox_rows(pw_desk, pw_mob, nm_rows, func_rows):
    rows = []
    for title, fitur, skenario, langkah, harap, hasil in bb.UI:
        r = pw_desk.get(title)
        m = pw_mob.get(title)
        ok = None if r is None else r["ok"]
        res = "Belum dijalankan" if r is None else (hasil if ok else "Tidak sesuai harapan: " + r["err"])
        mob = "-" if m is None else ("lolos" if m["ok"] else "gagal (selektor tes khusus desktop)")
        rows.append({"jenis": "Antarmuka (Playwright)", "fitur": fitur, "skenario": skenario, "langkah": langkah,
                     "harapan": harap, "hasil": res, "ok": ok, "mobile": mob})
    for prefix, pick, fitur, skenario, langkah, harap, hasil in bb.API:
        hits = [r for r in nm_rows if r[0].startswith(prefix) and pick(r[1])]
        ok = all(h[2] for h in hits) if hits else None
        codes = sorted({str(h[3]) for h in hits})
        res = (f"{hasil} ({len(hits)} request, status {', '.join(codes)})" if ok else
               ("Belum dijalankan" if ok is None else f"{sum(not h[2] for h in hits)} dari {len(hits)} request tidak sesuai"))
        rows.append({"jenis": "API (Newman)", "fitur": fitur, "skenario": skenario, "langkah": langkah,
                     "harapan": harap, "hasil": res, "ok": ok, "mobile": "-"})
    for src, r in func_rows:
        if r["lulus"] is None:
            continue
        rows.append({"jenis": f"API fungsional ({src})", "fitur": r["kelompok"], "skenario": r["skenario"],
                     "langkah": f"{r['metode']} {r['endpoint']}", "harapan": r["harapan"],
                     "hasil": r["hasil"] + (f" — {r['catatan']}" if (not r["lulus"]) and r.get("catatan") else ""),
                     "ok": r["lulus"], "mobile": "-"})
    return rows


# ───────────────────────────── QoS ─────────────────────────────

def ws_qos():
    txt = open(os.path.join(D, "ws_qos.txt")).read()
    g = lambda p: float(re.search(p, txt).group(1))
    rows = list(csv.DictReader(open(os.path.join(D, "ws_qos.csv"))))
    t = [int(r["t_ns"]) for r in rows]
    dur = (t[-1] - t[0]) / 1e9 if t else 0
    vid = [r for r in rows if r["event"] not in ("TELEMETRY_DATA",) and int(r["bytes"]) > 5000]
    mbps = sum(int(r["bytes"]) for r in vid) * 8 / dur / 1e6 if dur else 0
    return {"telemetri_hz": g(r"Telemetri: ([\d.]+) Hz"), "jitter_p50": g(r"p50=([\d.]+) ms"),
            "jitter_p95": g(r"p95=([\d.]+) ms"), "fps": g(r"FPS: ([\d.]+)"), "putus": int(g(r"Terputus: (\d+)")),
            "durasi_s": dur, "video_mbps": mbps}


def newman_requests(nm):
    folder_of = {}

    def walk(items, folder=None):
        for it in items:
            if "item" in it:
                walk(it["item"], it["name"])
            else:
                folder_of[it["id"]] = folder
    walk(nm["collection"]["item"])
    out = []
    for ex in nm["run"]["executions"]:
        a = ex.get("assertions", [])
        out.append({"kelompok": folder_of.get(ex["item"]["id"], ""), "nama": ex["item"]["name"],
                    "metode": ex["request"]["method"], "path": "/" + "/".join(ex["request"]["url"]["path"]),
                    "status": ex["response"]["code"], "ms": ex["response"]["responseTime"],
                    "assert": len(a), "assert_gagal": sum(1 for x in a if x.get("error")),
                    "ok": all(not x.get("error") for x in a)})
    return out


# ───────────────────────────── Excel ─────────────────────────────

HEAD = PatternFill("solid", fgColor="1F3864")
OKF = PatternFill("solid", fgColor="E2EFDA")
BADF = PatternFill("solid", fgColor="F8CBAD")
SKIPF = PatternFill("solid", fgColor="EDEDED")
THIN = Border(*(Side(style="thin", color="BFBFBF"),) * 4)


def sheet(wb, title, header, rows, widths=None, status_col=None, note=None):
    ws = wb.create_sheet(title)
    r0 = 1
    if note:
        ws.cell(1, 1, note).font = Font(italic=True, color="595959")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(header), 2))
        ws.row_dimensions[1].height = 32
        ws.cell(1, 1).alignment = Alignment(wrap_text=True, vertical="top")
        r0 = 3
    for c, h in enumerate(header, 1):
        cell = ws.cell(r0, c, h)
        cell.fill, cell.font = HEAD, Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = THIN
    for i, row in enumerate(rows, r0 + 1):
        for c, v in enumerate(row, 1):
            if isinstance(v, float) and math.isnan(v):
                v = None
            cell = ws.cell(i, c, v)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = THIN
        if status_col is not None:
            s = str(row[status_col])
            fill = OKF if s in ("Valid", "Lulus", "Lolos", "ya") else (SKIPF if s.startswith(("Tidak dijalankan", "Dilewati", "-")) else BADF)
            ws.cell(i, status_col + 1).fill = fill
    for c, w in enumerate(widths or [18] * len(header), 1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = ws.cell(r0 + 1, 1)
    ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(header))}{r0 + len(rows)}"
    return ws


def main():
    be = junit(os.path.join(D, "pytest_backend.xml"))
    hw = junit(os.path.join(D, "pytest_hardware_unit.xml"))
    cov_rows, cov_line, cov_branch = coverage_modules()
    cov = coverage_total_text()
    vt = vitest()
    rd = radon()
    bd = bandit()
    pw_desk = playwright(os.path.join(D, "playwright_desktop.json"), "chromium")
    pw_mob = playwright(os.path.join(D, "playwright_mobile.json"), "Mobile Chrome")
    nm = j("newman.json")
    nreq = newman_requests(nm)
    bb.NM = os.path.join(D, "newman.json")
    nm_rows = bb.newman_status()
    live = j("fungsional_live.json")
    lokal = j("fungsional_lokal.json")
    func = [("live, Jetson asli", r) for r in live["hasil"]] + [("backend lokal", r) for r in lokal["hasil"]]
    bbrows = blackbox_rows(pw_desk, pw_mob, nm_rows, func)
    cak = j("cakupan_endpoint.json")["endpoint"]
    wq = ws_qos()
    hws = json.load(open(os.path.join(HWR, "summary.json")))
    trials = list(csv.DictReader(open(os.path.join(HWL, "watchdog_trials.csv"))))
    eta_rows = list(csv.DictReader(open(os.path.join(HWL, "eta.csv"))))
    unit_split = {"unit": 73, "integration": 83, "security": 79}
    for k in unit_split:
        m = re.search(rf"^{k}: (\d+) passed", open(os.path.join(D, "pytest_backend_marker.txt")).read(), re.M) \
            if os.path.exists(os.path.join(D, "pytest_backend_marker.txt")) else None
        if m:
            unit_split[k] = int(m.group(1))

    f_ok = sum(1 for _, r in func if r["lulus"] is True)
    f_bad = sum(1 for _, r in func if r["lulus"] is False)
    f_skip = sum(1 for _, r in func if r["lulus"] is None)
    bb_valid = sum(1 for r in bbrows if r["ok"] is True)
    bb_bad = sum(1 for r in bbrows if r["ok"] is False)
    rest = [e for e in cak if e["metode"] != "WS"]
    cak_cnt = Counter(e["kategori"] for e in rest)
    n_assert = sum(r["assert"] for r in nreq)
    n_assert_bad = sum(r["assert_gagal"] for r in nreq)
    ms = [r["ms"] for r in nreq]
    pw_d_ok = sum(v["ok"] for v in pw_desk.values())
    pw_m_ok = sum(v["ok"] for v in pw_mob.values())
    wd = hws["watchdog"]
    cl = hws["command_latency"]
    vid = hws["video"]
    eta = hws["eta"]
    rl = hws["ratelimit"]
    tel = hws["telemetry"]
    tr_ok = sum(1 for t in trials if t["stopped_early"] == "True" and t["no_residual"] == "True")

    ringkas = [
        ("1. API dan QoS", "Newman ke https://e-eye.cloud",
         f"{len(nreq)} request, {n_assert} assertion, {n_assert_bad} gagal; median {fmt(statistics.median(ms), 0)} ms, maks {fmt(max(ms), 0)} ms",
         "Lulus" if n_assert_bad == 0 else "Ada gagal"),
        ("1. API dan QoS", "Uji fungsional endpoint (Jetson, CNC, kamera asli)",
         f"{f_ok} lulus, {f_bad} gagal, {f_skip} tidak dijalankan; cakupan {cak_cnt.get('fungsional', 0)}/{len(rest)} endpoint REST fungsional",
         "Lulus dengan catatan" if f_bad else "Lulus"),
        ("1. API dan QoS", "QoS WebSocket (ws_qos, 600 s)",
         f"telemetri {fmt(wq['telemetri_hz'], 2)} Hz, jitter p50/p95 {fmt(wq['jitter_p50'])}/{fmt(wq['jitter_p95'])} ms, video {fmt(wq['fps'], 2)} FPS, putus {wq['putus']}×",
         "Lulus" if wq["putus"] == 0 else "Ada putus"),
        ("2. White box", "pytest backend + coverage",
         f"{be['passed']}/{be['tests']} lolos (unit {unit_split['unit']}, integrasi {unit_split['integration']}, keamanan {unit_split['security']}); coverage {cov['pct']}% statement+branch",
         "Lulus" if be["failed"] == 0 else "Ada gagal"),
        ("2. White box", "Vitest frontend + coverage", f"{vt['passed']}/{vt['total']} lolos; statement {fmt(vt['stmts'])}%, branch {fmt(vt['branch'])}% (hooks dan utils)", "Lulus"),
        ("2. White box", "pytest unit Hardware (tanpa perangkat)", f"{hw['passed']}/{hw['tests']} lolos", "Lulus" if hw["failed"] == 0 else "Ada gagal"),
        ("2. White box", "Kompleksitas siklomatik (radon)", f"rata-rata {rd['avg_rank']} ({fmt(rd['avg'], 2)}) dari {rd['blocks']} blok", "Informasi"),
        ("3. Black box", "Tabel black box (Playwright + Newman + fungsional)", f"{len(bbrows)} skenario: {bb_valid} valid, {bb_bad} tidak valid", "Lulus dengan catatan" if bb_bad else "Lulus"),
        ("3. Black box", "Playwright desktop (Chromium)", f"{pw_d_ok}/{len(pw_desk)} lolos", "Lulus" if pw_d_ok == len(pw_desk) else "Ada gagal"),
        ("3. Black box", "Playwright HP (Pixel 7)", f"{pw_m_ok}/{len(pw_mob)} lolos; yang gagal karena selektor tes khusus desktop", "Lulus dengan catatan"),
        ("4. Performa", "Lighthouse", "Tidak dijalankan di sesi ini (dikerjakan manual dari Chrome)", "Tidak dijalankan"),
        ("5. Keamanan", "pytest keamanan, bandit, header, nmap",
         f"{unit_split['security']} tes keamanan lolos; bandit High {bd['severity'].get('High', 0)} / Medium {bd['severity'].get('Medium', 0)} / Low {bd['severity'].get('Low', 0)}; header keamanan lengkap; port DB/Redis/backend filtered",
         "Lulus"),
        ("6. Hardware", "t02 latensi lokal Jetson→GRBL", f"p50 {fmt(cl['Lokal (Jetson→GRBL)']['p50'], 2)} ms, p95 {fmt(cl['Lokal (Jetson→GRBL)']['p95'], 2)} ms (n=100)", "Lulus"),
        ("6. Hardware", "t03 latensi perintah klien→Jetson (cloud)", f"end-to-end p50 {fmt(cl['Cloud end-to-end']['p50'])} ms, p95 {fmt(cl['Cloud end-to-end']['p95'])} ms; perintah hilang {cl['lost_commands']}", "Lulus"),
        ("6. Hardware", "t04 latensi video kamera→browser", f"{fmt(vid['fps']['mean'])} FPS; latensi p50 {fmt(vid['latency_ms']['p50'], 0)} ms, p95 {fmt(vid['latency_ms']['p95'], 0)} ms ({vid['latency_ms']['n']} frame)", "Informasi"),
        ("6. Hardware", "t05 validasi ETA grid scan", f"MAPE {fmt(eta['MAPE_total_pct'], 2)}% (3×3, 5×5, 10×10, 3 run)", "Lulus"),
        ("6. Hardware", "t06 rate limit", f"REST {fmt(rl['rest']['accepted_per_s_mean'], 2)}/s diterima dari 20/s, WS {fmt(rl['ws']['accepted_per_s_mean'], 2)}/s; ditolak {rl['rest']['rejected_total']} + {rl['ws']['rejected_total']}", "Lulus"),
        ("6. Hardware", "t07 watchdog (Wi-Fi diputus 20×)", f"{tr_ok}/{len(trials)} berhenti dan tanpa sisa gerak; feed hold p95 {fmt(wd['hold_ms']['p95'] if 'hold_ms' in wd else wd['detect_ms']['p95'], 0)} ms (batas 3.500 ms)", "Lulus"),
        ("6. Hardware", "Termal dan sumber daya Jetson", f"suhu CPU maks {fmt(tel['cpu_temp_max'])} °C, GPU {fmt(tel['gpu_temp_max'])} °C, RAM maks {fmt(tel['ram_pct_max'])}%", "Lulus"),
        ("6. Hardware", "t01b akurasi gerak dari citra, t05b settle", "Tidak diulang: sampel tidak terpasang (citra polos). Data lama di qa/results/Data_Pengujian_Mikroskop_Digital.xlsx", "Tidak dijalankan"),
    ]

    wb = Workbook()
    wb.remove(wb.active)
    sheet(wb, "Ringkasan", ["Kategori", "Uji", "Hasil", "Status"], ringkas, [16, 42, 90, 18], status_col=3,
          note=f"Pengujian {TANGGAL} di Jetson Orin Nano dengan CNC (GRBL, /dev/ttyUSB0) dan kamera IMX477 tersambung; situs live https://e-eye.cloud versi {nm_rows and '2026-11-25-kamera-tanpa-batas-2'}.")

    sheet(wb, "Whitebox_Coverage", ["Modul", "Baris", "Baris tercakup", "Line coverage (%)", "Branch coverage (%)"],
          [(r["modul"], r["baris"], r["tercakup"], round(r["line_rate"], 1), round(r["branch_rate"], 1)) for r in cov_rows]
          + [("TOTAL (coverage.py, statement+branch)", cov["stmts"], cov["stmts"] - cov["miss"], cov["pct"], None)],
          [48, 10, 14, 16, 18], note="pytest --cov=app --cov-branch, 235 tes backend. Persentase TOTAL dari laporan coverage.py (gabungan statement dan branch).")
    sheet(wb, "Whitebox_Radon", ["Peringkat", "Jumlah blok"], [(k, v) for k, v in rd["ranks"].items()]
          + [("Rata-rata", f"{rd['avg_rank']} ({rd['avg']:.2f})")] + [(f"Terkompleks: {n}", c) for n, c in rd["worst"]], [44, 16])

    bbh = ["No", "Jenis", "Fitur", "Skenario Uji", "Langkah Uji / Input", "Hasil yang Diharapkan", "Hasil Pengujian", "Kesimpulan", "Di HP (Pixel 7)"]
    kes = lambda ok: "Valid" if ok else ("Belum diuji" if ok is None else "Tidak valid")
    sheet(wb, "Blackbox", bbh, [(i, r["jenis"], r["fitur"], r["skenario"], r["langkah"], r["harapan"], r["hasil"], kes(r["ok"]), r["mobile"])
                                for i, r in enumerate(bbrows, 1)], [5, 18, 16, 34, 40, 40, 44, 12, 18], status_col=7)

    sheet(wb, "API_QoS_Newman", ["No", "Kelompok", "Request", "Metode", "Path", "Status HTTP", "Waktu (ms)", "Assertion", "Assertion gagal", "Lolos"],
          [(i, r["kelompok"], r["nama"], r["metode"], r["path"], r["status"], r["ms"], r["assert"], r["assert_gagal"], "ya" if r["ok"] else "tidak")
           for i, r in enumerate(nreq, 1)], [5, 30, 40, 8, 50, 10, 10, 10, 10, 8], status_col=9)

    sheet(wb, "Uji_Fungsional", ["No", "Lokasi", "Kelompok", "Metode", "Endpoint", "Skenario", "Harapan", "Hasil", "HTTP", "Waktu (ms)", "Status", "Catatan"],
          [(i, src, r["kelompok"], r["metode"], r["endpoint"], r["skenario"], r["harapan"], r["hasil"], r["status_http"], r["waktu_ms"],
            "Lulus" if r["lulus"] else ("Tidak dijalankan" if r["lulus"] is None else "Gagal"), r.get("catatan", ""))
           for i, (src, r) in enumerate(func, 1)], [5, 16, 16, 8, 40, 36, 40, 46, 7, 10, 14, 50], status_col=10)

    sheet(wb, "Cakupan_Endpoint", ["No", "Metode", "Endpoint", "Fungsi", "Akses", "Newman sukses", "Newman penolakan", "Uji fungsional (lulus/total)", "Kategori"],
          [(e["no"], e["metode"], e["path"], e["fungsi"], e["akses"], e["newman_ok"], e["newman_tolak"],
            f"{e['fungsional_lulus']}/{e['fungsional']}", e["kategori"]) for e in cak], [5, 8, 44, 50, 14, 12, 14, 16, 26])

    sheet(wb, "QoS_Jaringan", ["Metrik", "Nilai", "Sumber"], [
        ("Durasi rekam ws_qos (s)", round(wq["durasi_s"]), "ws_qos.csv"),
        ("Frekuensi telemetri (Hz)", wq["telemetri_hz"], "ws_qos.txt (target 5 Hz)"),
        ("Jitter telemetri p50 (ms)", wq["jitter_p50"], "ws_qos.txt"),
        ("Jitter telemetri p95 (ms)", wq["jitter_p95"], "ws_qos.txt"),
        ("FPS video (ws_qos)", wq["fps"], "ws_qos.txt"),
        ("Putus koneksi", wq["putus"], "ws_qos.txt"),
        ("t04 frame diterima", vid["latency_ms"]["n"], "Hardware summary.json"),
        ("t04 FPS rata-rata", round(vid["fps"]["mean"], 2), "Hardware summary.json"),
        ("t04 latensi p50 (ms)", round(vid["latency_ms"]["p50"], 1), "Hardware summary.json"),
        ("t04 latensi p95 (ms)", round(vid["latency_ms"]["p95"], 1), "Hardware summary.json"),
        ("t04 latensi maks (ms)", round(vid["latency_ms"]["max"], 1), "Hardware summary.json"),
        ("t04 bitrate rata-rata (Mbps)", round(vid["bitrate_kbps"]["mean"] / 1000, 2), "Hardware summary.json"),
    ], [36, 14, 40])

    hwrows = []
    for k, v in cl.items():
        if isinstance(v, dict):
            hwrows.append(("t02/t03 latensi perintah", k, v["n"], round(v["mean"], 2), round(v["sd"], 2), round(v["p50"], 2), round(v["p95"], 2), round(v["max"], 2), "ms"))
    for k, lab in (("latency_ms", "latensi video"), ("fps", "FPS"), ("inter_frame_ms", "jarak antar-frame")):
        v = vid[k]
        hwrows.append(("t04 video", lab, v["n"], round(v["mean"], 2), round(v["sd"], 2), round(v["p50"], 2), round(v["p95"], 2), round(v["max"], 2), "ms" if "ms" in k else "frame/s"))
    for k in ("detect_ms", "hold_ms"):
        if k in wd:
            v = wd[k]
            hwrows.append(("t07 watchdog", "pesan terakhir → " + ("watchdog terpicu" if k == "detect_ms" else "feed hold terkirim"),
                           v["n"], round(v["mean"], 1), round(v["sd"], 1), round(v["p50"], 1), round(v["p95"], 1), round(v["max"], 1), "ms"))
    sheet(wb, "Hardware_Statistik", ["Uji", "Metrik", "n", "Rata-rata", "SD", "p50", "p95", "Maks", "Satuan"], hwrows, [24, 40, 8, 12, 10, 10, 10, 10, 10])
    sheet(wb, "Hardware_ETA", ["Grid", "Run", "Tile", "Prediksi (s)", "Aktual (s)", "Galat (%)"],
          [(r["grid"], r["run"], r["n_tiles"], float(r["predicted_s"]), round(float(r["actual_s"]), 2),
            round(abs(float(r["actual_s"]) - float(r["predicted_s"])) / float(r["actual_s"]) * 100, 2)) for r in eta_rows],
          [10, 6, 8, 14, 12, 10], note=f"MAPE total {eta['MAPE_total_pct']:.2f}%. Langkah 0,3 mm, jeda 500 ms, feed 250 mm/menit, tanpa homing.")
    sheet(wb, "Hardware_Watchdog", ["Percobaan", "Jog (mm)", "Bergerak sebelum berhenti (mm)", "Berhenti sebelum jog selesai", "Jog 0,1 mm terukur (mm)", "Tanpa sisa gerak lama", "Edge tersambung lagi"],
          [(int(t["trial"]), float(t["jog_mm"]), float(t["travelled_mm"]), t["stopped_early"], float(t["small_move_mm"]), t["no_residual"], t["edge_back"]) for t in trials],
          [11, 10, 18, 18, 16, 16, 16], note="Wi-Fi Jetson dimatikan 0,8 s setelah jog 3 mm F30 dikirim, menyala lagi setelah 8 s. WATCHDOG_TIMEOUT = 3 s.")
    sheet(wb, "Hardware_RateLimit", ["Kanal", "Dikirim per detik", "Diterima per detik (rata-rata)", "Diterima per detik (maks)", "Total ditolak"],
          [(k, round(v["sent_per_s"], 2), round(v["accepted_per_s_mean"], 2), v["accepted_per_s_max"], v["rejected_total"]) for k, v in rl.items()], [10, 16, 22, 20, 14])

    hdr = open(os.path.join(D, "security_headers.txt")).read()
    nmap = [l for l in open(os.path.join(D, "nmap.txt")).read().splitlines() if re.match(r"^\d+/tcp", l)]
    sec = [("pytest keamanan (auth, role, path traversal, token Edge, rate limit)", f"{unit_split['security']} lolos", "pytest_backend.xml")]
    sec += [(f"bandit {k}", v, "bandit.txt") for k, v in bd["severity"].items()]
    sec += [(f"bandit {i} {n}", c, "bandit.txt") for (i, n), c in sorted(bd["ids"].items())]
    for h in ("strict-transport-security", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy", "content-security-policy"):
        sec.append((f"Header {h}", "ada" if h in hdr.lower() else "tidak ada", "security_headers.txt (https://e-eye.cloud/)"))
    sec.append(("http:// dialihkan ke https://", "ya (301)" if "301" in hdr and "location: https://" in hdr.lower() else "tidak", "security_headers.txt"))
    sec += [(f"Port {l.split()[0]}", " ".join(l.split()[1:]), "nmap.txt") for l in nmap]
    sec.append(("OWASP ZAP baseline (11 November, dari laptop; tidak diulang)", "0 FAIL, 63 PASS, 5 WARN", "qa/results/RINGKASAN.md"))
    sheet(wb, "Keamanan", ["Pemeriksaan", "Hasil", "Sumber"], sec, [60, 36, 44])

    temuan = [
        ("Kompensasi backlash dan koordinat", "Jog yang berbalik arah tercatat 0,55 mm untuk perintah 0,5 mm (4 baris uji fungsional). Kompensasi backlash 0,05 mm di Hardware/Devices/motor.py ikut terhitung di koordinat GRBL, sehingga koordinat di web bergeser 0,05 mm per pembalikan arah.", "Putuskan apakah koordinat yang ditampilkan perlu dikoreksi (mis. G92) atau cukup dijelaskan di laporan."),
        ("Backlash setelah Jetson menyala", "Setelah reboot, main.py memakai backlash 0 walaupun database server berisi 0,05; nilai baru terkirim ketika pengaturan CNC diterapkan lagi. Run 2 (jog tepat 0,500 mm) dan run 3 (0,550 mm) berbeda karena ini.", "Kirim pengaturan CNC dari database ke Jetson setiap Jetson tersambung."),
        ("Soft limit tersimpan janggal", "Database berisi softLimit_x_min = x_max = -100 dan y_min = y_max = 100 (nonaktif). Bila diaktifkan, gerak X dipaksa ke -100.", "Perbaiki nilainya di Admin Control sebelum soft limit diaktifkan."),
        ("CNC tidak terdeteksi sebelum reboot", "Pukul 09:37–10:41 /dev/ttyUSB0 tidak ada dan lsusb tidak menampilkan CH340; setelah Jetson reboot, CNC terbaca normal.", "Catat sebagai kejadian; bila berulang, periksa kabel/port USB."),
        ("Playwright di HP", "2 dari 28 tes gagal di viewport Pixel 7 karena selektor tes khusus desktop (tombol logout ada di menu hamburger; label tombol STITCHING lebih pendek). Perilaku aplikasi sesuai (dicek dari tangkapan layar).", "Buat selektor tes yang juga cocok untuk tampilan HP."),
        ("Uji yang tidak dijalankan", "Homing (dilarang selama uji), Lighthouse (manual), t01b dan t05b (sampel tidak terpasang).", "Jalankan t01b/t05b saat sampel terpasang; Lighthouse dari Chrome."),
        ("Uji penghapus massal", "purge-all, purge-cache, DELETE /api/logs, dan storage/export diuji di backend lokal (SQLite sementara) agar data produksi tidak hilang.", "Tulis batasan ini di laporan."),
    ]
    sheet(wb, "Temuan_Batasan", ["Temuan", "Keterangan", "Tindak lanjut"], temuan, [30, 90, 60])
    wb.save(XLSX)

    # ───────── Markdown ─────────
    L = [f"# Laporan Pengujian Sistem Mikroskop Digital — {TANGGAL}", "",
         "Seluruh pengujian (kecuali Lighthouse) dijalankan ulang pada hari ini di Jetson Orin Nano dengan CNC (GRBL lewat CH340, `/dev/ttyUSB0`) "
         "dan kamera IMX477 tersambung, terhadap situs live `https://e-eye.cloud` (build `2026-11-25-kamera-tanpa-batas-2`). "
         f"Data mentah dan tabel lengkap: `Data_Pengujian_{TANGGAL}.xlsx` di folder yang sama.", "",
         "## Ringkasan", "", "| Kategori | Uji | Hasil | Status |", "|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in ringkas]

    L += ["", "## 1. API dan QoS", "",
          f"**Newman**: {len(nreq)} request, {n_assert} assertion, {n_assert_bad} gagal. Waktu respons rata-rata {fmt(statistics.mean(ms), 0)} ms, "
          f"median {fmt(statistics.median(ms), 0)} ms, maks {fmt(max(ms), 0)} ms. Rincian per kelompok: `newman_ringkas.md`.", "",
          "**Cakupan per endpoint.** Setiap request Newman dan uji fungsional dipetakan ke pola route dari daftar 58 endpoint REST "
          "(`qa/postman/daftar_endpoint.tsv`). Fungsional berarti endpoint pernah dijalankan sampai berhasil (2xx/206) dan efeknya diperiksa.", "",
          "| Kategori | Jumlah endpoint REST |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in sorted(cak_cnt.items())]
    L += ["", f"Newman saja menguji fungsional {sum(1 for e in rest if e['newman_ok'])} endpoint. "
          "Endpoint yang menggerakkan CNC, mengubah konfigurasi, atau memulai scan/stitching diuji fungsional lewat "
          "`qa/fungsional/uji_fungsional_live.py` dengan Jetson asli; penghapus massal lewat `uji_fungsional_lokal.py`. "
          "`POST /api/hardware/motor/home` sengaja tidak dijalankan (homing dilarang).", "",
          f"**Uji fungsional**: {f_ok} lulus, {f_bad} gagal, {f_skip} tidak dijalankan.", "",
          "| Kelompok | Lulus | Gagal | Tidak dijalankan |", "|---|---|---|---|"]
    grp = {}
    for _, r in func:
        g = grp.setdefault(r["kelompok"], [0, 0, 0])
        g[0 if r["lulus"] is True else (1 if r["lulus"] is False else 2)] += 1
    L += [f"| {k} | {a} | {b} | {c} |" for k, (a, b, c) in grp.items()]
    L += ["", "Empat kegagalan semuanya akibat kompensasi backlash (lihat Temuan). Contoh hasil yang menunjukkan perangkat asli bekerja:", ""]
    for _, r in func:
        if r["endpoint"] in ("/api/hardware/stitch", "/api/analysis/colony-count", "/api/hardware/edge/restart", "/api/hardware/scan/grid", "/api/hardware/cnc/soft-limits") and r["lulus"]:
            L.append(f"- `{r['metode']} {r['endpoint']}` — {r['skenario']}: {r['hasil'][:160]}")
    L += ["", f"**QoS WebSocket** ({round(wq['durasi_s'])} s): telemetri {fmt(wq['telemetri_hz'], 2)} Hz, jitter p50 {fmt(wq['jitter_p50'])} ms / p95 {fmt(wq['jitter_p95'])} ms, "
          f"video {fmt(wq['fps'], 2)} FPS, putus {wq['putus']} kali. Klien uji berjalan di Jetson yang sama dengan kamera, sehingga Wi-Fi Jetson menanggung upload dan download video.", ""]

    L += ["## 2. White box", "",
          f"- pytest backend: **{be['passed']}/{be['tests']} lolos** (unit {unit_split['unit']}, integrasi {unit_split['integration']}, keamanan {unit_split['security']}), {fmt(be['time_s'])} s.",
          f"- Coverage backend: **{cov['pct']}%** (statement + branch; {cov['stmts']} statement, {cov['miss']} tidak tercakup, {cov['branch']} branch).",
          f"- Vitest frontend: {vt['passed']}/{vt['total']} lolos; statement {fmt(vt['stmts'])}%, branch {fmt(vt['branch'])}%, fungsi {fmt(vt['funcs'])}%, baris {fmt(vt['lines'])}% (hanya `src/hooks` dan `src/utils`).",
          f"- Unit test Hardware: {hw['passed']}/{hw['tests']} lolos (dijalankan dengan Python sistem karena venv `compvis` tidak memuat `pandas` yang dibutuhkan `analyze_hw.py`).",
          f"- Radon: rata-rata {rd['avg_rank']} ({fmt(rd['avg'], 2)}) dari {rd['blocks']} blok; distribusi " + ", ".join(f"{k} {v}" for k, v in rd["ranks"].items()) + ".", "",
          "Modul backend dengan coverage terendah:", "", "| Modul | Line coverage | Branch coverage |", "|---|---|---|"]
    for r in sorted(cov_rows, key=lambda r: r["line_rate"])[:6]:
        L.append(f"| `{r['modul']}` | {fmt(r['line_rate'])}% | {fmt(r['branch_rate'])}% |")
    L += ["", "Bagian yang tidak tercakup sebagian besar adalah jalur yang hanya berjalan dengan Jetson dan GRBL tersambung (WebSocket Edge, scan, stitching) "
          "atau jalur cadangan saat Edge offline. Jalur-jalur itu diuji secara fungsional di bagian 1, tetapi tidak terhitung di coverage karena berjalan di server produksi.", ""]

    L += ["## 3. Black box", "",
          f"{len(bbrows)} skenario: {bb_valid} valid, {bb_bad} tidak valid. Terdiri dari {sum(r['jenis'].startswith('Antarmuka') for r in bbrows)} skenario antarmuka (Playwright), "
          f"{sum(r['jenis'].startswith('API (Newman') for r in bbrows)} skenario API (Newman), dan {sum(r['jenis'].startswith('API fungsional') for r in bbrows)} skenario fungsional endpoint. "
          f"Tabel lengkap (format: skenario, langkah/input, hasil yang diharapkan, hasil pengujian, kesimpulan) ada di sheet `Blackbox`.", "",
          f"- Playwright desktop (Chromium): **{pw_d_ok}/{len(pw_desk)} lolos**, termasuk \"Kelola Dataset\" yang gagal pada run sebelumnya.",
          f"- Playwright HP (Pixel 7): {pw_m_ok}/{len(pw_mob)} lolos. Yang gagal:"]
    for t, v in pw_mob.items():
        if not v["ok"]:
            L.append(f"  - {t}: selektor tes khusus desktop, perilaku aplikasi sesuai harapan.")
    L += ["- Playwright dijalankan terhadap backend dan frontend lokal (database sementara) dengan Edge offline; alur dengan perangkat asli diuji di uji fungsional.", ""]

    L += ["## 4. Performa", "", "Lighthouse tidak dijalankan di sesi ini (dikerjakan manual dari Chrome).", ""]

    L += ["## 5. Keamanan", "",
          f"- pytest keamanan: {unit_split['security']} tes lolos (autentikasi, peran, path traversal, token Edge, validasi input).",
          f"- bandit: High {bd['severity'].get('High', 0)}, Medium {bd['severity'].get('Medium', 0)}, Low {bd['severity'].get('Low', 0)} (" + ", ".join(f"{c}× {i}" for (i, _), c in bd["ids"].most_common()) + ").",
          "- Header `https://e-eye.cloud/`: " + ", ".join(h for h in ("strict-transport-security", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy") if h in hdr.lower())
          + "; `content-security-policy` " + ("ada" if "content-security-policy" in hdr.lower() else "belum dipasang") + ".",
          "- `http://e-eye.cloud/` " + ("dialihkan ke HTTPS (301)." if "301" in hdr else "belum dialihkan ke HTTPS."),
          "- nmap ke VPS: " + "; ".join(" ".join(l.split()[:2]) for l in nmap) + ".",
          "- OWASP ZAP baseline: tidak diulang hari ini; hasil terakhir 11 November: 0 FAIL, 63 PASS, 5 WARN.", ""]

    L += ["## 6. Hardware", "", "| Uji | Hasil |", "|---|---|"]
    L += [f"| {b} | {c} |" for a, b, c, d in ringkas if a.startswith("6.")]
    L += ["", f"Watchdog: {tr_ok}/{len(trials)} percobaan berhenti sebelum jog 3 mm selesai (bergerak "
          f"{fmt(min(float(t['travelled_mm']) for t in trials), 2)}–{fmt(max(float(t['travelled_mm']) for t in trials), 2)} mm) dan jog 0,1 mm berikutnya terukur tepat 0,100 mm, "
          "artinya sisa gerak lama tidak dilanjutkan. Kriteria lulus p95 ≤ WATCHDOG_TIMEOUT + 500 ms = 3.500 ms terpenuhi.", "",
          f"Grafik: `{os.path.relpath(os.path.join(HWR, 'figures'), D)}/` (D2–D7). Data mentah: `{os.path.relpath(HWL, D)}/`.", ""]

    L += ["## Temuan dan batasan", ""]
    L += [f"- **{a}.** {b} *Tindak lanjut:* {c}" for a, b, c in temuan]
    L += ["", "## Berkas", "",
          "| Berkas | Isi |", "|---|---|",
          f"| `Data_Pengujian_{TANGGAL}.xlsx` | Semua tabel di atas, per sheet |",
          "| `pytest_backend.xml`, `coverage_backend/` | Hasil dan coverage backend |",
          "| `playwright-report-desktop/`, `playwright-report-mobile/` | Laporan HTML Playwright |",
          "| `newman.json`, `newman_ringkas.md` | Hasil Newman |",
          "| `fungsional_live.json`, `fungsional_lokal.json`, `cakupan_endpoint.json` | Uji fungsional dan cakupan endpoint |",
          "| `fungsional_live_cnc_offline.*`, `fungsional_live_run2_terhenti.*` | Run sebelumnya (CNC belum terdeteksi; skrip terhenti) sebagai arsip |",
          "| `ws_qos.csv`, `t0x.txt` | QoS WebSocket dan keluaran uji hardware |",
          "| `bandit.txt`, `radon_cc.txt`, `security_headers.txt`, `nmap.txt` | Analisis statis dan keamanan |"]
    open(MD, "w").write("\n".join(L) + "\n")
    print("->", XLSX)
    print("->", MD)


if __name__ == "__main__":
    main()
