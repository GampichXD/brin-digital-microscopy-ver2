# Laporan Pengujian Sistem Mikroskop Digital — 2026-11-26

Seluruh pengujian (kecuali Lighthouse) dijalankan ulang pada hari ini di Jetson Orin Nano dengan CNC (GRBL lewat CH340, `/dev/ttyUSB0`) dan kamera IMX477 tersambung, terhadap situs live `https://e-eye.cloud` (build `2026-11-25-kamera-tanpa-batas-2`). Data mentah dan tabel lengkap: `Data_Pengujian_2026-11-26.xlsx` di folder yang sama.

## Ringkasan

| Kategori | Uji | Hasil | Status |
|---|---|---|---|
| 1. API dan QoS | Newman ke https://e-eye.cloud | 132 request, 286 assertion, 0 gagal; median 75 ms, maks 838 ms | Lulus |
| 1. API dan QoS | Uji fungsional endpoint (Jetson, CNC, kamera asli) | 68 lulus, 4 gagal, 1 tidak dijalankan; cakupan 57/58 endpoint REST fungsional | Lulus dengan catatan |
| 1. API dan QoS | QoS WebSocket (ws_qos, 600 s) | telemetri 15,00 Hz, jitter p50/p95 52,4/146,5 ms, video 14,74 FPS, putus 0× | Lulus |
| 2. White box | pytest backend + coverage | 235/235 lolos (unit 73, integrasi 83, keamanan 79); coverage 75% statement+branch | Lulus |
| 2. White box | Vitest frontend + coverage | 10/10 lolos; statement 62,4%, branch 42,1% (hooks dan utils) | Lulus |
| 2. White box | pytest unit Hardware (tanpa perangkat) | 80/80 lolos | Lulus |
| 2. White box | Kompleksitas siklomatik (radon) | rata-rata A (4,46) dari 205 blok | Informasi |
| 3. Black box | Tabel black box (Playwright + Newman + fungsional) | 113 skenario: 109 valid, 4 tidak valid | Lulus dengan catatan |
| 3. Black box | Playwright desktop (Chromium) | 28/28 lolos | Lulus |
| 3. Black box | Playwright HP (Pixel 7) | 26/28 lolos; yang gagal karena selektor tes khusus desktop | Lulus dengan catatan |
| 4. Performa | Lighthouse | Tidak dijalankan di sesi ini (dikerjakan manual dari Chrome) | Tidak dijalankan |
| 5. Keamanan | pytest keamanan, bandit, header, nmap | 79 tes keamanan lolos; bandit High 0 / Medium 0 / Low 22; header keamanan lengkap; port DB/Redis/backend filtered | Lulus |
| 6. Hardware | t02 latensi lokal Jetson→GRBL | p50 7,13 ms, p95 7,63 ms (n=100) | Lulus |
| 6. Hardware | t03 latensi perintah klien→Jetson (cloud) | end-to-end p50 67,1 ms, p95 132,5 ms; perintah hilang 0 | Lulus |
| 6. Hardware | t04 latensi video kamera→browser | 16,0 FPS; latensi p50 842 ms, p95 3.130 ms (9592 frame) | Informasi |
| 6. Hardware | t05 validasi ETA grid scan | MAPE 3,35% (3×3, 5×5, 10×10, 3 run) | Lulus |
| 6. Hardware | t06 rate limit | REST 1,70/s diterima dari 20/s, WS 3,64/s; ditolak 183 + 160 | Lulus |
| 6. Hardware | t07 watchdog (Wi-Fi diputus 20×) | 20/20 berhenti dan tanpa sisa gerak; feed hold p95 3.216 ms (batas 3.500 ms) | Lulus |
| 6. Hardware | Termal dan sumber daya Jetson | suhu CPU maks 55,7 °C, GPU 55,6 °C, RAM maks 59,0% | Lulus |
| 6. Hardware | t01b akurasi gerak dari citra, t05b settle | Tidak diulang: sampel tidak terpasang (citra polos). Data lama di qa/results/Data_Pengujian_Mikroskop_Digital.xlsx | Tidak dijalankan |

## 1. API dan QoS

