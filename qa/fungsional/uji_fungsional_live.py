#!/usr/bin/env python3
"""Uji fungsional endpoint ke situs live dengan Jetson, CNC, dan kamera sungguhan.

    source ~/.qa_env; BASE_URL=https://e-eye.cloud python3 qa/fungsional/uji_fungsional_live.py

Melengkapi Newman: endpoint yang di Newman hanya diuji penolakan aksesnya di sini dijalankan
sampai berhasil, lalu efeknya diperiksa (posisi motor dari telemetri, berkas di Jetson,
konfigurasi tersimpan, dan sebagainya).

Aturan keamanan:
- Tidak ada homing. Gerak motor maksimal 0,5 mm per perintah, total grid di bawah 1 mm, dan
  motor dikembalikan ke titik awal di akhir.
- Konfigurasi (kamera, CNC, soft limit, AI, Auto Gather) dibaca dulu, lalu dikembalikan ke nilai
  aslinya. set-position memakai koordinat saat ini, jadi koordinat tidak berubah.
- Data uji (satu folder dataset, satu akun operator, sesi scan) dibuat sendiri dan dihapus lagi.
  Dataset lain hanya dibaca. purge-all, purge-cache, DELETE /api/logs, dan storage/export
  diuji di backend lokal (uji_fungsional_lokal.py), bukan di sini.
Keluaran: qa/hasil_<tanggal>/fungsional_live.json
"""
import asyncio
import io
import json
import os
import sys
import tempfile
import time
import uuid
from datetime import datetime

import cv2
import numpy as np
import requests
import websockets

BASE = os.environ.get("BASE_URL", "https://e-eye.cloud").rstrip("/")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "..", f"hasil_{datetime.now():%Y-%m-%d}")
HW = os.path.abspath(os.path.join(HERE, "..", "..", "..", "Hardware"))
CALIB_DIR = os.path.join(HW, "local_calibration")
STITCH_SOURCE = os.environ.get("STITCH_FOLDER", "a0312ceb")  # "E_Coli 3x3", hanya dibaca
SAMPLE = os.path.join(HERE, "..", "postman", "sample_tile.jpg")

RESULTS = []


