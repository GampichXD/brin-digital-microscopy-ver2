#!/usr/bin/env python3
"""Uji fungsional endpoint penghapus massal di backend LOKAL (bukan situs live).

    python3 qa/fungsional/uji_fungsional_lokal.py

purge-all, purge-cache, DELETE /api/logs, dan storage/export mengubah atau membaca SELURUH data,
jadi tidak dijalankan ke e-eye.cloud. Skrip ini menjalankan backend yang sama (uvicorn) di folder
sementara dengan database SQLite baru, tanpa REDIS_URL (broker di memori, tidak tersambung ke
Jetson atau VPS), mengisi data contoh, menjalankan endpoint, lalu memeriksa efeknya di disk dan
di database. Folder sementara dihapus di akhir.
Keluaran: qa/hasil_<tanggal>/fungsional_lokal.json
"""
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.abspath(os.path.join(HERE, "..", "..", "backend"))
PY = os.path.join(BACKEND, "venv", "bin", "python")
OUT_DIR = os.path.join(HERE, "..", f"hasil_{datetime.now():%Y-%m-%d}")
SAMPLE = os.path.join(HERE, "..", "postman", "sample_tile.jpg")
RESULTS = []


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def record(group, method, path, scenario, expected, resp, t0, ok, result):
    RESULTS.append({"no": len(RESULTS) + 1, "kelompok": group, "metode": method, "endpoint": path,
                    "skenario": scenario, "harapan": expected, "hasil": result,
                    "status_http": resp.status_code if resp is not None else None,
                    "waktu_ms": round((time.perf_counter() - t0) * 1000, 1), "lulus": bool(ok),
                    "catatan": "Backend lokal (SQLite sementara, Redis tiruan), bukan situs live"})
    print(f"[{'LULUS' if ok else 'GAGAL'}] {method} {path}: {result}", flush=True)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    work = tempfile.mkdtemp(prefix="uji_lokal_")
    os.makedirs(os.path.join(work, "static", "datasets"))
    os.makedirs(os.path.join(work, "static", "uploads"))
    env = {k: v for k, v in os.environ.items() if k != "REDIS_URL"}
    env.update({"ENV": "test", "DATABASE_URL": f"sqlite:///{work}/lokal.db",
                "JWT_SECRET_KEY": "kunci-khusus-uji-lokal-bukan-produksi-0123456789",
                "EDGE_DEVICE_TOKEN": "token-edge-uji-lokal", "PYTHONPATH": BACKEND,
                "ADMIN_PASSWORD": "AdminLokal123!"})
    subprocess.run([PY, os.path.join(BACKEND, "create_admin.py"), "admin_lokal"], cwd=work, env=env, check=True)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    log = open(os.path.join(work, "uvicorn.log"), "w")
    srv = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                           cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(60):
            try:
                if requests.get(base + "/api/version", timeout=1).ok:
                    break
            except requests.RequestException:
                time.sleep(0.5)
        tok = requests.post(base + "/api/auth/login", json={"username": "admin_lokal", "password": "AdminLokal123!"}, timeout=10).json()["access_token"]
        s = requests.Session()
        s.headers["Authorization"] = f"Bearer {tok}"
        ds = os.path.join(work, "static", "datasets")
        up = os.path.join(work, "static", "uploads")

        # Data contoh: 2 folder x 3 gambar, 1 berkas cache upload, 1 berkas _temp_, 5 log.
        folders = []
        for i in range(2):
            fid = s.post(base + "/api/dataset/folders", json={"name": f"Lokal {i}", "object_type": "Uji", "date": "2026-11-26", "operator": "uji"}).json()["id"]
            files = [("files", (f"g{j}.jpg", open(SAMPLE, "rb"), "image/jpeg")) for j in range(3)]
            s.post(base + f"/api/dataset/folders/{fid}/files", files=files).raise_for_status()
            folders.append(fid)
        shutil.copy(SAMPLE, os.path.join(up, "IMG_cache_r0_c0.jpg"))
        shutil.copy(SAMPLE, os.path.join(ds, folders[0], "_temp_sisa.jpg"))
        for i in range(5):
            s.post(base + "/api/logs", json={"action": f"uji {i}", "details": "uji lokal", "operator": "admin_lokal", "level": "INFO"})

        t0 = time.perf_counter()
        r = s.get(base + "/api/dataset/storage/export", timeout=120)
        names = zipfile.ZipFile(io.BytesIO(r.content)).namelist() if r.ok else []
        imgs = [n for n in names if n.endswith("g0.jpg") or n.endswith("g1.jpg") or n.endswith("g2.jpg")]
        record("Penyimpanan", "GET", "/api/dataset/storage/export", "Unduh cadangan seluruh dataset (2 folder × 3 gambar)",
               "200; zip berisi 6 gambar dari 2 folder, zip sementara di server dihapus setelah terkirim", r, t0,
               r.ok and len(imgs) == 6 and not os.path.exists(os.path.join(ds, "all_datasets_export.zip")),
               f"{r.status_code}; zip {len(names)} entri ({len(imgs)} gambar), zip sementara {'terhapus' if not os.path.exists(os.path.join(ds, 'all_datasets_export.zip')) else 'MASIH ADA'}")

        t0 = time.perf_counter()
        r = s.delete(base + "/api/dataset/storage/purge-cache")
        cache_gone = not os.path.exists(os.path.join(up, "IMG_cache_r0_c0.jpg")) and not os.path.exists(os.path.join(ds, folders[0], "_temp_sisa.jpg"))
        data_kept = all(len([f for f in os.listdir(os.path.join(ds, fid)) if f.endswith(".jpg")]) == 3 for fid in folders)
        n_folders = len(s.get(base + "/api/dataset/folders").json())
        record("Penyimpanan", "DELETE", "/api/dataset/storage/purge-cache", "Bersihkan cache (upload dan _temp_)",
               "200; berkas cache dan _temp_ hilang, 6 gambar dataset dan 2 folder tetap ada", r, t0,
               r.ok and cache_gone and data_kept and n_folders == 2,
               f"{r.status_code}; cache {'hilang' if cache_gone else 'MASIH ADA'}, dataset {'utuh' if data_kept else 'BERUBAH'}, {n_folders} folder")

        n_logs = len(s.get(base + "/api/logs").json())
        t0 = time.perf_counter()
        r = s.delete(base + "/api/logs")
        after = s.get(base + "/api/logs").json()
        record("Log", "DELETE", "/api/logs", f"Hapus seluruh log ({n_logs} entri)", "200; GET /api/logs kosong", r, t0,
               r.ok and len(after) == 0 and n_logs >= 5, f"{r.status_code}; {r.json().get('message')}; sisa {len(after)} log")

        n_users = None
        t0 = time.perf_counter()
        r = s.delete(base + "/api/dataset/storage/purge-all")
        left_dirs = os.listdir(ds)
        left_rows = s.get(base + "/api/dataset/folders").json()
        still_login = requests.post(base + "/api/auth/login", json={"username": "admin_lokal", "password": "AdminLokal123!"}, timeout=10).ok
        record("Penyimpanan", "DELETE", "/api/dataset/storage/purge-all", "Hapus seluruh dataset",
               "200; folder dataset di disk dan daftar folder di database kosong; akun tetap bisa login", r, t0,
               r.ok and not left_dirs and not left_rows and still_login,
               f"{r.status_code}; {len(left_dirs)} folder di disk, {len(left_rows)} di database, login admin {'masih bisa' if still_login else 'GAGAL'}")
    finally:
        srv.terminate()
        srv.wait(10)
        log.close()
        shutil.rmtree(work, ignore_errors=True)
        with open(os.path.join(OUT_DIR, "fungsional_lokal.json"), "w") as f:
            json.dump({"waktu": datetime.now().isoformat(timespec="seconds"), "base": "backend lokal", "hasil": RESULTS}, f, indent=1, ensure_ascii=False)
        print(f"Selesai: {sum(r['lulus'] for r in RESULTS)}/{len(RESULTS)} lulus")


if __name__ == "__main__":
    main()