**Newman**: 132 request, 286 assertion, 0 gagal. Waktu respons rata-rata 134 ms, median 75 ms, maks 838 ms. Rincian per kelompok: `newman_ringkas.md`.

**Cakupan per endpoint.** Setiap request Newman dan uji fungsional dipetakan ke pola route dari daftar 58 endpoint REST (`qa/postman/daftar_endpoint.tsv`). Fungsional berarti endpoint pernah dijalankan sampai berhasil (2xx/206) dan efeknya diperiksa.

| Kategori | Jumlah endpoint REST |
|---|---|
| fungsional | 57 |
| penolakan saja | 1 |

Newman saja menguji fungsional 31 endpoint. Endpoint yang menggerakkan CNC, mengubah konfigurasi, atau memulai scan/stitching diuji fungsional lewat `qa/fungsional/uji_fungsional_live.py` dengan Jetson asli; penghapus massal lewat `uji_fungsional_lokal.py`. `POST /api/hardware/motor/home` sengaja tidak dijalankan (homing dilarang).

**Uji fungsional**: 68 lulus, 4 gagal, 1 tidak dijalankan.

| Kelompok | Lulus | Gagal | Tidak dijalankan |
|---|---|---|---|
| Kendali motor | 4 | 3 | 1 |
| Fail-safe | 1 | 1 | 0 |
| Kamera | 5 | 0 | 0 |
| Pengaturan CNC | 5 | 0 | 0 |
| Konfigurasi | 5 | 0 | 0 |
| Manajemen sesi | 3 | 0 | 0 |
| Grid scan | 8 | 0 | 0 |
| Dataset | 12 | 0 | 0 |
| Laporan | 3 | 0 | 0 |
| Sinkronisasi | 1 | 0 | 0 |
| Stitching | 5 | 0 | 0 |
| Analisis citra | 9 | 0 | 0 |
| Edge | 1 | 0 | 0 |
| Pemulihan | 2 | 0 | 0 |
| Penyimpanan | 3 | 0 | 0 |
| Log | 1 | 0 | 0 |

Empat kegagalan semuanya akibat kompensasi backlash (lihat Temuan). Contoh hasil yang menunjukkan perangkat asli bekerja:

- `POST /api/hardware/cnc/soft-limits` — Aktifkan soft limit X maks = posisi + 0,2 mm, lalu jog X +0,5 mm: 200; jog +0,5 mm menghasilkan X berubah +0.200 mm
- `POST /api/hardware/cnc/soft-limits` — Pulihkan soft limit semula: 200; sama dengan semula
- `POST /api/hardware/scan/grid` — Grid 2×2, langkah 0,4 mm, jeda 300 ms dari posisi sekarang: 200; 4 tertangkap, 0 gagal, 7.4 detik; pemilik admin
- `POST /api/hardware/stitch` — Stitch 9 tile dengan model sp_lg_tensorrt di Jetson: 200; selesai dalam 41 detik, mosaik 1010×577 piksel
- `POST /api/analysis/colony-count` — Jalankan colony-count di Jetson lalu tunggu hasil: 200; diproses edge; selesai dalam 20.3 detik, {"colonies": 32, "area": {"unit": "px²", "length_unit": "px", "n": 32, "calibrated": false, "scale": null, "total"
- `POST /api/hardware/edge/restart` — Restart layanan Edge di Jetson (os.execv): 200; Edge terputus lalu tersambung kembali dalam 11.8 detik

**QoS WebSocket** (600 s): telemetri 15,00 Hz, jitter p50 52,4 ms / p95 146,5 ms, video 14,74 FPS, putus 0 kali. Klien uji berjalan di Jetson yang sama dengan kamera, sehingga Wi-Fi Jetson menanggung upload dan download video.

## 2. White box

- pytest backend: **235/235 lolos** (unit 73, integrasi 83, keamanan 79), 72,4 s.
- Coverage backend: **75%** (statement + branch; 2739 statement, 593 tidak tercakup, 800 branch).
- Vitest frontend: 10/10 lolos; statement 62,4%, branch 42,1%, fungsi 45,8%, baris 66,8% (hanya `src/hooks` dan `src/utils`).
- Unit test Hardware: 80/80 lolos (dijalankan dengan Python sistem karena venv `compvis` tidak memuat `pandas` yang dibutuhkan `analyze_hw.py`).
- Radon: rata-rata A (4,46) dari 205 blok; distribusi A 163, B 22, C 13, D 5, E 1, F 1.

Modul backend dengan coverage terendah:

| Modul | Line coverage | Branch coverage |
|---|---|---|
| `services/cv_service.py` | 48,8% | 38,2% |
| `services/cv_bus.py` | 58,3% | 0,0% |
| `hardware/motor_driver.py` | 63,4% | 50,0% |
| `hardware/camera_driver.py` | 70,6% | 0,0% |
| `routers/hardware.py` | 70,6% | 57,6% |
| `main.py` | 71,8% | 25,0% |

Bagian yang tidak tercakup sebagian besar adalah jalur yang hanya berjalan dengan Jetson dan GRBL tersambung (WebSocket Edge, scan, stitching) atau jalur cadangan saat Edge offline. Jalur-jalur itu diuji secara fungsional di bagian 1, tetapi tidak terhitung di coverage karena berjalan di server produksi.

## 3. Black box

113 skenario: 109 valid, 4 tidak valid. Terdiri dari 28 skenario antarmuka (Playwright), 13 skenario API (Newman), dan 72 skenario fungsional endpoint. Tabel lengkap (format: skenario, langkah/input, hasil yang diharapkan, hasil pengujian, kesimpulan) ada di sheet `Blackbox`.

- Playwright desktop (Chromium): **28/28 lolos**, termasuk "Kelola Dataset" yang gagal pada run sebelumnya.
- Playwright HP (Pixel 7): 26/28 lolos. Yang gagal:
  - logout mengembalikan pengguna ke halaman autentikasi: selektor tes khusus desktop, perilaku aplikasi sesuai harapan.
  - stitching terkunci kalau grid scan tidak menghasilkan citra (Edge offline): selektor tes khusus desktop, perilaku aplikasi sesuai harapan.
- Playwright dijalankan terhadap backend dan frontend lokal (database sementara) dengan Edge offline; alur dengan perangkat asli diuji di uji fungsional.

## 4. Performa

Lighthouse tidak dijalankan di sesi ini (dikerjakan manual dari Chrome).

## 5. Keamanan

- pytest keamanan: 79 tes lolos (autentikasi, peran, path traversal, token Edge, validasi input).
- bandit: High 0, Medium 0, Low 22 (19× B110, 2× B105, 1× B112).
- Header `https://e-eye.cloud/`: strict-transport-security, x-content-type-options, x-frame-options, referrer-policy, permissions-policy; `content-security-policy` belum dipasang.
- `http://e-eye.cloud/` dialihkan ke HTTPS (301).
- nmap ke VPS: 22/tcp open; 80/tcp open; 443/tcp closed; 4040/tcp filtered; 5433/tcp filtered; 6380/tcp filtered; 8000/tcp filtered.
- OWASP ZAP baseline: tidak diulang hari ini; hasil terakhir 11 November: 0 FAIL, 63 PASS, 5 WARN.

## 6. Hardware

| Uji | Hasil |
|---|---|
| t02 latensi lokal Jetson→GRBL | p50 7,13 ms, p95 7,63 ms (n=100) |
| t03 latensi perintah klien→Jetson (cloud) | end-to-end p50 67,1 ms, p95 132,5 ms; perintah hilang 0 |
| t04 latensi video kamera→browser | 16,0 FPS; latensi p50 842 ms, p95 3.130 ms (9592 frame) |
| t05 validasi ETA grid scan | MAPE 3,35% (3×3, 5×5, 10×10, 3 run) |
| t06 rate limit | REST 1,70/s diterima dari 20/s, WS 3,64/s; ditolak 183 + 160 |
| t07 watchdog (Wi-Fi diputus 20×) | 20/20 berhenti dan tanpa sisa gerak; feed hold p95 3.216 ms (batas 3.500 ms) |
| Termal dan sumber daya Jetson | suhu CPU maks 55,7 °C, GPU 55,6 °C, RAM maks 59,0% |
| t01b akurasi gerak dari citra, t05b settle | Tidak diulang: sampel tidak terpasang (citra polos). Data lama di qa/results/Data_Pengujian_Mikroskop_Digital.xlsx |

Watchdog: 20/20 percobaan berhenti sebelum jog 3 mm selesai (bergerak 1,51–1,97 mm) dan jog 0,1 mm berikutnya terukur tepat 0,100 mm, artinya sisa gerak lama tidak dilanjutkan. Kriteria lulus p95 ≤ WATCHDOG_TIMEOUT + 500 ms = 3.500 ms terpenuhi.

Grafik: `../../../Hardware/test_results_2026-11-26/figures/` (D2–D7). Data mentah: `../../../Hardware/test_logs_2026-11-26/`.

## Temuan dan batasan

- **Kompensasi backlash dan koordinat.** Jog yang berbalik arah tercatat 0,55 mm untuk perintah 0,5 mm (4 baris uji fungsional). Kompensasi backlash 0,05 mm di Hardware/Devices/motor.py ikut terhitung di koordinat GRBL, sehingga koordinat di web bergeser 0,05 mm per pembalikan arah. *Tindak lanjut:* Putuskan apakah koordinat yang ditampilkan perlu dikoreksi (mis. G92) atau cukup dijelaskan di laporan.
- **Backlash setelah Jetson menyala.** Setelah reboot, main.py memakai backlash 0 walaupun database server berisi 0,05; nilai baru terkirim ketika pengaturan CNC diterapkan lagi. Run 2 (jog tepat 0,500 mm) dan run 3 (0,550 mm) berbeda karena ini. *Tindak lanjut:* Kirim pengaturan CNC dari database ke Jetson setiap Jetson tersambung.
- **Soft limit tersimpan janggal.** Database berisi softLimit_x_min = x_max = -100 dan y_min = y_max = 100 (nonaktif). Bila diaktifkan, gerak X dipaksa ke -100. *Tindak lanjut:* Perbaiki nilainya di Admin Control sebelum soft limit diaktifkan.
- **CNC tidak terdeteksi sebelum reboot.** Pukul 09:37–10:41 /dev/ttyUSB0 tidak ada dan lsusb tidak menampilkan CH340; setelah Jetson reboot, CNC terbaca normal. *Tindak lanjut:* Catat sebagai kejadian; bila berulang, periksa kabel/port USB.
- **Playwright di HP.** 2 dari 28 tes gagal di viewport Pixel 7 karena selektor tes khusus desktop (tombol logout ada di menu hamburger; label tombol STITCHING lebih pendek). Perilaku aplikasi sesuai (dicek dari tangkapan layar). *Tindak lanjut:* Buat selektor tes yang juga cocok untuk tampilan HP.
- **Uji yang tidak dijalankan.** Homing (dilarang selama uji), Lighthouse (manual), t01b dan t05b (sampel tidak terpasang). *Tindak lanjut:* Jalankan t01b/t05b saat sampel terpasang; Lighthouse dari Chrome.
- **Uji penghapus massal.** purge-all, purge-cache, DELETE /api/logs, dan storage/export diuji di backend lokal (SQLite sementara) agar data produksi tidak hilang. *Tindak lanjut:* Tulis batasan ini di laporan.

## Berkas

| Berkas | Isi |
|---|---|
| `Data_Pengujian_2026-11-26.xlsx` | Semua tabel di atas, per sheet |
| `pytest_backend.xml`, `coverage_backend/` | Hasil dan coverage backend |
| `playwright-report-desktop/`, `playwright-report-mobile/` | Laporan HTML Playwright |
| `newman.json`, `newman_ringkas.md` | Hasil Newman |
| `fungsional_live.json`, `fungsional_lokal.json`, `cakupan_endpoint.json` | Uji fungsional dan cakupan endpoint |
| `fungsional_live_cnc_offline.*`, `fungsional_live_run2_terhenti.*` | Run sebelumnya (CNC belum terdeteksi; skrip terhenti) sebagai arsip |
| `ws_qos.csv`, `t0x.txt` | QoS WebSocket dan keluaran uji hardware |
| `bandit.txt`, `radon_cc.txt`, `security_headers.txt`, `nmap.txt` | Analisis statis dan keamanan |