def edge_token():
    for line in open(os.path.join(HW, ".env")):
        if line.startswith("EDGE_DEVICE_TOKEN="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


class Case:
    """Satu baris hasil: endpoint, skenario, harapan, hasil nyata, waktu, lulus/gagal."""

    def __init__(self, group, method, path, scenario, expected):
        self.row = {"no": len(RESULTS) + 1, "kelompok": group, "metode": method, "endpoint": path,
                    "skenario": scenario, "harapan": expected, "hasil": "", "status_http": None,
                    "waktu_ms": None, "lulus": False, "catatan": ""}
        RESULTS.append(self.row)

    def http(self, resp, t0):
        self.row["status_http"] = resp.status_code
        self.row["waktu_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        return resp

    def done(self, ok, result, note=""):
        self.row["lulus"] = bool(ok)
        self.row["hasil"] = result
        if note:
            self.row["catatan"] = note
        print(f"[{'LULUS' if ok else 'GAGAL'}] {self.row['metode']} {self.row['endpoint']}: {result}", flush=True)
        return ok

    def skip(self, why):
        self.row["lulus"] = None
        self.row["hasil"] = "Tidak dijalankan"
        self.row["catatan"] = why
        print(f"[LEWAT] {self.row['metode']} {self.row['endpoint']}: {why}", flush=True)


class Api:
    def __init__(self, token):
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {token}"

    def call(self, case, method, path, **kw):
        kw.setdefault("timeout", 60)
        t0 = time.perf_counter()
        try:
            r = self.s.request(method, BASE + path, **kw)
        except requests.RequestException as e:
            case.row["catatan"] = f"koneksi gagal: {e}"
            raise
        return case.http(r, t0)

    def get(self, path, **kw):
        return self.s.get(BASE + path, timeout=kw.pop("timeout", 30), **kw)


class Pilot:
    """Koneksi WebSocket Pilot (Admin mengambil alih kursi) + telemetri terakhir.

    Berjalan di thread dan event loop sendiri, supaya request HTTP sinkron di uji utama tidak
    menahan pembacaan frame dan balasan ping keepalive (server memutus dengan kode 1011)."""

    def __init__(self):
        self.ws = None
        self.tel = None
        self.tel_at = 0.0
        self.room = None
        self.events = []
        self.loop = None

    async def open(self, token):
        import threading
        url = BASE.replace("https://", "wss://").replace("http://", "ws://") + f"/api/hardware/client/ws?token={token}"
        ready = threading.Event()
        err = []

        def runner():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            try:
                self.loop.run_until_complete(self._connect(url))
            except BaseException as e:  # noqa: BLE001
                err.append(e)
                ready.set()
                return
            ready.set()
            self.loop.create_task(self.reader())
            self.loop.create_task(self.heartbeat())
            self.loop.run_forever()

        threading.Thread(target=runner, daemon=True).start()
        await asyncio.to_thread(ready.wait, 30)
        if err or self.ws is None:
            raise SystemExit(f"Tidak mendapat kursi Pilot: {err}")

    async def _connect(self, url):
        self.ws = await websockets.connect(url, max_size=None, ping_interval=20, ping_timeout=120)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            m = json.loads(await asyncio.wait_for(self.ws.recv(), 5))
            if m.get("event") == "ROLE_ASSIGNED":
                if m.get("role") == "PILOT":
                    return
                await self.ws.send(json.dumps({"action": "TAKEOVER"}))
        raise RuntimeError("tidak mendapat peran PILOT")

    async def reader(self):
        try:
            async for raw in self.ws:
                if isinstance(raw, bytes) or len(raw) > 200_000:
                    continue
                m = json.loads(raw)
                ev = m.get("event")
                if ev == "TELEMETRY_DATA" and m.get("position"):
                    self.tel, self.tel_at = m, time.monotonic()
                elif ev == "ROOM_STATE_UPDATE":
                    self.room = m
                elif ev:
                    self.events.append((time.monotonic(), m))
        except websockets.ConnectionClosed as e:
            print("WebSocket Pilot tertutup:", e, flush=True)

    async def heartbeat(self):
        while True:
            await asyncio.sleep(15)
            try:
                await self.ws.send(json.dumps({"action": "HEARTBEAT"}))
            except Exception:
                return

    async def send(self, obj):
        fut = asyncio.run_coroutine_threadsafe(self.ws.send(json.dumps(obj)), self.loop)
        await asyncio.to_thread(fut.result, 10)

    async def close(self):
        try:
            fut = asyncio.run_coroutine_threadsafe(self.ws.close(), self.loop)
            await asyncio.to_thread(fut.result, 10)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def pos(self):
        p = self.tel["position"]
        return {"X": float(p["X"]), "Y": float(p["Y"]), "Z": float(p.get("Z", 0.0))}

    async def wait(self, pred, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.tel and pred(self.tel):
                return True
            await asyncio.sleep(0.2)
        return False

    async def wait_idle_at(self, target, timeout=30, tol=0.01):
        def ok(t):
            p = t["position"]
            return (t.get("status") == "Idle" and abs(float(p["X"]) - target["X"]) < tol
                    and abs(float(p["Y"]) - target["Y"]) < tol)
        return await self.wait(ok, timeout)

    async def goto(self, target):
        await self.send({"action": "MOVE_MOTOR", "gcode": "G90"})
        await asyncio.sleep(0.4)
        await self.send({"action": "MOVE_MOTOR", "gcode": f"G1 X{target['X']:.3f} Y{target['Y']:.3f} F250"})
        return await self.wait_idle_at(target, 60)


def make_test_media(tmp):
    """Dua JPG dan satu MP4 kecil, dibuat dari tile contoh."""
    img = cv2.imread(SAMPLE)
    paths = []
    for i in range(2):
        p = os.path.join(tmp, f"uji_fungsional_{i}.jpg")
        cv2.imwrite(p, cv2.flip(img, i))
        paths.append(p)
    mp4 = os.path.join(tmp, "uji_fungsional.mp4")
    h, w = img.shape[:2]
    vw = cv2.VideoWriter(mp4, cv2.VideoWriter_fourcc(*"mp4v"), 10, (w, h))
    for i in range(20):
        vw.write(np.roll(img, i * 5, axis=1))
    vw.release()
    return paths, mp4


async def run():
    os.makedirs(OUT_DIR, exist_ok=True)
    user, pw = os.environ["TEST_USER"], os.environ["TEST_PASS"]
    r = requests.post(f"{BASE}/api/auth/login", json={"username": user, "password": pw}, timeout=30)
    r.raise_for_status()
    token = r.json()["access_token"]
    api = Api(token)
    etok = edge_token()

    original_cfg = api.get("/api/hardware/config").json()
    pilot = Pilot()
    await pilot.open(token)
    if not await pilot.wait(lambda t: True, 20):
        raise SystemExit("Telemetri Jetson tidak masuk. Pastikan main.py jalan.")
    await pilot.wait(lambda t: t.get("status") == "Idle", 20)
    origin = pilot.pos()
    if os.environ.get("ORIGIN_XY"):
        # Pulihkan titik awal run sebelumnya yang terhenti, lalu pakai sebagai titik awal.
        ox, oy = (float(v) for v in os.environ["ORIGIN_XY"].split(","))
        print(f"Membawa motor dari X{origin['X']:.3f} Y{origin['Y']:.3f} ke X{ox:.3f} Y{oy:.3f}", flush=True)
        if not await pilot.goto({"X": ox, "Y": oy}):
            raise SystemExit("Motor tidak sampai di titik awal yang diminta.")
        origin = pilot.pos()
    print(f"Titik awal: X{origin['X']:.3f} Y{origin['Y']:.3f} Z{origin['Z']:.3f}", flush=True)

    tmp = tempfile.mkdtemp(prefix="uji_fungsional_")
    jpgs, mp4 = make_test_media(tmp)
    state = {"folder": None, "sessions": [], "op_id": None, "op_ws": None, "bus_off": False}

    try:
        await motor_tests(api, pilot, origin)
        await bus_tests(api, pilot, origin, state)
        await camera_tests(api, pilot, original_cfg)
        await cnc_tests(api, pilot, origin, original_cfg)
        await config_tests(api, original_cfg)
        await room_tests(api, pilot, state)
        await scan_tests(api, pilot, origin, state)
        await dataset_tests(api, pilot, state, jpgs, mp4, etok)
        await stitch_tests(api, pilot, state)
        await analysis_tests(api, jpgs)
        await edge_restart_test(api, pilot)
    finally:
        await cleanup(api, pilot, origin, original_cfg, state)
        with open(os.path.join(OUT_DIR, "fungsional_live.json"), "w") as f:
            json.dump({"waktu": datetime.now().isoformat(timespec="seconds"), "base": BASE,
                       "titik_awal": origin, "hasil": RESULTS}, f, indent=1, ensure_ascii=False)
        ok = sum(1 for r in RESULTS if r["lulus"] is True)
        bad = sum(1 for r in RESULTS if r["lulus"] is False)
        skip = sum(1 for r in RESULTS if r["lulus"] is None)
        print(f"\nSelesai: {ok} lulus, {bad} gagal, {skip} tidak dijalankan.")


# ───────────────────────────── Kendali motor ─────────────────────────────

async def motor_tests(api, pilot, origin):
    c = Case("Kendali motor", "POST", "/api/hardware/motor/unlock", "Buka kunci alarm GRBL ($X) sebagai Pilot",
             "200 SUCCESS; status GRBL tetap Idle (bukan Alarm)")
    r = api.call(c, "POST", "/api/hardware/motor/unlock")
    ok = r.status_code == 200 and await pilot.wait(lambda t: t.get("status") == "Idle", 10)
    c.done(ok, f"{r.status_code} {r.json().get('mode')}, status GRBL {pilot.tel.get('status')}")

    for axis in ("X", "Y"):
        for delta in (0.5, -0.5):
            start = pilot.pos()
            target = dict(start)
            target[axis] += delta
            c = Case("Kendali motor", "POST", "/api/hardware/motor/move",
                     f"Jog sumbu {axis} {delta:+.1f} mm, F250", f"200; posisi {axis} berubah {delta:+.1f} mm (±0,01 mm)")
            r = api.call(c, "POST", "/api/hardware/motor/move",
                         json={"axis": axis, "value": delta, "feed_rate": 250, "unit": "mm"})
            arrived = r.status_code == 200 and await pilot.wait_idle_at(target, 20)
            moved = pilot.pos()[axis] - start[axis]
            c.done(arrived, f"{r.status_code}; posisi {axis} berubah {moved:+.3f} mm")
            await asyncio.sleep(0.6)  # di atas batas laju perintah REST

    c = Case("Kendali motor", "POST", "/api/hardware/motor/move", "Sumbu tidak dikenal (A)",
             "400, motor tidak bergerak")
    before = pilot.pos()
    r = api.call(c, "POST", "/api/hardware/motor/move", json={"axis": "A", "value": 0.5, "feed_rate": 250, "unit": "mm"})
    await asyncio.sleep(1.0)
    still = abs(pilot.pos()["X"] - before["X"]) < 0.005 and abs(pilot.pos()["Y"] - before["Y"]) < 0.005
    c.done(r.status_code == 400 and still, f"{r.status_code}; motor {'diam' if still else 'BERGERAK'}")

    p = pilot.pos()
    c = Case("Kendali motor", "POST", "/api/hardware/motor/set-position",
             "Tulis ulang koordinat kerja dengan koordinat saat ini (G92)",
             "200; koordinat di telemetri tidak berubah (±0,01 mm), motor tidak bergerak")
    r = api.call(c, "POST", "/api/hardware/motor/set-position", json={"x": p["X"], "y": p["Y"], "z": p["Z"]})
    await asyncio.sleep(2.0)
    q = pilot.pos()
    same = all(abs(q[a] - p[a]) < 0.01 for a in "XYZ")
    c.done(r.status_code == 200 and same,
           f"{r.status_code}; sebelum X{p['X']:.3f} Y{p['Y']:.3f}, sesudah X{q['X']:.3f} Y{q['Y']:.3f}")

    c = Case("Kendali motor", "POST", "/api/hardware/motor/home", "Homing ($H)", "Motor kembali ke titik home")
    c.skip("Sengaja tidak dijalankan: mesin tanpa limit switch homing; homing dilarang selama uji")

    if not await pilot.goto(origin):
        raise SystemExit("Motor tidak kembali ke titik awal setelah uji gerak.")


async def bus_tests(api, pilot, origin, state):
    c = Case("Fail-safe", "POST", "/api/hardware/bus/toggle", "Nonaktifkan hardware bus",
             "200 enabled=false; perintah gerak berikutnya ditolak 503 dan motor diam")
    r = api.call(c, "POST", "/api/hardware/bus/toggle", json={"enabled": False})
    state["bus_off"] = r.status_code == 200
    await asyncio.sleep(0.6)
    before = pilot.pos()
    r2 = api.s.post(
        BASE + "/api/hardware/motor/move", json={"axis": "X", "value": 0.3, "feed_rate": 250, "unit": "mm"}, timeout=30)
    await asyncio.sleep(1.5)
    still = abs(pilot.pos()["X"] - before["X"]) < 0.005
    c.done(r.status_code == 200 and r.json().get("enabled") is False and r2.status_code == 503 and still,
           f"{r.status_code} enabled={r.json().get('enabled')}; gerak berikutnya {r2.status_code}, motor {'diam' if still else 'BERGERAK'}")

    c = Case("Fail-safe", "POST", "/api/hardware/bus/toggle", "Aktifkan kembali hardware bus",
             "200 enabled=true; gerak +0,3 mm kembali berjalan")
    r = api.call(c, "POST", "/api/hardware/bus/toggle", json={"enabled": True})
    state["bus_off"] = not (r.status_code == 200)
    await asyncio.sleep(0.6)
    target = dict(pilot.pos())
    target["X"] += 0.3
    r2 = api.s.post(BASE + "/api/hardware/motor/move",
                    json={"axis": "X", "value": 0.3, "feed_rate": 250, "unit": "mm"}, timeout=30)
    moved = r2.status_code == 200 and await pilot.wait_idle_at(target, 20)
    c.done(r.status_code == 200 and moved, f"{r.status_code} enabled={r.json().get('enabled')}; gerak {r2.status_code}, "
           f"{'sampai' if moved else 'TIDAK sampai'} di X{target['X']:.3f}")
    await pilot.goto(origin)


# ───────────────────────────── Kamera ─────────────────────────────

async def camera_tests(api, pilot, cfg):
    orig_shutter = int(float(cfg["shutter_speed"])) if cfg.get("shutter_speed") else None
    orig_iso = int(float(cfg["exposure"])) if cfg.get("exposure") else None

    def cam(t):
        return t.get("camera_settings") or {}

    c = Case("Kamera", "POST", "/api/hardware/camera/settings", "Terapkan shutter 20000 µs, ISO 200",
             "200; telemetri Jetson melaporkan shutter 20000 dan ISO 200; nilai tersimpan di konfigurasi")
    r = api.call(c, "POST", "/api/hardware/camera/settings", json={"shutter_speed": 20000, "iso": 200})
    applied = await pilot.wait(lambda t: cam(t).get("shutter_us") == 20000 and cam(t).get("iso") == 200, 20)
    saved = api.get("/api/hardware/config").json()
    c.done(r.status_code == 200 and applied and saved.get("shutter_speed") == "20000" and saved.get("exposure") == "200",
           f"{r.status_code}; kamera Jetson {cam(pilot.tel)}; tersimpan shutter={saved.get('shutter_speed')} ISO={saved.get('exposure')}")

    c = Case("Kamera", "POST", "/api/hardware/config/camera/default", "Kembalikan kamera ke bawaan (Admin)",
             "200; Jetson kembali ke eksposur otomatis (shutter dan ISO kosong)")
    r = api.call(c, "POST", "/api/hardware/config/camera/default")
    auto = await pilot.wait(lambda t: cam(t).get("shutter_us") is None and cam(t).get("iso") is None, 20)
    c.done(r.status_code == 200 and auto, f"{r.status_code}; kamera Jetson {cam(pilot.tel)}")

    if orig_shutter is not None and orig_iso is not None:
        c = Case("Kamera", "POST", "/api/hardware/camera/settings",
                 f"Pulihkan pengaturan semula (shutter {orig_shutter}, ISO {orig_iso})",
                 "200; telemetri melaporkan nilai semula")
        r = api.call(c, "POST", "/api/hardware/camera/settings", json={"shutter_speed": orig_shutter, "iso": orig_iso})
        back = await pilot.wait(lambda t: cam(t).get("shutter_us") == orig_shutter and cam(t).get("iso") == orig_iso, 20)
        c.done(r.status_code == 200 and back, f"{r.status_code}; kamera Jetson {cam(pilot.tel)}")

    for mode in ("dark", "flat"):
        path = os.path.join(CALIB_DIR, f"{mode}.npy")
        backup = open(path, "rb").read() if os.path.exists(path) else None
        mtime = os.path.getmtime(path) if os.path.exists(path) else 0
        c = Case("Kamera", "POST", f"/api/hardware/camera/flatfield?mode={mode}",
                 f"Ambil referensi {mode}-frame di Jetson", f"200; berkas local_calibration/{mode}.npy di Jetson diperbarui")
        r = api.call(c, "POST", f"/api/hardware/camera/flatfield?mode={mode}")
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not (os.path.exists(path) and os.path.getmtime(path) > mtime):
            await asyncio.sleep(0.5)
        written = os.path.exists(path) and os.path.getmtime(path) > mtime
        shape = np.load(path).shape if written else None
        c.done(r.status_code == 200 and written, f"{r.status_code}; {mode}.npy {'ditulis, ukuran ' + str(shape) if written else 'tidak berubah'}",
               "Referensi lama dipulihkan setelah uji; koreksi flat-field tetap nonaktif (FLATFIELD_ENABLED=0)")
        if backup is not None:
            open(path, "wb").write(backup)
        elif os.path.exists(path):
            os.remove(path)


# ───────────────────────────── CNC ─────────────────────────────

async def cnc_tests(api, pilot, origin, cfg):
    c = Case("Pengaturan CNC", "POST", "/api/hardware/cnc/settings", "Ubah feed rate ke 200 mm/menit (field lain tetap)",
             "200; applied.feed_rate=200, backlash/akselerasi/settle tidak berubah; tersimpan di konfigurasi")
    r = api.call(c, "POST", "/api/hardware/cnc/settings", json={"feed_rate": 200})
    a = r.json().get("applied", {})
    saved = api.get("/api/hardware/config").json()
    keep = (str(a.get("backlash")) == cfg.get("backlash") and str(a.get("acceleration")) == cfg.get("acceleration")
            and str(a.get("settle_time")) == cfg.get("settle_time"))
    c.done(r.status_code == 200 and a.get("feed_rate") == 200 and keep and saved.get("feedRate") == "200.0",
           f"{r.status_code}; applied {a}; tersimpan feedRate={saved.get('feedRate')}")

    c = Case("Pengaturan CNC", "POST", "/api/hardware/config/cnc/default", "Kembalikan CNC ke bawaan",
             "200; konfigurasi CNC kembali 250 / 0,05 / 10 / 500 (dari nilai bawaan server)")
    r = api.call(c, "POST", "/api/hardware/config/cnc/default")
    saved = api.get("/api/hardware/config").json()
    gone = all(k not in saved for k in ("feedRate", "backlash", "acceleration", "settle_time"))
    c.done(r.status_code == 200 and gone, f"{r.status_code}; kunci CNC di DB {'dihapus (memakai bawaan)' if gone else 'masih ada'}")

    c = Case("Pengaturan CNC", "POST", "/api/hardware/cnc/settings", "Pulihkan nilai CNC semula",
             "200; konfigurasi sama persis dengan sebelum uji")
    body = {"feed_rate": float(cfg["feedRate"]), "backlash": float(cfg["backlash"]),
            "acceleration": float(cfg["acceleration"]), "settle_time": int(float(cfg["settle_time"]))}
    r = api.call(c, "POST", "/api/hardware/cnc/settings", json=body)
    saved = api.get("/api/hardware/config").json()
    same = all(saved.get(k) == cfg.get(k) for k in ("feedRate", "backlash", "acceleration", "settle_time"))
    c.done(r.status_code == 200 and same, f"{r.status_code}; {dict((k, saved.get(k)) for k in ('feedRate', 'backlash', 'acceleration', 'settle_time'))}")

    p = pilot.pos()
    lim = round(p["X"] + 0.2, 3)
    c = Case("Pengaturan CNC", "POST", "/api/hardware/cnc/soft-limits",
             f"Aktifkan soft limit X maks = posisi + 0,2 mm, lalu jog X +0,5 mm",
             "200; Jetson memotong gerak sehingga X berhenti di batas (+0,2 mm), bukan +0,5 mm")
    r = api.call(c, "POST", "/api/hardware/cnc/soft-limits",
                 json={"enabled": True, "x_min": p["X"] - 5, "x_max": lim, "y_min": p["Y"] - 5, "y_max": p["Y"] + 5})
    await asyncio.sleep(1.0)
    r2 = api.s.post(BASE + "/api/hardware/motor/move", json={"axis": "X", "value": 0.5, "feed_rate": 250, "unit": "mm"}, timeout=30)
    await asyncio.sleep(1.0)
    await pilot.wait(lambda t: t.get("status") == "Idle", 15)
    moved = pilot.pos()["X"] - p["X"]
    c.done(r.status_code == 200 and r2.status_code == 200 and abs(moved - 0.2) < 0.02,
           f"{r.status_code}; jog +0,5 mm menghasilkan X berubah {moved:+.3f} mm")

    c = Case("Pengaturan CNC", "POST", "/api/hardware/cnc/soft-limits", "Pulihkan soft limit semula",
             "200; konfigurasi soft limit sama dengan sebelum uji")

    def num(k):
        v = cfg.get("softLimit_" + k, "")
        return float(v) if v not in ("", None) else None
    body = {"enabled": cfg.get("softLimitsEnabled") == "1", **{k: num(k) for k in ("x_min", "x_max", "y_min", "y_max", "z_min", "z_max")}}
    r = api.call(c, "POST", "/api/hardware/cnc/soft-limits", json=body)
    saved = api.get("/api/hardware/config").json()
    keys = ["softLimitsEnabled"] + ["softLimit_" + k for k in ("x_min", "x_max", "y_min", "y_max", "z_min", "z_max")]
    same = all(saved.get(k) == cfg.get(k) for k in keys)
    c.done(r.status_code == 200 and same, f"{r.status_code}; {'sama' if same else 'BERBEDA'} dengan semula")
    await pilot.goto(origin)


async def config_tests(api, cfg):
    c = Case("Konfigurasi", "PUT", "/api/hardware/config/ai", "Ubah ambang keyakinan AI ke 55%",
             "200; GET /config menampilkan confThreshold=55")
    r = api.call(c, "PUT", "/api/hardware/config/ai", json={"confThreshold": 55})
    c.done(r.status_code == 200 and api.get("/api/hardware/config").json().get("confThreshold") == "55",
           f"{r.status_code}; confThreshold={api.get('/api/hardware/config').json().get('confThreshold')}")

    c = Case("Konfigurasi", "POST", "/api/hardware/config/ai/default", "Kembalikan AI ke bawaan",
             "200; confThreshold dihapus dari konfigurasi (frontend memakai bawaan)")
    r = api.call(c, "POST", "/api/hardware/config/ai/default")
    c.done(r.status_code == 200 and "confThreshold" not in api.get("/api/hardware/config").json(), f"{r.status_code}")

    c = Case("Konfigurasi", "PUT", "/api/hardware/config/ai", f"Pulihkan ambang semula ({cfg.get('confThreshold')}%)",
             "200; confThreshold kembali ke nilai semula")
    r = api.call(c, "PUT", "/api/hardware/config/ai", json={"confThreshold": int(cfg.get("confThreshold", 40))})
    c.done(r.status_code == 200 and api.get("/api/hardware/config").json().get("confThreshold") == cfg.get("confThreshold"),
           f"{r.status_code}; confThreshold={api.get('/api/hardware/config').json().get('confThreshold')}")

    c = Case("Konfigurasi", "PUT", "/api/hardware/config/autogather", "Simpan default Auto Gather 3×3, langkah 0,5 mm",
             "200; GET /config menampilkan ag_columns=3, ag_rows=3, ag_step_x=0.5")
    r = api.call(c, "PUT", "/api/hardware/config/autogather", json={"columns": 3, "rows": 3, "step_x": 0.5})
    g = api.get("/api/hardware/config").json()
    c.done(r.status_code == 200 and (g.get("ag_columns"), g.get("ag_rows"), g.get("ag_step_x")) == ("3", "3", "0.5"),
           f"{r.status_code}; ag_columns={g.get('ag_columns')}, ag_rows={g.get('ag_rows')}, ag_step_x={g.get('ag_step_x')}")

    c = Case("Konfigurasi", "PUT", "/api/hardware/config/autogather", "Pulihkan default Auto Gather semula",
             "200; semua kunci ag_* sama dengan sebelum uji")
    body = {"columns": int(cfg["ag_columns"]), "rows": int(cfg["ag_rows"]), "step_x": float(cfg["ag_step_x"]),
            "step_y": float(cfg["ag_step_y"]), "z_step": float(cfg["ag_z_step"]), "delay_ms": int(cfg["ag_delay_ms"]),
            "unit": cfg["ag_unit"], "model": cfg["ag_model"], "auto_stitch": cfg["ag_auto_stitch"] == "1"}
    r = api.call(c, "PUT", "/api/hardware/config/autogather", json=body)
    g = api.get("/api/hardware/config").json()
    diff = {k: (cfg[k], g.get(k)) for k in cfg if k.startswith("ag_") and g.get(k) != cfg[k]}
    c.done(r.status_code == 200 and not diff, f"{r.status_code}; {'sama' if not diff else 'beda ' + str(diff)}")


# ───────────────────────────── Room / sesi ─────────────────────────────

async def room_tests(api, pilot, state):
    name = f"fungsional_{uuid.uuid4().hex[:6]}"
    pw = "UjiFungsional123!"
    requests.post(f"{BASE}/api/auth/register", json={"username": name, "password": pw}, timeout=30)
    tok = requests.post(f"{BASE}/api/auth/login", json={"username": name, "password": pw}, timeout=30).json()["access_token"]
    ops = api.get("/api/auth/operators").json()
    state["op_id"] = next((o["id"] for o in ops if o.get("username") == name), None)
    url = BASE.replace("https://", "wss://") + f"/api/hardware/client/ws?token={tok}"
    ws = await websockets.connect(url, max_size=None)
    state["op_ws"] = ws
    cid = None
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and cid is None:
        await asyncio.sleep(0.3)
        room = pilot.room or {}
        for s in room.get("spectators", []) + room.get("queue", []):
            if s.get("username") == name:
                cid = s.get("cid")

    c = Case("Manajemen sesi", "POST", "/api/hardware/room/admin_action", "Admin memindahkan operator uji ke antrean (MAKE_QUEUE)",
             "200 SUCCESS; operator uji muncul di daftar antrean")
    r = api.call(c, "POST", "/api/hardware/room/admin_action", json={"cid": cid or "tidak-ada", "action": "MAKE_QUEUE"})
    inq = False
    for _ in range(50):
        inq = any(q.get("username") == name for q in (pilot.room or {}).get("queue", []))
        if inq:
            break
        await asyncio.sleep(0.2)
    c.done(r.status_code == 200 and inq, f"{r.status_code}; operator {'ada' if inq else 'TIDAK ada'} di antrean")

    c = Case("Manajemen sesi", "POST", "/api/hardware/room/admin_action", "Admin mengeluarkan operator uji (KICK)",
             "200; koneksi operator ditutup server dengan pesan KICKED_BY_ADMIN")
    r = api.call(c, "POST", "/api/hardware/room/admin_action", json={"cid": cid or "tidak-ada", "action": "KICK"})
    kicked, closed = False, False
    try:
        while True:
            m = await asyncio.wait_for(ws.recv(), 5)
            if isinstance(m, str) and "KICKED_BY_ADMIN" in m:
                kicked = True
    except websockets.ConnectionClosed:
        closed = True
    except asyncio.TimeoutError:
        pass
    c.done(r.status_code == 200 and kicked and closed, f"{r.status_code}; pesan kick {'diterima' if kicked else 'tidak'}, koneksi {'ditutup' if closed else 'masih terbuka'}")

    c = Case("Manajemen sesi", "POST", "/api/hardware/room/admin_action", "Aksi untuk koneksi yang sudah tidak ada",
             "404")
    r = api.call(c, "POST", "/api/hardware/room/admin_action", json={"cid": cid or "tidak-ada", "action": "KICK"})
    c.done(r.status_code == 404, f"{r.status_code}")


# ───────────────────────────── Grid scan ─────────────────────────────

async def wait_scan(api, timeout=120, cancel_after=None):
    deadline = time.monotonic() + timeout
    cancelled_sent = False
    while time.monotonic() < deadline:
        st = api.get("/api/hardware/scan/status").json()
        if cancel_after is not None and not cancelled_sent and st["index"] >= cancel_after:
            return st
        if not st["running"]:
            return st
        await asyncio.sleep(0.5)
    return api.get("/api/hardware/scan/status").json()


async def scan_tests(api, pilot, origin, state):
    c = Case("Grid scan", "POST", "/api/hardware/scan/grid", "Grid 2×2, langkah 0,4 mm, jeda 300 ms dari posisi sekarang",
             "200 STARTED; 4 tile tertangkap dari kamera, 0 gagal; motor kembali ke posisi awal grid")
    t0 = time.monotonic()
    r = api.call(c, "POST", "/api/hardware/scan/grid", json={"columns": 2, "rows": 2, "step_x": 0.4, "step_y": 0.4,
                                                            "delay_ms": 300, "unit": "mm", "start_x": 0, "start_y": 0})
    body = r.json()
    state["sessions"].append(body.get("session"))
    st = await wait_scan(api)
    dur = time.monotonic() - t0
    state["scan_images"] = st.get("images", [])
    c.done(r.status_code == 200 and st.get("captured") == 4 and st.get("failed") == 0 and not st.get("error"),
           f"{r.status_code}; {st.get('captured')} tertangkap, {st.get('failed')} gagal, {dur:.1f} detik; pemilik {st.get('owner')}")

    c = Case("Grid scan", "GET", "/api/hardware/scan/status", "Status setelah scan selesai",
             "200; running=false, index=total=4, daftar 4 gambar berkoordinat")
    r = api.call(c, "GET", "/api/hardware/scan/status")
    s = r.json()
    c.done(r.status_code == 200 and not s["running"] and s["index"] == s["total"] == 4 and len(s["images"]) == 4,
           f"{r.status_code}; running={s['running']}, index={s['index']}/{s['total']}")

    img = next((i for i in state["scan_images"] if i.get("filename")), None)
    if img:
        c = Case("Grid scan", "GET", f"/static/uploads/<tile>", "Unduh tile hasil scan", "200; JPEG yang bisa dibaca")
        t0 = time.perf_counter()
        rr = api.s.get(f"{BASE}/static/uploads/{img['filename']}", timeout=30)
        c.http(rr, t0)
        arr = cv2.imdecode(np.frombuffer(rr.content, np.uint8), cv2.IMREAD_COLOR) if rr.ok else None
        c.done(rr.ok and arr is not None, f"{rr.status_code}; {arr.shape[1]}×{arr.shape[0]} piksel" if arr is not None else f"{rr.status_code}")

        c = Case("Grid scan", "POST", "/api/hardware/scan/retake", f"Ambil ulang tile grid ({img['gridX']},{img['gridY']})",
                 "200 SUCCESS; berkas tile diganti dengan potret baru")
        r = api.call(c, "POST", "/api/hardware/scan/retake", json={
            "coord_x": img["coordX"], "coord_y": img["coordY"], "filename": img["filename"], "delay_ms": 300,
            "session": body.get("session"), "grid_x": img["gridX"], "grid_y": img["gridY"]}, timeout=90)
        rr2 = api.s.get(f"{BASE}/static/uploads/{img['filename']}", timeout=30)
        c.done(r.status_code == 200 and rr2.ok and rr2.content != rr.content,
               f"{r.status_code}; isi berkas {'berubah' if rr2.content != rr.content else 'SAMA'}")

    await pilot.goto(origin)
    c = Case("Grid scan", "POST", "/api/hardware/scan/cancel", "Mulai grid 3×3 lalu batalkan setelah 2 tile",
             "200 CANCELLING; scan berhenti sebelum 9 tile, status cancelled=true")
    r0 = api.s.post(BASE + "/api/hardware/scan/grid", json={"columns": 3, "rows": 3, "step_x": 0.3, "step_y": 0.3,
                                                            "delay_ms": 300, "unit": "mm", "start_x": 0, "start_y": 0}, timeout=30)
    state["sessions"].append(r0.json().get("session"))
    await wait_scan(api, 60, cancel_after=2)
    r = api.call(c, "POST", "/api/hardware/scan/cancel")
    st = await wait_scan(api, 60)
    c.done(r.status_code == 200 and r.json().get("status") == "CANCELLING" and st.get("cancelled") and st["index"] < 9,
           f"{r.status_code} {r.json().get('status')}; berhenti di {st['index']}/9 tile")

    c = Case("Grid scan", "POST", "/api/hardware/scan/cancel", "Batalkan saat tidak ada scan", "200 IDLE")
    r = api.call(c, "POST", "/api/hardware/scan/cancel")
    c.done(r.status_code == 200 and r.json().get("status") == "IDLE", f"{r.status_code} {r.json().get('status')}")
    await pilot.goto(origin)


# ───────────────────────────── Dataset ─────────────────────────────

async def dataset_tests(api, pilot, state, jpgs, mp4, etok):
    c = Case("Dataset", "POST", "/api/dataset/folders", "Buat folder uji", "201; folder muncul di daftar")
    name = f"Uji Fungsional {datetime.now():%H%M%S}"
    r = api.call(c, "POST", "/api/dataset/folders", json={"name": name, "object_type": "Uji", "date": f"{datetime.now():%Y-%m-%d}", "operator": "uji"})
    fid = r.json().get("id")
    state["folder"] = fid
    c.done(r.status_code == 201 and any(f["id"] == fid for f in api.get("/api/dataset/folders").json()), f"{r.status_code}; id {fid}")

    c = Case("Dataset", "POST", "/api/dataset/folders/{id}/files", "Unggah 2 JPG dan 1 MP4 dari browser (token pengguna)",
             "200; image_count bertambah 3")
    files = [("files", (os.path.basename(p), open(p, "rb"), "image/jpeg")) for p in jpgs]
    files.append(("files", ("uji_fungsional.mp4", open(mp4, "rb"), "video/mp4")))
    r = api.call(c, "POST", f"/api/dataset/folders/{fid}/files", files=files)
    c.done(r.status_code == 200 and r.json().get("current_image_count") == 3, f"{r.status_code}; {r.json()}")

    c = Case("Dataset", "POST", "/api/dataset/folders/{id}/files", "Unggah 1 JPG memakai token Edge (jalur sinkronisasi Jetson)",
             "200; image_count menjadi 4")
    t0 = time.perf_counter()
    rr = requests.post(f"{BASE}/api/dataset/folders/{fid}/files", headers={"X-Edge-Token": etok},
                       files=[("files", ("dari_edge.jpg", open(jpgs[0], "rb"), "image/jpeg"))], timeout=60)
    c.http(rr, t0)
    c.done(rr.status_code == 200 and rr.json().get("current_image_count") == 4, f"{rr.status_code}; {rr.json()}")

    tiles = [i["filename"] for i in state.get("scan_images", []) if i.get("filename")]
    c = Case("Dataset", "PUT", "/api/dataset/folders/{id}/add-images", f"Simpan {len(tiles)} tile hasil grid scan ke folder",
             f"200; image_count bertambah {len(tiles)}, berkas tile ada di folder")
    r = api.call(c, "PUT", f"/api/dataset/folders/{fid}/add-images", json={"count": len(tiles), "filenames": tiles})
    imgs = api.get(f"/api/dataset/folders/{fid}/images").json()
    names = [i if isinstance(i, str) else i.get("filename") or i.get("name") for i in (imgs if isinstance(imgs, list) else imgs.get("images", []))]
    copied = sum(1 for n in names if n and any(n.startswith(os.path.splitext(t)[0]) for t in tiles))
    c.done(r.status_code == 200 and copied == len(tiles), f"{r.status_code}; {copied}/{len(tiles)} tile tersalin, count {r.json().get('current_image_count')}")

    c = Case("Dataset", "GET", "/api/dataset/folders/{id}/images", "Daftar isi folder", "200; berisi JPG, MP4, dan tile")
    r = api.call(c, "GET", f"/api/dataset/folders/{fid}/images")
    c.done(r.status_code == 200 and len(names) >= 4 + len(tiles) - 0, f"{r.status_code}; {len(names)} berkas")
    state["folder_files"] = names

    c = Case("Dataset", "PUT", "/api/dataset/folders/{id}", "Ubah nama, jenis objek, operator", "200; data baru tersimpan")
    r = api.call(c, "PUT", f"/api/dataset/folders/{fid}", json={"name": name + " (ubah)", "object_type": "Uji2", "operator": "uji2"})
    f2 = next((f for f in api.get("/api/dataset/folders").json() if f["id"] == fid), {})
    c.done(r.status_code == 200 and f2.get("name") == name + " (ubah)" and f2.get("object_type") == "Uji2", f"{r.status_code}; nama {f2.get('name')!r}")

    c = Case("Dataset", "GET", "/api/dataset/folders/{id}/files/{file}/download", "Unduh satu JPG", "200; isi sama byte-per-byte dengan yang diunggah")
    r = api.call(c, "GET", f"/api/dataset/folders/{fid}/files/{os.path.basename(jpgs[0])}/download")
    c.done(r.status_code == 200 and r.content == open(jpgs[0], "rb").read(), f"{r.status_code}; {len(r.content)} byte, {'sama' if r.content == open(jpgs[0], 'rb').read() else 'BEDA'}")

    c = Case("Dataset", "GET", "/api/dataset/video/{id}/{file}", "Putar MP4 dengan header Range: bytes=0-1023 (token di ?token=)",
             "206 Partial Content, 1024 byte, Content-Range benar")
    t0 = time.perf_counter()
    rr = requests.get(f"{BASE}/api/dataset/video/{fid}/uji_fungsional.mp4?token={api.s.headers['Authorization'][7:]}",
                      headers={"Range": "bytes=0-1023"}, timeout=30)
    c.http(rr, t0)
    c.done(rr.status_code == 206 and len(rr.content) == 1024 and rr.headers.get("Content-Range", "").startswith("bytes 0-1023/"),
           f"{rr.status_code}; {len(rr.content)} byte, Content-Range {rr.headers.get('Content-Range')}")

    import zipfile
    for yolo in (False, True):
        q = "?format=yolo" if yolo else ""
        c = Case("Dataset", "GET", "/api/dataset/folders/{id}/download" + q, "Unduh folder sebagai zip" + (" format YOLO" if yolo else ""),
                 "200; zip valid berisi gambar folder")
        r = api.call(c, "GET", f"/api/dataset/folders/{fid}/download{q}", timeout=120)
        try:
            z = zipfile.ZipFile(io.BytesIO(r.content))
            n = len(z.namelist())
            good = z.testzip() is None
        except Exception:
            n, good = 0, False
        c.done(r.status_code == 200 and good and n > 0, f"{r.status_code}; zip {n} entri, {'valid' if good else 'TIDAK valid'}")

    for fmt, magic in (("WORD", b"PK"), ("EXCEL", b"PK"), ("PPT", b"PK")):
        c = Case("Laporan", "POST", f"/api/documentation/generate?format={fmt}", f"Buat laporan {fmt} dari folder uji",
                 "200; berkas Office valid (zip OOXML)")
        r = api.call(c, "POST", f"/api/documentation/generate?format={fmt}", json={"folder_id": fid, "author": "Uji fungsional"}, timeout=120)
        c.done(r.status_code == 200 and r.content[:2] == magic and len(r.content) > 5000, f"{r.status_code}; {len(r.content)} byte")

    c = Case("Sinkronisasi", "GET", "/api/dataset/vps/sync-index", "Indeks berkas VPS dengan token Edge", "200; folder uji tercantum beserta berkasnya")
    t0 = time.perf_counter()
    rr = requests.get(f"{BASE}/api/dataset/vps/sync-index", headers={"X-Edge-Token": etok}, timeout=60)
    c.http(rr, t0)
    c.done(rr.status_code == 200 and fid in rr.text, f"{rr.status_code}; folder uji {'ada' if fid in rr.text else 'TIDAK ada'} di indeks")

    target = os.path.basename(jpgs[1])
    c = Case("Dataset", "DELETE", "/api/dataset/folders/{id}/images", "Hapus satu JPG dari folder uji",
             "200; 1 gambar dihapus, berkas tidak bisa diunduh lagi (404)")
    r = api.call(c, "DELETE", f"/api/dataset/folders/{fid}/images", json={"filenames": [target]})
    gone = api.get(f"/api/dataset/folders/{fid}/files/{target}/download").status_code == 404
    c.done(r.status_code == 200 and gone, f"{r.status_code}; {r.json().get('message')}; unduh ulang {'404' if gone else 'MASIH ADA'}")


async def stitch_tests(api, pilot, state):
    c = Case("Stitching", "POST", "/api/hardware/stitch/place", "Unggah gambar dari perangkat ke sel (0,0)",
             "200; nama berkas mengikuti posisi grid")
    r = api.call(c, "POST", "/api/hardware/stitch/place", files={"file": ("tile.jpg", open(SAMPLE, "rb"), "image/jpeg")},
                 data={"grid_x": 0, "grid_y": 0, "session": "ujifungsional"})
    c.done(r.status_code == 200 and r.json().get("filename") == "IMG_UJIFUNGSIONAL_r0_c0.jpg", f"{r.status_code}; {r.json().get('filename')}")

    fid = state["folder"]
    c = Case("Stitching", "POST", "/api/hardware/stitch/place-from-dataset", "Ambil satu gambar folder uji ke sel (1,0)",
             "200; berkas disalin ke sel (1,0)")
    r = api.call(c, "POST", "/api/hardware/stitch/place-from-dataset",
                 json={"folder_id": fid, "image_name": "uji_fungsional_0.jpg", "grid_x": 1, "grid_y": 0, "session": "ujifungsional"})
    c.done(r.status_code == 200 and r.json().get("filename") == "IMG_UJIFUNGSIONAL_r0_c1.jpg", f"{r.status_code}; {r.json().get('filename')}")

    c = Case("Stitching", "POST", "/api/hardware/stitch/place-folder", f"Isi grid 3×3 dari folder dataset {STITCH_SOURCE} (hanya dibaca)",
             "200; 9 tile terpasang di grid")
    r = api.call(c, "POST", "/api/hardware/stitch/place-folder",
                 json={"folder_id": STITCH_SOURCE, "rows": 3, "columns": 3, "session": "ujistitch", "order": "serpentine"})
    pf = r.json()
    c.done(r.status_code == 200 and pf.get("count") == 9, f"{r.status_code}; {pf.get('count')} tile, dikenali dari nama: {pf.get('recognized_from_name')}")

    c = Case("Stitching", "POST", "/api/hardware/stitch", "Stitch 9 tile dengan model sp_lg_tensorrt di Jetson",
             "200 STARTED; status selesai (done=true) dan berkas mosaik bisa diunduh")
    tiles = [{"filename": t["filename"], "gridX": t["gridX"], "gridY": t["gridY"]} for t in pf.get("tiles", [])]
    t0 = time.monotonic()
    r = api.call(c, "POST", "/api/hardware/stitch", json={"images": [t["filename"] for t in tiles], "tiles": tiles,
                                                         "model": "sp_lg_tensorrt", "session": "ujistitch"})
    st = {}
    while time.monotonic() - t0 < 300:
        await asyncio.sleep(2)
        st = api.get("/api/hardware/stitch/status").json()
        if not st.get("running"):
            break
    dur = time.monotonic() - t0
    mosaic = api.s.get(f"{BASE}/static/uploads/{st.get('filename')}", timeout=60) if st.get("done") else None
    arr = cv2.imdecode(np.frombuffer(mosaic.content, np.uint8), cv2.IMREAD_COLOR) if mosaic is not None and mosaic.ok else None
    c.done(r.status_code == 200 and st.get("done") and arr is not None,
           f"{r.status_code}; {'selesai' if st.get('done') else 'gagal: ' + str(st.get('error'))} dalam {dur:.0f} detik"
           + (f", mosaik {arr.shape[1]}×{arr.shape[0]} piksel" if arr is not None else ""))

    c = Case("Stitching", "GET", "/api/hardware/stitch/status", "Status setelah stitching", "200; running=false, done=true, output_exists=true")
    r = api.call(c, "GET", "/api/hardware/stitch/status")
    s = r.json()
    c.done(r.status_code == 200 and not s.get("running") and s.get("done") and s.get("output_exists"), f"{r.status_code}; {dict((k, s.get(k)) for k in ('running', 'done', 'output_exists', 'phase'))}")


async def analysis_tests(api, jpgs):
    c = Case("Analisis citra", "POST", "/api/analysis/upload", "Unggah citra untuk dianalisis", "200; nama berkas analysis_*")
    r = api.call(c, "POST", "/api/analysis/upload", files={"file": ("sampel.jpg", open(SAMPLE, "rb"), "image/jpeg")})
    fn = r.json().get("filename", "")
    c.done(r.status_code == 200 and fn.startswith("analysis_"), f"{r.status_code}; {fn[:40]}")

    for tool in ("colony-count", "morphology", "adaptive-thresh", "contour", "sobel", "roi", "calibrate", "color-split"):
        c = Case("Analisis citra", "POST", f"/api/analysis/{tool}", f"Jalankan {tool} di Jetson lalu tunggu hasil",
                 "200 STARTED diproses Edge; status done=true dan gambar hasil bisa diunduh")
        params = {"x": 10, "y": 10, "w": 100, "h": 100} if tool == "roi" else {}
        r = api.call(c, "POST", f"/api/analysis/{tool}", json={"filename": fn, "current_src": "", "params": params})
        out = r.json().get("output")
        by = r.json().get("processed_by")
        t0 = time.monotonic()
        st = {}
        while out and time.monotonic() - t0 < 90:
            st = api.get(f"/api/analysis/status?output={out}").json()
            if st.get("done") or st.get("error"):
                break
            await asyncio.sleep(1)
        dur = time.monotonic() - t0
        got = st.get("done") and api.s.get(BASE + st.get("url", ""), timeout=30).ok
        extra = ""
        if tool in ("colony-count", "morphology"):
            extra = ", " + json.dumps({k: v for k, v in st.items() if k not in ("url", "done", "error")}, ensure_ascii=False)[:300]
        c.done(r.status_code == 200 and got and "edge" in str(by).lower(),
               f"{r.status_code}; diproses {by}; {'selesai' if st.get('done') else 'gagal: ' + str(st.get('error'))} dalam {dur:.1f} detik{extra}")


async def edge_restart_test(api, pilot):
    c = Case("Edge", "POST", "/api/hardware/edge/restart", "Restart layanan Edge di Jetson (os.execv)",
             "200; Edge terputus lalu tersambung lagi, telemetri kembali mengalir dalam 60 detik")
    pids_before = os.popen("pgrep -f 'python.*main.py'").read().split()
    last = pilot.tel_at
    r = api.call(c, "POST", "/api/hardware/edge/restart")
    t0 = time.monotonic()
    gap_seen = False
    back = False
    while time.monotonic() - t0 < 90:
        await asyncio.sleep(0.5)
        stats = api.get("/api/hardware/telemetry/stats").json()
        if not stats.get("edgeOnline"):
            gap_seen = True
        if gap_seen and stats.get("edgeOnline") and pilot.tel_at > time.monotonic() - 2:
            back = True
            break
    dur = time.monotonic() - t0
    pids_after = os.popen("pgrep -f 'python.*main.py'").read().split()
    c.done(r.status_code == 200 and gap_seen and back,
           f"{r.status_code}; Edge {'terputus lalu tersambung kembali' if back else 'tidak kembali'} dalam {dur:.1f} detik",
           f"PID main.py sebelum {pids_before}; sesudah {pids_after}")


async def cleanup(api, pilot, origin, cfg, state):
    print("\nMembersihkan dan memulihkan keadaan...", flush=True)
    try:
        if state.get("bus_off"):
            api.s.post(BASE + "/api/hardware/bus/toggle", json={"enabled": True}, timeout=30)
        st = api.get("/api/hardware/scan/status").json()
        if st.get("running"):
            api.s.post(BASE + "/api/hardware/scan/cancel", timeout=30)
            await wait_scan(api, 60)
    except Exception as e:
        print("pulihkan bus/scan gagal:", e)

    def case_once(label, fn):
        try:
            fn()
        except Exception as e:
            print(f"pulihkan {label} gagal: {e}")

    for sid in [s for s in state["sessions"] if s]:
        c = Case("Grid scan", "DELETE", "/api/hardware/scan/session/{id}", f"Hapus berkas kerja sesi uji {sid}",
                 "200; jumlah berkas terhapus sesuai tile sesi")
        r = api.call(c, "DELETE", f"/api/hardware/scan/session/{sid}")
        c.done(r.status_code == 200, f"{r.status_code}; {r.json().get('deleted')} berkas dihapus di VPS, Jetson diminta menghapus salinannya")

    if state.get("folder"):
        fid = state["folder"]
        c = Case("Dataset", "DELETE", "/api/dataset/folders/{id}", "Hapus folder uji", "200; folder tidak ada lagi di daftar")
        r = api.call(c, "DELETE", f"/api/dataset/folders/{fid}")
        gone = all(f["id"] != fid for f in api.get("/api/dataset/folders").json())
        c.done(r.status_code == 200 and gone, f"{r.status_code}; folder {'hilang dari daftar' if gone else 'MASIH ADA'}")

    if state.get("op_ws"):
        case_once("ws operator", lambda: None)
        try:
            await state["op_ws"].close()
        except Exception:
            pass
    if state.get("op_id"):
        case_once("akun uji", lambda: api.s.delete(f"{BASE}/api/auth/operators/{state['op_id']}", timeout=30))

    # Pastikan konfigurasi sama dengan semula.
    now = api.get("/api/hardware/config").json()
    diff = {k: (cfg.get(k), now.get(k)) for k in set(cfg) | set(now)
            if not k.startswith("lastlogin:") and cfg.get(k) != now.get(k)}
    c = Case("Pemulihan", "GET", "/api/hardware/config", "Bandingkan konfigurasi akhir dengan sebelum uji",
             "Semua kunci konfigurasi (selain catatan login terakhir) sama dengan semula")
    c.row["status_http"] = 200
    c.done(not diff, "sama dengan semula" if not diff else f"beda: {diff}")

    try:
        if pilot.tel is None or not await pilot.wait(lambda t: True, 30):
            print("telemetri belum kembali")
        ok = await pilot.goto(origin)
        p = pilot.pos()
        c = Case("Pemulihan", "WS", "MOVE_MOTOR", "Kembalikan motor ke titik awal uji",
                 f"Motor Idle di X{origin['X']:.3f} Y{origin['Y']:.3f} (±0,01 mm)")
        c.done(ok, f"X{p['X']:.3f} Y{p['Y']:.3f} Z{p['Z']:.3f}, status {pilot.tel.get('status')}")
    except Exception as e:
        print("kembali ke titik awal gagal:", e)
    try:
        await pilot.close()
    except Exception:
        pass


if __name__ == "__main__":
    asyncio.run(run())
