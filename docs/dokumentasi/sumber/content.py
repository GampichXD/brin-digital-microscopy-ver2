"""Isi dokumentasi teknis sebagai daftar blok, ditulis ke doc.json untuk dirender docx-js."""
import csv
import json
import os

from desc import DESC, GROUPS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/home/brin-microscope/Documents/Tugas-Akhir"
B = []


def h1(t): B.append({"t": "h1", "text": t})
def h2(t): B.append({"t": "h2", "text": t})
def h3(t): B.append({"t": "h3", "text": t})
def p(t): B.append({"t": "p", "text": t})
def note(t): B.append({"t": "note", "text": t})
def bl(items): B.append({"t": "bullets", "items": items})
def nl(items): B.append({"t": "num", "items": items})
def eq(t, n=None): B.append({"t": "eq", "text": t, "n": n})
def code(lines): B.append({"t": "code", "lines": lines if isinstance(lines, list) else lines.strip("\n").split("\n")})
def img(name, w=600, cap=None): B.append({"t": "img", "path": os.path.join(HERE, "fig", name), "w": w, "cap": cap})
def tbl(cols, rows, widths=None, small=False): B.append({"t": "table", "cols": cols, "rows": rows, "widths": widths, "small": small})
def pb(): B.append({"t": "pb"})


# ═════════════════════════════ 1. PENDAHULUAN ═════════════════════════════
h1("1. Pendahuluan")
p("Dokumen ini menjelaskan sistem **Mikroskop Digital Jarak Jauh** (Smart Digital Microscope) secara menyeluruh: tujuan, perangkat keras, proses bisnis, rumus, landasan keilmuan, dokumentasi setiap berkas kode, dan cara menguji sistem secara mandiri. Sistem ini memungkinkan peneliti mengamati sampel mikrobiologi (misalnya koloni E. coli pada cawan petri) dari jarak jauh melalui peramban, menggerakkan meja sampel dengan CNC, mengambil citra secara otomatis dalam pola grid, menggabungkannya menjadi satu mosaik, lalu menghitung dan mengukur koloni dengan kecerdasan buatan.")
p("Sistem terdiri atas dua repositori:")
bl(["**Software** (github.com/GampichXD/brin-digital-microscopy-ver2): backend FastAPI, frontend React, konfigurasi Docker di VPS (https://e-eye.cloud), serta skrip pengujian.",
    "**Hardware** (github.com/GampichXD/brin-edgedevice-microscopy-ver2): program perangkat tepi di NVIDIA Jetson Orin Nano yang mengendalikan kamera, CNC (GRBL), dan menjalankan pengolahan citra."])
p("Versi yang didokumentasikan: build backend `2026-12-01-penonton-image-gathering` (commit Software `ac0d521`, Hardware `2799a2a`). Bagian bertanda **[ISI]** adalah data perangkat keras yang tidak tercatat di kode dan perlu dilengkapi oleh penyusun.")
h2("1.1 Cara membaca dokumen")
tbl(["Bab", "Isi", "Untuk siapa"], [
    ["2", "Tujuan dan capaian terukur", "Pembimbing, penguji"],
    ["3", "Arsitektur dan teknologi", "Semua pembaca"],
    ["4", "Perangkat keras dan tabel pembanding datasheet", "Bab perancangan perangkat keras"],
    ["5", "Proses bisnis (narasi dan diagram alir)", "Bab perancangan sistem"],
    ["6", "Rumus yang digunakan", "Bab landasan teori dan perancangan"],
    ["7", "Keilmuan dan referensi", "Bab tinjauan pustaka"],
    ["8", "Dokumentasi setiap berkas kode", "Pengembang, lampiran"],
    ["9", "Tutorial pengujian manual", "Penyusun saat menguji ulang"],
    ["10", "Ringkasan hasil pengujian terakhir", "Bab hasil dan pembahasan"],
    ["Lampiran", "Daftar endpoint, variabel lingkungan, konstanta", "Rujukan cepat"],
], [900, 5400, 3338])

# ═════════════════════════════ 2. TUJUAN ═════════════════════════════
h1("2. Tujuan dan Capaian Sistem")
p("Tujuan proyek ini adalah membangun mikroskop digital yang dapat dioperasikan dari jarak jauh secara aman, sekaligus mengotomatiskan pengambilan dan analisis citra mikroskopis. Secara rinci:")
nl([
    "**Akses jarak jauh**: mikroskop dapat dilihat dan dikendalikan dari peramban di mana pun melalui internet, tanpa perangkat lunak tambahan di sisi pengguna (termasuk dari HP).",
    "**Kendali gerak presisi**: meja sampel (sumbu X, Y) dan fokus (Z) digerakkan oleh CNC berbasis GRBL dengan langkah hingga orde 0,05 mm.",
    "**Akuisisi otomatis (auto gather)**: pengambilan citra pola grid serpentine dengan estimasi waktu yang akurat, peninjauan, pengambilan ulang tile gagal, dan penyimpanan ke dataset.",
    "**Citra medan luas (tile stitching)**: penggabungan ratusan tile menjadi satu mosaik cawan petri memakai SuperPoint + LightGlue yang dipercepat TensorRT di Jetson.",
    "**Analisis koloni otomatis**: penghitungan koloni dengan YOLO segmentasi (TensorRT INT8) beserta luas, diameter ekuivalen, keliling, dan sirkularitas dalam satuan fisik (mm²).",
    "**Kerja bersama yang tertib**: banyak pengguna dapat terhubung, tetapi hanya satu Pilot yang mengendalikan; lainnya menonton (Spectator) atau mengantre.",
    "**Keamanan dan keselamatan mekanik**: autentikasi JWT, pembagian peran Admin/Operator, token perangkat Edge, rate limit perintah, soft limit, bus fail-safe, dan watchdog yang menghentikan motor saat koneksi putus.",
    "**Pengelolaan data penelitian**: dataset tersinkron antara Jetson dan VPS, unduhan zip/format YOLO, log aktivitas, serta laporan otomatis Word/Excel/PowerPoint.",
])
h2("2.1 Capaian terukur (pengujian 26 November dan 1 Desember 2026)")
tbl(["Tujuan", "Indikator", "Hasil"], [
    ["Akses jarak jauh", "Uji black box antarmuka (Playwright desktop)", "29/29 skenario lolos"],
    ["Akses jarak jauh", "QoS WebSocket 600 s", "telemetri 15 Hz, jitter p50 52 ms, 14,7 FPS, 0 kali putus"],
    ["Kendali gerak", "Latensi perintah Jetson -> GRBL (t02)", "p50 7,1 ms, p95 7,6 ms"],
    ["Kendali gerak", "Latensi perintah klien -> Jetson via cloud (t03)", "p50 67 ms, p95 132 ms, 0 perintah hilang"],
    ["Akuisisi otomatis", "Akurasi estimasi waktu scan (t05)", "MAPE 3,35% (grid 3x3 s.d. 10x10)"],
    ["Citra medan luas", "Stitching 9 tile di Jetson (uji fungsional)", "selesai 41 s, mosaik 1010x577 px"],
    ["Analisis koloni", "Colony count di Jetson (uji fungsional)", "32 koloni terdeteksi dalam 20 s"],
    ["Keamanan", "Uji keamanan backend + bandit + nmap", "79 tes lolos; 0 temuan High/Medium; port DB/Redis/backend tertutup"],
    ["Keselamatan mekanik", "Watchdog (t07, Wi-Fi diputus 20 kali)", "20/20 berhenti, feed hold p95 3,22 s (batas 3,5 s), tanpa sisa gerak"],
    ["Keselamatan mekanik", "Rate limit (t06)", "REST 1,7 perintah/s, WS 3,6 perintah/s dari semburan 20/s"],
    ["Kualitas kode", "pytest backend + coverage", "236/236 lolos, coverage 75%"],
    ["Cakupan API", "Endpoint REST yang diuji fungsional", "57/58 (homing sengaja tidak dijalankan)"],
], [2100, 3800, 3738])

# ═════════════════════════════ 3. ARSITEKTUR ═════════════════════════════
h1("3. Arsitektur dan Teknologi")
img("arsitektur.png", 620, "Gambar 3.1 Arsitektur tiga lapis sistem")
p("Sistem memakai arsitektur tiga lapis. **Browser** hanya berkomunikasi dengan **VPS**; VPS menjadi perantara tunggal ke **Jetson**, sehingga Jetson tidak perlu membuka port ke internet. Jetson yang memulai koneksi WebSocket keluar ke VPS (cocok untuk jaringan kampus/kantor ber-NAT) dan mengautentikasi diri dengan token perangkat.")
p("Di dalam VPS, **Redis pub/sub** memisahkan arus data: perintah ke perangkat (hardware_commands), frame video (microscope_video_stream), telemetri (microscope_telemetry), dan progres scan/stitching (microscope_scan_progress). Setiap browser memiliki **outbox** sendiri yang mengirim semua pesan kontrol, tetapi hanya frame video terbaru, sehingga browser lambat tidak tertinggal.")
h2("3.1 Teknologi yang digunakan")
tbl(["Lapisan", "Teknologi", "Versi"], [
    ["Frontend", "React, TypeScript, Vite, Tailwind CSS, Axios, Recharts, PWA", "React 19.2, TypeScript 6.0, Vite 8.0, Tailwind 4.3"],
    ["Backend", "FastAPI, Uvicorn, Pydantic, SQLAlchemy, python-jose (JWT), passlib (bcrypt), psutil, OpenCV, python-docx, openpyxl, python-pptx", "FastAPI 0.111, Uvicorn 0.30, Pydantic 2.7, SQLAlchemy 2.0"],
    ["Data", "PostgreSQL, Redis", "PostgreSQL 16, Redis 7"],
    ["Infrastruktur", "Docker Compose, nginx, Cloudflare, GitHub Actions (self-hosted runner)", "-"],
    ["Edge (Jetson)", "Python 3.10, JetPack (L4T R36.4.7), GStreamer nvarguscamerasrc, pyserial, websockets", "JetPack 6.2.1"],
    ["AI / CV (Jetson)", "PyTorch, TensorRT, ONNX Runtime, Ultralytics YOLO, OpenCV, kornia, scikit-image", "PyTorch 2.5 (NVIDIA), TensorRT 10.3, Ultralytics 8.4, OpenCV 4.11"],
    ["Firmware CNC", "GRBL di Arduino (CNC Shield)", "[ISI: versi GRBL, umumnya 1.1h]"],
    ["Pengujian", "pytest, pytest-cov, Vitest, Playwright, Postman/Newman, Lighthouse, OWASP ZAP, nmap, bandit, radon", "Playwright 1.62, Vitest 5.1"],
], [1500, 5000, 3138])
h2("3.2 Peran pengguna")
p("Ada dua lapis peran yang terpisah. **Peran akun** (disimpan di database dan token): Admin atau Operator. **Peran room** (ditentukan saat WebSocket tersambung): Pilot, Spectator (maksimal 2), atau Antrean.")
tbl(["Fungsi", "Pilot", "Spectator", "Antrean", "Admin"], [
    ["Login, ganti password sendiri", "Ya", "Ya", "Ya", "Ya"],
    ["Melihat video live", "Ya", "Ya (menonton)", "Tidak (terkunci)", "Ya"],
    ["D-pad, jog, unlock, rekam", "Ya", "Tidak", "Tidak", "Ya"],
    ["Shutter dan ISO kamera", "Ya", "Tidak", "Tidak", "Ya"],
    ["Default kamera, setelan CNC, soft limit", "Tidak", "Tidak", "Tidak", "Ya"],
    ["Auto gather, manual capture, stitching, retake", "Ya", "Tidak (409)", "Tidak (409)", "Ya"],
    ["Membatalkan scan", "Ya", "Tidak (403)", "Tidak (403)", "Ya"],
    ["Pindah tab saat scan berjalan", "Ya", "Ya (kartu penonton)", "Ya (kartu penonton)", "Ya"],
    ["Dataset, Image Analysis, laporan, log", "Ya", "Ya", "Ya", "Ya"],
    ["Admin Control (akun, room, purge, restart Edge, set posisi)", "Tidak", "Tidak", "Tidak", "Ya"],
], [3638, 1250, 1750, 1750, 1250])

# ═════════════════════════════ 4. HARDWARE ═════════════════════════════
h1("4. Perangkat Keras")
p("Tabel 4.1 merangkum komponen yang dipakai. Spesifikasi komputer tepi, sistem operasi, kamera, dan antarmuka dibaca langsung dari sistem Jetson; komponen mekanik dan optik belum tercatat di kode sehingga ditandai **[ISI]**.")
h2("4.1 Daftar komponen")
tbl(["Komponen", "Model / tipe", "Fungsi", "Spesifikasi kunci"], [
    ["Komputer tepi", "NVIDIA Jetson Orin Nano Developer Kit (Super), 8 GB", "Menjalankan main.py: kendali CNC, kamera, YOLO, stitching, sinkronisasi", "CPU 6-core Arm Cortex-A78AE 1,73 GHz; GPU Ampere 1024 CUDA core + 32 Tensor Core; RAM 8 GB LPDDR5 (terbaca 7,4 GiB); JetPack 6.2.1 / L4T R36.4.7; kernel 5.15.148-tegra"],
    ["Penyimpanan Jetson", "microSD 64 GB", "Sistem operasi, model, dataset lokal", "Terpakai 52 GB dari 57 GB (94%). Disarankan SSD NVMe M.2 untuk dataset besar"],
    ["Kamera", "Sony IMX477 (modul tipe Raspberry Pi HQ Camera) via MIPI CSI-2", "Citra mikroskop, video live, capture tile", "12,3 MP, piksel 1,55 µm, sensor 1/2,3 inci; mode dipakai 1920x1080 @30 fps, diskalakan ke 1280x720 JPEG; [ISI: dudukan C/CS-mount dan adaptor]"],
    ["Optik", "[ISI: objektif/lensa, perbesaran, NA]", "Membentuk bayangan sampel ke sensor", "Skala terkalibrasi 7,0 µm/piksel pada tile 900x506 px (bidang pandang 6,3 x 3,54 mm)"],
    ["Sumber cahaya", "[ISI: LED ring / backlight, daya]", "Penerangan sampel", "[ISI]"],
    ["Pengendali gerak", "Arduino (USB-serial CH340, VID:PID 1a86:7523) + CNC Shield", "Menjalankan firmware GRBL, menerjemahkan G-code menjadi pulsa step", "Serial 115200 baud; [ISI: Arduino Uno/Nano, versi CNC Shield]"],
    ["Firmware", "GRBL [ISI: versi]", "Interpolasi gerak, akselerasi, feed hold, status real-time", "Setelan $100/$101/$102 (step/mm), $110-$112 (laju maks), $120-$122 (akselerasi); $102 diharapkan = 1"],
    ["Driver stepper", "[ISI: A4988 / DRV8825 / TMC2209]", "Menggerakkan kumparan motor stepper", "[ISI: arus, microstepping]"],
    ["Motor stepper", "[ISI: NEMA 17 / jumlah 3]", "Penggerak sumbu X, Y, Z", "[ISI: torsi, sudut langkah 1,8°]"],
    ["Mekanik", "[ISI: rangka CNC, ulir/lead screw, rel]", "Meja sampel XY dan fokus Z", "[ISI: pitch ulir, rentang gerak]"],
    ["Catu daya", "[ISI]", "Daya motor dan Jetson", "[ISI: tegangan, arus]; Jetson dev kit 19 V"],
    ["Jaringan", "Realtek RTL8822CE (M.2 Key E) Wi-Fi 802.11ac + Bluetooth", "Koneksi Jetson ke internet/VPS", "2x2 MIMO; terhubung ke Wi-Fi lokal"],
    ["Server", "VPS (Docker) di balik Cloudflare, domain e-eye.cloud", "Backend, frontend, database, Redis", "[ISI: vCPU, RAM, penyimpanan VPS]"],
], [1500, 2350, 2550, 3238], small=True)
note("Nilai pembanding pada subbab berikut diringkas dari datasheet/laman resmi produsen (NVIDIA, Raspberry Pi, Sony, Allegro, Texas Instruments, Trinamic/ADI, Microchip). Periksa ulang angka sebelum dikutip di laporan akhir.")
h2("4.2 Pembanding komputer tepi")
tbl(["Parameter", "Jetson Orin Nano 8 GB (Super) - dipakai", "Jetson Nano 4 GB", "Jetson Orin NX 16 GB (Super)", "Raspberry Pi 5 8 GB"], [
    ["Kinerja AI", "67 TOPS (INT8, sparse)", "0,47 TFLOPS (FP16)", "157 TOPS (INT8, sparse)", "Tanpa akselerator (opsi AI HAT+ 13/26 TOPS)"],
    ["GPU", "Ampere 1024 core, 32 Tensor Core", "Maxwell 128 core", "Ampere 1024 core, 32 Tensor Core", "VideoCore VII"],
    ["CPU", "6x Cortex-A78AE 1,7 GHz", "4x Cortex-A57 1,43 GHz", "8x Cortex-A78AE 2,0 GHz", "4x Cortex-A76 2,4 GHz"],
    ["Memori", "8 GB LPDDR5, 102 GB/s", "4 GB LPDDR4, 25,6 GB/s", "16 GB LPDDR5, 102 GB/s", "8 GB LPDDR4X, ~17 GB/s"],
    ["Daya", "7-25 W", "5-10 W", "10-40 W", "~5-12 W"],
    ["Encoder video HW", "Tidak ada (encode lewat CPU)", "Ada (4K30)", "Ada (4K60)", "Tidak ada (H.264)"],
    ["TensorRT / CUDA", "Ya", "Ya (versi lama, JetPack 4)", "Ya", "Tidak"],
    ["Kamera CSI", "2 konektor CSI", "1-2 konektor CSI", "2 konektor CSI (carrier)", "2 konektor CSI/DSI"],
    ["Alasan dipilih", "Cukup untuk YOLO INT8 + SuperPoint/LightGlue TensorRT; dukungan JetPack 6 terbaru", "Terlalu lambat untuk LightGlue; sudah EOL", "Lebih cepat tetapi jauh lebih mahal", "Tanpa CUDA/TensorRT"],
], [1500, 2200, 1800, 2100, 2038], small=True)
h2("4.3 Pembanding sensor kamera")
tbl(["Parameter", "Sony IMX477 - dipakai", "Sony IMX219", "Sony IMX708", "Sony IMX296 (global shutter)"], [
    ["Resolusi", "12,3 MP (4056x3040)", "8 MP (3280x2464)", "11,9 MP (4608x2592)", "1,58 MP (1456x1088)"],
    ["Ukuran piksel", "1,55 µm", "1,12 µm", "1,4 µm", "3,45 µm"],
    ["Format optik", "1/2,3 inci", "1/4 inci", "1/2,43 inci", "1/2,9 inci"],
    ["Shutter", "Rolling", "Rolling", "Rolling (HDR, PDAF)", "Global"],
    ["Dudukan lensa (modul umum)", "C/CS-mount (dapat ganti optik)", "M12 / lensa tetap", "Lensa tetap autofokus", "C/CS-mount"],
    ["Dukungan Jetson", "Driver bawaan JetPack", "Driver bawaan JetPack", "Perlu driver pihak ketiga", "Perlu driver pihak ketiga"],
    ["Kecocokan untuk mikroskop", "Baik: piksel sedang, resolusi tinggi, optik dapat diganti", "Cukup: sensor kecil, optik terbatas", "Kurang: autofokus bawaan tidak berguna di jalur optik mikroskop", "Baik untuk gerak cepat, tetapi resolusi rendah"],
], [1700, 2050, 1800, 1950, 2138], small=True)
h2("4.4 Pembanding pengendali gerak (firmware CNC)")
tbl(["Parameter", "Arduino Uno + GRBL 1.1 - dipakai", "ESP32 + FluidNC", "STM32 (Cortex-M4) + grblHAL"], [
    ["Mikrokontroler", "ATmega328P 16 MHz, 8 bit", "ESP32 240 MHz dual-core", "STM32F4 ~100-168 MHz"],
    ["Memori", "32 KB flash, 2 KB SRAM", "4 MB flash, 520 KB SRAM", "512 KB-1 MB flash, 128 KB+ SRAM"],
    ["Jumlah sumbu", "3", "Hingga 6", "Hingga 6+"],
    ["Laju step maksimum", "~30 kHz", "~80+ kHz", "100+ kHz"],
    ["Antarmuka", "USB-serial", "USB, Wi-Fi, Bluetooth", "USB, Ethernet (tergantung papan)"],
    ["Kelebihan", "Murah, sangat banyak dokumentasi, protokol GRBL standar", "Konfigurasi YAML, nirkabel", "Cepat, fitur lengkap, kompatibel protokol GRBL"],
    ["Kekurangan", "Buffer kecil, 3 sumbu", "Ekosistem lebih baru", "Papan lebih mahal"],
], [1700, 2650, 2550, 2738], small=True)
h2("4.5 Pembanding driver motor stepper")
tbl(["Parameter", "A4988", "DRV8825", "TMC2209"], [
    ["Tegangan motor", "8-35 V", "8,2-45 V", "4,75-29 V"],
    ["Arus per fase", "maks. 2 A (±1 A tanpa pendingin)", "maks. 2,2 A (±1,5 A tanpa pendingin)", "2 A RMS (2,8 A puncak)"],
    ["Microstepping", "Hingga 1/16", "Hingga 1/32", "Hingga 1/256 (interpolasi)"],
    ["Kebisingan", "Tinggi", "Tinggi", "Sangat rendah (StealthChop)"],
    ["Kesesuaian untuk mikroskop", "Cukup", "Lebih halus", "Paling halus dan senyap, getaran lebih kecil"],
    ["Dipakai pada proyek", "[ISI]", "[ISI]", "[ISI]"],
], [2000, 2500, 2500, 2638], small=True)
h2("4.6 Pembanding motor stepper")
tbl(["Parameter", "NEMA 17", "NEMA 23"], [
    ["Ukuran muka", "42 x 42 mm", "57 x 57 mm"],
    ["Torsi tahan (umum)", "0,3-0,6 N·m", "0,5-3 N·m"],
    ["Sudut langkah", "1,8° (200 langkah/putaran)", "1,8°"],
    ["Kesesuaian", "Cukup untuk meja sampel ringan", "Untuk beban berat; berlebihan untuk mikroskop"],
    ["Dipakai pada proyek", "[ISI]", "[ISI]"],
], [2400, 3600, 3638], small=True)

# ═════════════════════════════ 5. PROSES BISNIS ═════════════════════════════
h1("5. Proses Bisnis")
p("Bab ini menjelaskan setiap proses dalam bentuk narasi dan diagram alir. Warna kotak menunjukkan pelaku: Pengguna (biru), Browser (hijau), VPS (jingga), Jetson (ungu), perangkat fisik (merah), Admin (hijau toska). Belah ketupat adalah titik keputusan; panah merah ke kanan adalah jalur bila syarat tidak terpenuhi.")
PROC = [
    ("p1_login", "5.1 Registrasi, login, dan pembagian kursi",
     ["Pengguna baru mendaftar sendiri dan selalu mendapat peran Operator; peran Admin hanya bisa diberikan Admin lain atau lewat skrip create_admin.py di server. Saat login, password dicocokkan dengan hash bcrypt dan server menerbitkan token JWT yang berisi nama pengguna dan perannya.",
      "Setelah login, browser membuka WebSocket dengan token tersebut. RoomManager di VPS menempatkan pengguna: Admin langsung mengambil kursi Pilot; pengguna lain menjadi Pilot bila kursi kosong, Spectator bila masih ada tempat (maksimal 2), atau masuk Antrean. Browser mengirim HEARTBEAT setiap 20 detik. Koneksi yang diam 90 detik dianggap hantu dan dihapus; Pilot yang tidak berinteraksi 10 menit diturunkan hanya bila ada orang lain yang menunggu. Bila HP tidur lalu tersambung kembali dalam 30 detik, pengguna mewarisi kursinya semula."]),
    ("p2_kendali", "5.2 Live stream dan kendali motor",
     ["Pilot menggerakkan meja dengan D-pad, joystick, atau mengisi koordinat target. Setiap perintah dikirim sebagai G-code jog relatif lewat WebSocket. Sebelum diteruskan, VPS memeriksa lima syarat: peran (Pilot atau Admin), bus hardware aktif, G-code termasuk pola yang diizinkan, jeda minimal 0,25 detik dari perintah sebelumnya, dan CNC tersambung. Perintah yang gagal dibalas COMMAND_REJECTED beserta alasannya.",
      "Di Jetson, perintah jog dipotong oleh soft limit bila melewati batas, ditambah kompensasi backlash saat arah berbalik, lalu dikirim ke GRBL sebagai urutan G91, G1, G90. Kamera terus mengalirkan frame JPEG, dan telemetri (posisi, status GRBL, suhu, RAM, setelan kamera) dikirim beberapa kali per detik. VPS meneruskannya ke semua browser melalui outbox per browser."]),
    ("p3_gather", "5.3 Auto gather (grid scan)",
     ["Pilot mengisi jumlah kolom dan baris, langkah X dan Y, serta jeda stabilisasi; antarmuka langsung menampilkan perkiraan waktu (subbab 6.3). Scan dimulai dari posisi motor saat ini dan berjalan serpentine (baris genap kiri ke kanan, baris ganjil kanan ke kiri) agar perpindahan antar-tile selalu pendek.",
      "Scan berjalan sebagai tugas latar belakang di VPS sehingga tidak terkena batas waktu proxy, berapa pun jumlah tile-nya. Untuk setiap tile, VPS menggerakkan motor, menunggu jeda, lalu meminta Jetson memotret. Tile yang tidak tiba dalam 6 detik ditandai gagal (tidak pernah diganti gambar palsu) dan dapat diambil ulang (Retake). Pengguna lain melihat kartu progres kecil dan tetap bisa berpindah tab. Setelah selesai, Pilot meninjau hasil, mengambil ulang tile yang gagal, lalu menyimpan ke folder dataset atau langsung melakukan stitching."]),
    ("p4_stitch", "5.4 Tile stitching",
     ["Stitching dijalankan di Jetson karena membutuhkan GPU. Selama proses, stream video dihentikan sementara agar CPU dan RAM tidak berebut. Pipeline utama (SP_LG.py) mengoreksi pencahayaan tiap tile, mencari pasangan tile bertetangga dari tata letak grid (overlap nominal 40%), mengekstraksi titik fitur SuperPoint, mencocokkannya dengan LightGlue, lalu menghitung pergeseran setiap pasangan sebagai median perpindahan titik-titik yang cocok.",
      "Karena meja hanya bergeser (tanpa rotasi atau perubahan skala), model transformasi cukup translasi 2 derajat kebebasan. Pasangan yang gagal (misalnya area kosong tanpa tekstur) memakai pergeseran nominal dari langkah CNC. Semua pergeseran disusun menjadi graf, dicari jalur ke tile acuan, lalu tile digabung dengan feather blending dan dipotong rapi. Mosaik disimpan bersama skala µm/piksel untuk perhitungan luas koloni."]),
    ("p5_analisis", "5.5 Analisis citra dan hitung koloni",
     ["Pengguna memilih citra dari perangkat, dataset, atau hasil stitching, lalu memilih alat. Penghitungan koloni memakai model YOLO segmentasi (bobot best_Seg_1280_int8, TensorRT INT8) di Jetson dengan ambang keyakinan yang diatur Admin. Untuk setiap koloni dihitung luas, diameter ekuivalen, keliling, dan sirkularitas, kemudian diringkas (rata-rata, median, persentil, histogram).",
      "Alat CV klasik (threshold adaptif, kontur, Sobel, morfologi, ROI, garis skala, pisah kanal) juga dijalankan di Jetson. Bila Jetson offline, alat klasik dijalankan di VPS sebagai cadangan. Prosesnya asinkron: server langsung membalas nama berkas hasil, lalu browser memeriksa status sampai selesai."]),
    ("p6_dataset", "5.6 Pengelolaan dataset dan sinkronisasi",
     ["Dataset disimpan per folder di VPS beserta metadata di PostgreSQL. Pengguna dapat membuat, mengganti nama, mengunggah, menghapus, memutar video (dengan dukungan Range), dan mengunduh zip, termasuk format YOLO (images/, labels/, data.yaml) untuk pelatihan model.",
      "Program vps_syncer di Jetson menyinkronkan dataset dua arah memakai token Edge: berkas lokal yang belum ada di server diunggah, berkas server yang belum ada di Jetson diunduh. Penghapusan di web diteruskan ke Jetson. Pengaman: indeks server yang kosong tidak pernah menghapus dataset lokal."]),
    ("p7_failsafe", "5.7 Fail-safe watchdog",
     ["VPS mengirim PING ke Jetson setiap detik. Bila Jetson tidak menerima pesan apa pun selama 3 detik (misalnya Wi-Fi putus saat motor bergerak), Jetson mengirim feed hold ke GRBL sehingga motor berhenti dengan perlambatan terkendali dan sisa gerakan dibuang. Gerakan tidak pernah dilanjutkan otomatis; perintah berikutnya melepas hold dengan soft reset sehingga motor hanya menjalankan perintah baru.",
      "Selain watchdog, Admin dapat mematikan bus hardware: semua perintah gerak ditolak dan stream dihentikan, misalnya saat mesin sedang diperbaiki."]),
    ("p8_admin", "5.8 Administrasi sistem",
     ["Admin mengelola akun (peran, reset password, hapus) dan melihat siapa yang sedang online. Admin juga dapat mengatur room (menjadikan Pilot, Spectator, Antrean, atau mengeluarkan pengguna), mengubah setelan kamera, CNC, soft limit, ambang AI, dan default Auto Gather, serta melakukan tindakan pemeliharaan: restart layanan Edge tanpa SSH, menulis ulang koordinat kerja, membersihkan cache, menghapus seluruh dataset, dan mengunduh cadangan."]),
    ("p9_laporan", "5.9 Dokumentasi dan laporan",
     ["Setiap tindakan penting (login, scan, simpan, analisis, perubahan setelan) dicatat ke log aktivitas sebagai jejak audit. Tab Documentation menampilkan log yang dapat dicari dan membuat laporan otomatis dari folder dataset dalam format Word, Excel, atau PowerPoint."]),
]
for fig, title, paras in PROC:
    h2(title)
    for t in paras:
        p(t)
    img(fig + ".png", 470, "Gambar " + title.split(" ")[0] + " Diagram alir " + title.split(" ", 1)[1].lower())

# ═════════════════════════════ 6. RUMUS ═════════════════════════════
h1("6. Rumus yang Digunakan")
p("Nomor persamaan (1) sampai (6) mengikuti penomoran di kode (scan_planner.py, hardware.py) dan tes (test_formulas.py). Rumus lain diberi nomor lanjutan.")
FORM = [
    ("6.1 Koordinat tile serpentine", ["x_k = x_0 + c' · Δx ,   c' = c bila r genap,  c' = (C - 1 - c) bila r ganjil", "y_k = y_0 + r · Δy"], "(1)-(2)",
     [["x_0, y_0", "posisi motor saat scan dimulai (mm)"], ["r, c", "indeks baris dan kolom urutan scan (mulai 0)"], ["C", "jumlah kolom"], ["Δx, Δy", "langkah antar-tile (mm)"]],
     "Backend: scan_planner.plan_serpentine. Label grid berkas dibalik (r' = R-1-r, c' = C-1-c) agar orientasi sesuai stage."),
    ("6.2 Waktu tempuh dan jeda gerak", ["t_tempuh = d / v ,   v = F / 60", "t_jeda = max(0,5 ; t_tempuh) + t_stab + t_baris · δ_baris"], "(3)-(4)",
     [["d", "jarak antar-tile (mm)"], ["F", "feed rate (mm/menit), bawaan 250"], ["t_stab", "jeda stabilisasi dari pengguna (delay_ms/1000)"], ["t_baris", "jeda tambahan pindah baris = 1,0 s"], ["δ_baris", "1 bila tile pertama di baris baru, selain itu 0"]],
     "Backend: scan_planner.compute_delay. Batas bawah 0,5 s menutup waktu respons GRBL dan percepatan motor."),
    ("6.3 Estimasi durasi scan (ETA)", ["T_scan = Σ_k ( t_jeda,k + t_capture ) ,   t_capture = 0,43 s"], "(5)",
     [["t_capture", "waktu potret + kirim + simpan per tile, terukur 0,43 s (uji t05, 11 November 2026)"]],
     "Backend: scan_planner.estimate_scan_seconds; frontend menampilkan ETA dengan rumus yang sama. Divalidasi dengan MAPE (subbab 6.17)."),
    ("6.4 Bandwidth server", ["B (Mbps) = 8 · (ΔB_tx + ΔB_rx) / (Δt · 10^6)"], "(6a)",
     [["ΔB_tx, ΔB_rx", "selisih byte terkirim dan diterima antar dua pembacaan psutil"], ["Δt", "selang waktu pembacaan (s)"]],
     "Backend: hardware.get_telemetry_stats (tes N04: 2 MB dalam 2 s = 8 Mbps)."),
    ("6.5 Rate limit perintah gerak", ["perintah diterima  ⇔  t_now - t_last(u, kanal) ≥ T_min", "T_min = 0,25 s (WebSocket) ;  0,5 s (REST)"], "(6)",
     [["u", "nama pengguna (bukan IP, agar tidak bisa dipalsukan lewat proxy)"], ["t_last", "waktu perintah gerak terakhir yang diterima"]],
     "Backend: check_motor_rate_limit. Batas teoretis 4 perintah/s (WS) dan 2 perintah/s (REST); uji t06 mengukur 3,6 dan 1,7."),
    ("6.6 Watchdog koneksi", ["feed hold  ⇔  t_now - t_pesan_terakhir > T_wd ,   T_wd = 3 s"], "(7)",
     [["t_pesan_terakhir", "waktu pesan terakhir dari VPS (PING tiap 1 s)"]],
     "Jetson: vps_bridge.watchdog_task. Kriteria uji: p95 waktu henti ≤ T_wd + 0,5 s."),
    ("6.7 Soft limit", ["x' = min( max(x_target, x_min), x_max )", "Δ' = clamp(x_sekarang + Δ) - x_sekarang   (gerak relatif)"], "(8)",
     [["x_min, x_max", "batas gerak per sumbu (kosong = tidak dibatasi)"]],
     "Jetson: GRBLMotorCore._clamp_axis dan send_command. Uji fungsional: jog +0,5 mm dengan batas +0,2 mm menghasilkan +0,200 mm."),
    ("6.8 Kompensasi backlash", ["Δ_eff = Δ + sign(Δ) · b   bila arah gerak sumbu berubah, selain itu Δ_eff = Δ"], "(9)",
     [["b", "backlash (mm), bawaan 0,05"]],
     "Jetson: GRBLMotorCore.jog_relative (hanya sumbu X dan Y). Catatan: koordinat GRBL ikut memuat b."),
    ("6.9 Skala citra", ["s = s_ref · W_ref / W ,   s_ref = 7,0 µm/px ,  W_ref = 900 px", "s_panorama = s_tile / f_resize   (f_resize = 0,5 → 14,0 µm/px)"], "(10)",
     [["W", "lebar citra (px) dengan rasio aspek frame kamera"], ["f_resize", "faktor pengecilan pipeline stitching"]],
     "Jetson: image_scale.tile_scale_for_dims dan resolve_scale; prioritas: isian manual > tag di JPEG > ukuran frame."),
    ("6.10 Ukuran dan bentuk koloni", ["A = A_px · s_x · s_y · 10^-6   (mm²)", "d_eq = 2 · √(A / π)", "C = 4π · A / P²   (sirkularitas, 1 = lingkaran sempurna)"], "(11)",
     [["A_px", "jumlah piksel mask koloni (YOLO segmentasi)"], ["P", "keliling kontur (mm)"]],
     "Jetson: colony_counting.compute_colony_areas dan summarize_areas (rata-rata, median, SD, p10, p90)."),
    ("6.11 Ambang keyakinan AI", ["conf = min( 0,99 ; max( 0,01 ; persen / 100 ) )"], "(12)",
     [["persen", "nilai confThreshold dari Admin Control (bawaan 25)"]], "Backend: analysis.apply_tool."),
    ("6.12 Koreksi flat-field", ["I_c = clip( (I - D) / (F - D) · mean(F - D) )   per kanal"], "(13)",
     [["I", "citra mentah"], ["F", "referensi flat (slide kosong, LED menyala)"], ["D", "referensi dark (LED mati)"]],
     "Jetson: Utils/flatfield.correct; nonaktif bawaan (FLATFIELD_ENABLED=0) karena mengubah warna input YOLO."),
    ("6.13 Pergeseran pasangan tile (stitching)", ["(Δx, Δy) = median_i ( p'_i - p_i )", "e_reproj = (1/N) Σ_i ‖ T(p_i) - p'_i ‖"], "(14)",
     [["p_i, p'_i", "titik fitur yang cocok pada tile A dan B (SuperPoint + LightGlue)"], ["T", "transformasi translasi hasil estimasi"]],
     "Jetson: SP_LG.py. Median tahan terhadap pasangan salah (outlier); bila gagal dipakai pergeseran nominal dari langkah CNC."),
    ("6.14 Metrik kualitas overlap", ["MSE = (1/N) Σ (I_A - I_B)² ;  RMSE = √MSE ;  PSNR = 10 · log10( 255² / MSE )", "NCC = Σ (I_A - μ_A)(I_B - μ_B) / √( Σ (I_A - μ_A)² · Σ (I_B - μ_B)² )", "SSIM = ((2μ_Aμ_B + c1)(2σ_AB + c2)) / ((μ_A² + μ_B² + c1)(σ_A² + σ_B² + c2))"], "(15)",
     [["I_A, I_B", "piksel area tumpang tindih dua tile"], ["μ, σ", "rata-rata dan simpangan baku / kovarians"]],
     "Jetson: SP_LG.py dan varian lain, dipakai membandingkan metode stitching."),
    ("6.15 Pergeseran citra dengan phase correlation (uji t01b)", ["R(u,v) = F_1 · F_2* / | F_1 · F_2* | ;  (dx, dy) = argmax IFFT(R)", "jarak (mm) = √(dx² + dy²) / (px per mm)"], "(16)",
     [["F_1, F_2", "transformasi Fourier citra sebelum dan sesudah gerak"]],
     "Hardware/Testing/t01b_image_displacement.py."),
    ("6.16 Ketajaman citra (uji t05b)", ["VoL = Var( ∇² I )"], "(17)",
     [["∇² I", "hasil operator Laplacian pada citra keabuan"]], "Hardware/Testing/t05b_settle_sharpness.py."),
    ("6.17 Akurasi estimasi (MAPE)", ["MAPE = (100% / n) · Σ | A_i - F_i | / A_i"], "(18)",
     [["A_i", "durasi aktual scan ke-i"], ["F_i", "durasi prediksi rumus (5)"]], "Hardware/Testing/analyze_hw.py bagian ETA."),
    ("6.18 Latensi", ["L_perintah = t_ok,Jetson - t_kirim,klien ;  L_video = t_terima - t_capture", "p_q = persentil ke-q (p50, p95)"], "(19)",
     [["t", "stempel waktu nanodetik; jam klien dan Jetson disamakan lewat NTP (t00)"]], "Hardware/Testing/analyze_hw.py."),
    ("6.19 Coverage kode", ["coverage = (statement tercakup + branch tercakup) / (statement + branch) · 100%"], "(20)",
     [["", "dihitung coverage.py dengan --cov-branch"]], "Backend pytest (75% pada uji 26 November 2026)."),
]
for title, eqs, num, vars_, where in FORM:
    h2(title)
    for e in eqs:
        eq(e, num)
    if vars_:
        tbl(["Simbol", "Arti"], vars_, [2000, 7638], small=True)
    p("Penerapan: " + where)

# ═════════════════════════════ 7. KEILMUAN ═════════════════════════════
h1("7. Keilmuan dan Referensi")
p("Bab ini merangkum bidang ilmu yang mendasari setiap bagian sistem beserta rujukannya. Nomor dalam kurung siku merujuk ke daftar referensi di subbab 7.9.")
KEIL = [
    ("7.1 Sistem tertanam dan komputasi tepi (edge computing)", "Pengolahan berat (YOLO, stitching) dilakukan di dekat sensor, di Jetson, agar citra beresolusi penuh tidak perlu dikirim ke server; server cukup menerima hasilnya. Akselerasi memakai GPU CUDA dan TensorRT, termasuk kuantisasi INT8 yang mengecilkan model dan mempercepat inferensi dengan penurunan akurasi kecil [1], [2]."),
    ("7.2 Kendali gerak CNC", "GRBL menafsirkan G-code (ISO 6983) menjadi pulsa step dengan perencanaan percepatan trapesium, serta menyediakan perintah real-time seperti feed hold (!) dan jog cancel [3], [4]. Akurasi dan repeatability posisi diuji dengan mengadaptasi ISO 230-2 [5]. Backlash pada transmisi ulir dikompensasi dengan menambahkan jarak saat arah berbalik."),
    ("7.3 Jaringan dan sistem terdistribusi", "Komunikasi dua arah real-time memakai WebSocket (RFC 6455) [6], pola publish/subscribe Redis [7], dan arsitektur klien-server dengan VPS sebagai perantara. Kualitas layanan diukur dengan latensi, jitter, laju frame, dan throughput [8]. Mekanisme heartbeat dan watchdog adalah teknik fail-safe umum pada sistem kendali jarak jauh (teleoperation) [9]."),
    ("7.4 Rekayasa perangkat lunak web", "Backend REST dengan FastAPI dan validasi skema Pydantic [10]; frontend SPA React [11]; basis data relasional PostgreSQL. Kualitas perangkat lunak mengacu ISO/IEC 25010 (fungsionalitas, kinerja, keamanan, keandalan) [12], diuji dengan white box (unit/integrasi, coverage), black box (skenario end-to-end), uji API, dan uji kinerja [13]."),
    ("7.5 Keamanan informasi", "Autentikasi berbasis token JWT (RFC 7519) [14], hash password bcrypt [15], kontrol akses berbasis peran, validasi input dan pencegahan path traversal sesuai OWASP Top 10 [16], header keamanan HTTP, serta pemindaian kerentanan dengan OWASP ZAP dan analisis statis bandit."),
    ("7.6 Pengolahan citra digital", "Thresholding Otsu [17] dan adaptif, deteksi tepi Sobel, kontur, operasi morfologi, koreksi flat-field (shading correction) [18], phase correlation untuk mengukur pergeseran [19], dan variance of Laplacian untuk ketajaman [20]."),
    ("7.7 Penjajaran dan penggabungan citra (image stitching)", "Fitur lokal SIFT [21] dan SuperPoint [22], pencocokan LightGlue berbasis transformer [23], estimasi model robust (RANSAC [24], median), serta blending dan evaluasi kualitas (PSNR, SSIM [25]). Tinjauan umum stitching: Szeliski [26]. Mikroskopi medan luas (whole slide imaging) memakai pendekatan tile scanning yang sama [27]."),
    ("7.8 Deteksi dan segmentasi objek berbasis deep learning", "Penghitungan koloni memakai keluarga detektor YOLO [28] dalam implementasi Ultralytics [29], dengan tugas segmentasi instans sehingga luas tiap koloni terukur. Penghitungan koloni (colony forming unit) adalah metode baku mikrobiologi untuk menaksir jumlah bakteri hidup [30]."),
]
for t, txt in KEIL:
    h2(t)
    p(txt)
h2("7.9 Daftar referensi")
REFS = [
    "NVIDIA. Jetson Orin Nano Developer Kit / Jetson Orin Nano Super - Technical Specifications and Developer Guide. NVIDIA Corporation, 2023-2025.",
    "Jacob, B., dkk. Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference. CVPR, 2018.",
    "GRBL Project. Grbl v1.1 Documentation (Interface, Commands, Configuration). github.com/gnea/grbl/wiki.",
    "ISO 6983-1:2009. Automation systems and integration - Numerical control of machines - Program format and definitions of address words.",
    "ISO 230-2:2014. Test code for machine tools - Part 2: Determination of accuracy and repeatability of positioning of numerically controlled axes.",
    "Fette, I., Melnikov, A. RFC 6455: The WebSocket Protocol. IETF, 2011.",
    "Redis Ltd. Redis Pub/Sub Documentation. redis.io/docs.",
    "ITU-T Recommendation G.1010. End-user multimedia QoS categories, 2001.",
    "Sheridan, T. B. Telerobotics, Automation, and Human Supervisory Control. MIT Press, 1992.",
    "FastAPI Documentation. fastapi.tiangolo.com.",
    "React Documentation. react.dev.",
    "ISO/IEC 25010:2011. Systems and software engineering - Systems and software Quality Requirements and Evaluation (SQuaRE) - System and software quality models.",
    "Myers, G. J., Sandler, C., Badgett, T. The Art of Software Testing, 3rd ed. Wiley, 2011.",
    "Jones, M., Bradley, J., Sakimura, N. RFC 7519: JSON Web Token (JWT). IETF, 2015.",
    "Provos, N., Mazières, D. A Future-Adaptable Password Scheme. USENIX Annual Technical Conference, 1999.",
    "OWASP Foundation. OWASP Top 10 - 2021. owasp.org.",
    "Otsu, N. A Threshold Selection Method from Gray-Level Histograms. IEEE Trans. Systems, Man, and Cybernetics, 9(1), 1979.",
    "Model, M. Intensity Calibration and Flat-Field Correction for Fluorescence Microscopes. Current Protocols in Cytometry, 2014.",
    "Kuglin, C. D., Hines, D. C. The Phase Correlation Image Alignment Method. Proc. IEEE Int. Conf. Cybernetics and Society, 1975.",
    "Pech-Pacheco, J. L., Cristóbal, G., Chamorro-Martínez, J., Fernández-Valdivia, J. Diatom Autofocusing in Brightfield Microscopy: a Comparative Study. ICPR, 2000.",
    "Lowe, D. G. Distinctive Image Features from Scale-Invariant Keypoints. International Journal of Computer Vision, 60(2), 2004.",
    "DeTone, D., Malisiewicz, T., Rabinovich, A. SuperPoint: Self-Supervised Interest Point Detection and Description. CVPR Workshops, 2018.",
    "Lindenberger, P., Sarlin, P.-E., Pollefeys, M. LightGlue: Local Feature Matching at Light Speed. ICCV, 2023.",
    "Fischler, M. A., Bolles, R. C. Random Sample Consensus. Communications of the ACM, 24(6), 1981.",
    "Wang, Z., Bovik, A. C., Sheikh, H. R., Simoncelli, E. P. Image Quality Assessment: From Error Visibility to Structural Similarity. IEEE Trans. Image Processing, 13(4), 2004.",
    "Szeliski, R. Image Alignment and Stitching: A Tutorial. Foundations and Trends in Computer Graphics and Vision, 2(1), 2006.",
    "Preibisch, S., Saalfeld, S., Tomancak, P. Globally Optimal Stitching of Tiled 3D Microscopic Image Acquisitions. Bioinformatics, 25(11), 2009.",
    "Redmon, J., Divvala, S., Girshick, R., Farhadi, A. You Only Look Once: Unified, Real-Time Object Detection. CVPR, 2016.",
    "Jocher, G., Qiu, J., Chaurasia, A. Ultralytics YOLO. github.com/ultralytics/ultralytics, 2023.",
    "Sutton, S. Accuracy of Plate Counts. Journal of Validation Technology, 17(3), 2011.",
]
for i, r in enumerate(REFS, 1):
    B.append({"t": "ref", "text": f"[{i}] {r}"})
note("Verifikasi tahun, volume, dan halaman setiap referensi dengan sumber aslinya sebelum dipakai di daftar pustaka laporan.")

# ═════════════════════════════ 8. DOKUMENTASI KODE ═════════════════════════════
h1("8. Dokumentasi Setiap Berkas Kode")
FILES = json.load(open(os.path.join(HERE, "files.json")))
tot_lines = sum(f["lines"] for f in FILES)
p(f"Bab ini mencakup {len(FILES)} berkas kode yang dilacak git ({tot_lines:,} baris; tidak termasuk data, gambar, model, dan pustaka pihak ketiga LightGlue). Kolom \"Fungsi/komponen utama\" diambil otomatis dari definisi di dalam berkas; untuk berkas tes ditampilkan jumlah kasus uji.".replace(",", "."))


def mains(f):
    names = [n for n, _ in f["items"]]
    if "/tests/" in f["path"] or "/unit/test_" in f["path"] or f["path"].endswith(".spec.ts"):
        n = sum(1 for x in names if x.startswith("test_"))
        if f["path"].endswith(".spec.ts"):
            src = open(os.path.join(ROOT, f["repo"], f["path"])).read()
            n = src.count("\n  test(") + src.count("\ntest(")
        return f"{n} kasus uji" if n else ", ".join(names[:6])
    pub = [x for x in names if not x.split(".")[-1].startswith("_")]
    top = [x for x in pub if "." not in x]
    cls = {x.split(".")[0] for x in pub if "." in x}
    out = top[:9]
    for c in sorted(cls):
        meths = [x.split(".")[1] for x in pub if x.startswith(c + ".")]
        if c not in out:
            out.append(c)
        out[out.index(c)] = f"{c} ({', '.join(meths[:5])}{', ...' if len(meths) > 5 else ''})"
    s = ", ".join(out[:10])
    if len(pub) > 10:
        s += f", dan {len(pub) - 10} lainnya"
    return s or "-"


for gi, (gname, pick) in enumerate(GROUPS, 1):
    rows = []
    for f in FILES:
        key = f["repo"] + "/" + f["path"]
        if pick(key):
            rows.append([f["path"], str(f["lines"]), DESC[key], mains(f)])
    h2(f"8.{gi} {gname}")
    tbl(["Berkas", "Baris", "Isi dan peran", "Fungsi/komponen utama"], rows, [2500, 650, 3700, 2788], small=True)

# ═════════════════════════════ 9. TUTORIAL PENGUJIAN ═════════════════════════════
h1("9. Tutorial Pengujian Manual")
p("Bab ini adalah panduan langkah demi langkah untuk mengulang seluruh pengujian sendiri. Perintah ditulis untuk terminal Linux (Jetson atau laptop Linux); di Windows gunakan WSL atau Git Bash. Jalankan hanya ke sistem milik sendiri.")
h2("9.1 Persiapan umum")
nl([
    "Ambil kode terbaru: `git pull` di folder Software dan Hardware.",
    "Siapkan berkas rahasia uji tanpa menuliskannya di skrip: buat `~/.qa_env` berisi `export TEST_USER=...` dan `export TEST_PASS=...` (akun Admin). Muat dengan `source ~/.qa_env`. Jangan pernah meng-commit berkas ini.",
    "Backend: `cd Software/backend && python3 -m venv venv && venv/bin/pip install -r requirements.txt -r requirements-test.txt`.",
    "Frontend: `cd Software/frontend && npm ci && npx playwright install chromium`.",
    "Jetson (uji hardware): venv `~/venvs/compvis` sudah berisi pustaka kamera, motor, dan AI. Untuk analisis grafik dibutuhkan pandas dan matplotlib (tersedia di Python sistem).",
    "Siapkan folder hasil per tanggal, misalnya `qa/hasil_2026-12-01/`, agar hasil lama tidak tertimpa.",
])
h2("9.2 White box: unit, integrasi, keamanan, coverage")
code("""cd Software/backend
venv/bin/python -m pytest tests --cov=app --cov-branch \\
    --cov-report=term --cov-report=html:../qa/hasil_TANGGAL/coverage_backend \\
    --junitxml=../qa/hasil_TANGGAL/pytest_backend.xml
venv/bin/python -m pytest tests -m unit        # atau -m integration / -m security
venv/bin/python -m radon cc app -s -a          # kompleksitas siklomatik
venv/bin/python -m bandit -r app               # analisis keamanan statis
cd ../frontend && npx vitest run --coverage    # unit test frontend
cd ../../Hardware && python3 -m pytest -q Testing/unit --rootdir=Testing/unit""")
p("Kriteria lulus: semua tes lolos. Catat persentase coverage TOTAL, peringkat radon, dan jumlah temuan bandit per tingkat (High/Medium/Low). Buka `coverage_backend/index.html` di peramban untuk melihat baris yang belum tercakup.")
h2("9.3 Black box antarmuka dengan Playwright")
p("Playwright dijalankan terhadap backend dan frontend lokal dengan database sementara, sehingga data produksi aman.")
code("""W=$(mktemp -d); mkdir -p $W/static/datasets $W/static/uploads; cd $W
export JWT_SECRET_KEY=kunci-uji-lokal-0123456789012345678901234567890 \\
       EDGE_DEVICE_TOKEN=uji-edge DATABASE_URL=sqlite:///$W/e2e.db \\
       PYTHONPATH=<path>/Software/backend SYNC_DISABLED=1
ADMIN_PASSWORD=E2eAdminPass123 <path>/Software/backend/venv/bin/python \\
       <path>/Software/backend/create_admin.py e2e_admin
<path>/Software/backend/venv/bin/python -m uvicorn app.main:app --port 8000 &
cd <path>/Software/frontend && npx vite --port 5173 &
E2E_ADMIN_USER=e2e_admin E2E_ADMIN_PASS=E2eAdminPass123 \\
    npx playwright test --project=chromium          # desktop
E2E_ADMIN_USER=e2e_admin E2E_ADMIN_PASS=E2eAdminPass123 \\
    npx playwright test --project="Mobile Chrome"   # tampilan HP (Pixel 7)
npx playwright show-report                          # laporan HTML""")
p("Setelah selesai, hentikan uvicorn dan vite (`kill %1 %2`). Susun tabel black box (skenario, langkah, harapan, hasil, kesimpulan) dengan `python3 qa/blackbox_table.py`.")
h2("9.4 Uji API dan QoS dengan Postman / Newman")
nl([
    "Postman (GUI): Import berkas `qa/postman/Digital_Microscopy_API_QoS.postman_collection.json`. Buat environment berisi `baseUrl` = https://e-eye.cloud, `adminUser`, `adminPass`. Jalankan dengan Collection Runner (delay 600 ms).",
    "Newman (CLI): `npx newman run qa/postman/Digital_Microscopy_API_QoS.postman_collection.json --env-var baseUrl=https://e-eye.cloud --env-var adminUser=$TEST_USER --env-var adminPass=$TEST_PASS --delay-request 600 --working-dir qa/postman -r cli,json --reporter-json-export qa/hasil_TANGGAL/newman.json`.",
    "Ringkas: `python3 qa/postman/summarize_newman.py qa/hasil_TANGGAL/newman.json qa/hasil_TANGGAL/newman_ringkas.md`.",
    "Penting: newman.json memuat password dan token. Jangan dibagikan atau di-commit (sudah dikecualikan di .gitignore).",
])
h2("9.5 Uji fungsional endpoint dengan perangkat asli")
p("Uji ini menjalankan endpoint yang menggerakkan CNC, mengubah konfigurasi, atau memulai scan/stitching sampai berhasil, lalu memeriksa efeknya. Syarat: Jetson online, CNC tersambung (`ls /dev/ttyUSB0`), posisi motor aman untuk gerak ±1 mm, tidak ada yang sedang memakai web (akun Admin mengambil kursi Pilot). Homing tidak dijalankan.")
code("""source ~/.qa_env
cd Software
BASE_URL=https://e-eye.cloud ~/venvs/compvis/bin/python qa/fungsional/uji_fungsional_live.py
python3 qa/fungsional/uji_fungsional_lokal.py     # purge-all, purge-cache, hapus log, ekspor (lokal)
python3 qa/fungsional/cakupan_endpoint.py qa/hasil_TANGGAL""")
p("Skrip live mencatat konfigurasi awal dan memulihkannya di akhir, mengembalikan motor ke titik awal, serta menghapus folder, akun, dan sesi uji. Bila skrip terhenti di tengah, jalankan ulang dengan `ORIGIN_XY=x,y` untuk membawa motor kembali ke titik awal sebelumnya.")
h2("9.6 QoS WebSocket")
code("""source ~/.qa_env
BASE_URL=https://e-eye.cloud ~/venvs/compvis/bin/python qa/ws_qos.py --duration 600 \\
    --out qa/hasil_TANGGAL/ws_qos.csv""")
p("Hasil: frekuensi telemetri (Hz), jitter p50/p95, FPS video, dan jumlah putus koneksi. Jalankan dari laptop di jaringan lain untuk mendapat angka yang mewakili pengguna sebenarnya.")
h2("9.7 Performa dengan Lighthouse")
code("""cd Software/frontend
BASE_URL=https://e-eye.cloud TEST_USER=$TEST_USER TEST_PASS=$TEST_PASS \\
CHROME_PATH=/usr/bin/google-chrome node ../qa/lighthouse/run_lighthouse.mjs --runs 5""")
p("Alternatif manual: buka Chrome, F12, tab Lighthouse, pilih Performance, Accessibility, Best Practices, SEO, mode Desktop lalu Mobile, Analyze. Ulangi 5 kali per tab dan catat median skornya.")
h2("9.8 Keamanan")
code("""qa/security/zap_baseline.sh https://e-eye.cloud     # butuh Docker; laporan qa/results/zap.html
qa/security/nmap_scan.sh 202.10.44.52                # port yang diharapkan: 22/80 terbuka, 5433/6380/8000 tertutup
curl -sI https://e-eye.cloud/ | grep -iE "strict-transport|x-content|x-frame|referrer|permissions"
curl -sI http://e-eye.cloud/ | head -3              # harus 301 ke https""")
h2("9.9 Uji hardware (Jetson)")
p("Urutan mengikuti Hardware/Testing/README.md. Uji yang butuh akses eksklusif ke kamera/serial dijalankan saat layanan main.py dihentikan.")
tbl(["Langkah", "Perintah", "Kondisi main.py", "Hasil"], [
    ["Hentikan layanan", "sudo systemctl stop smart-microscope-edge", "-", "-"],
    ["t00 jam", "python3 Testing/t00_check_clock.py", "bebas", "selisih jam terhadap NTP"],
    ["t01 posisi (stage micrometer)", "python3 Testing/t01_positioning.py calibrate --axis X --minor-um 10, lalu run --axis X --runs 5", "mati", "positioning.csv"],
    ["t01b posisi (citra sampel)", "~/venvs/compvis/bin/python Testing/t01b_image_displacement.py", "mati, sampel bertekstur terpasang", "positioning_img.csv"],
    ["t02 latensi lokal", "~/venvs/compvis/bin/python Testing/t02_cmd_latency_local.py --count 100 --log-dir test_logs_TGL", "mati", "cmd_local.csv"],
    ["t05b settle", "~/venvs/compvis/bin/python Testing/t05b_settle_sharpness.py", "mati, sampel terpasang", "settle.csv"],
    ["Nyalakan main.py mode uji", "TEST_LOGGING=1 ~/venvs/compvis/bin/python main.py &", "hidup", "cmd.csv, telemetry.csv"],
    ["t03 latensi klien", "python Testing/t03_cmd_latency_client.py --path cloud --count 100", "hidup, TEST_LOGGING=1", "cmd_client.csv"],
    ["t04 video", "python Testing/t04_video_client.py --duration 600", "hidup", "video.csv"],
    ["t05 ETA + termal", "python Testing/t05_eta_scan.py --grids 3x3,5x5,10x10 --runs 3 --step 0.3 --no-home", "hidup, TEST_LOGGING=1", "eta.csv, telemetry.csv"],
    ["t06 rate limit", "python Testing/t06_ratelimit_burst.py --rate 20 --duration 10", "hidup", "ratelimit.csv"],
    ["t07 watchdog", "restart main.py dengan TEST_TELEMETRY_INTERVAL=0.05, lalu python Testing/t07_watchdog_auto.py --trials 20", "hidup, TEST_LOGGING=1", "watchdog_log.csv, watchdog_trials.csv"],
    ["Analisis", "python3 Testing/analyze_hw.py --data test_logs_TGL --out test_results_TGL", "-", "summary.md, grafik D2-D7"],
    ["Nyalakan layanan lagi", "hentikan main.py uji, lalu sudo systemctl start smart-microscope-edge", "-", "-"],
], [1700, 4300, 1700, 1938], small=True)
note("Skrip klien (t03-t07) membutuhkan BASE_URL, TEST_USER, TEST_PASS (source ~/.qa_env; export BASE_URL=https://e-eye.cloud). t07 mematikan Wi-Fi Jetson berulang kali lewat nmcli dan selalu menyalakannya lagi; jangan dijalankan lewat SSH Wi-Fi. Tanpa homing, gunakan --no-home dan pastikan ruang gerak cukup.")
h2("9.10 Uji manual per peran (tanpa skrip)")
p("Gunakan dua perangkat (misalnya laptop dan HP). Untuk menguji kasus akun yang sama, login dengan akun yang sama di keduanya; perangkat kedua menjadi Spectator.")
tbl(["No", "Skenario", "Langkah", "Hasil yang diharapkan"], [
    ["1", "Login salah", "Isi password salah, klik Masuk", "Pesan \"ID Operator atau Password salah\""],
    ["2", "Pembagian kursi", "Login perangkat A lalu B", "A = Pilot, B = Mode Penonton"],
    ["3", "Spectator tidak bisa menggerakkan", "Di B tekan D-pad", "Tombol nonaktif / perintah ditolak"],
    ["4", "Gerak motor", "Di A jog X +0,5 mm", "HUD X bertambah 0,5; motor bergerak"],
    ["5", "Auto gather + penonton", "A mulai grid 3x3; B membuka Image Gathering", "B hanya melihat kartu kecil, tanpa tombol batal, dan bisa pindah tab"],
    ["6", "Batal scan", "A klik BATAL", "Scan berhenti, pesan dibatalkan"],
    ["7", "Retake", "Pada review, klik Retake pada satu tile", "Tile diganti potret baru"],
    ["8", "Simpan dataset", "Simpan hasil ke folder baru", "Folder muncul di tab Database dengan jumlah gambar sesuai"],
    ["9", "Stitching", "Stitching 3x3 dari folder", "Mosaik tampil, bisa diunduh"],
    ["10", "Hitung koloni", "Image Analysis -> colony count", "Jumlah koloni dan tabel luas tampil"],
    ["11", "Laporan", "Documentation -> buat laporan Word", "Berkas .docx terunduh"],
    ["12", "Admin: kick", "Admin keluarkan B dari room", "B terputus dengan pesan dikeluarkan"],
    ["13", "Bus fail-safe", "Admin matikan bus, A coba jog", "Ditolak; setelah bus aktif, jog jalan lagi"],
    ["14", "Watchdog", "Saat jog panjang, cabut Wi-Fi Jetson", "Motor berhenti dalam ±3 s; setelah tersambung, jog kecil tidak melanjutkan gerak lama"],
    ["15", "HP tidur", "Kunci layar HP A 20 s lalu buka", "Tersambung kembali otomatis dan tetap Pilot"],
], [500, 2300, 3300, 3538], small=True)
h2("9.11 Menyusun laporan pengujian")
code("""cd Software
python3 qa/fungsional/susun_laporan.py qa/hasil_TANGGAL ../Hardware/test_results_TANGGAL
# keluaran: qa/hasil_TANGGAL/Data_Pengujian_TANGGAL.xlsx dan LAPORAN_PENGUJIAN_TANGGAL.md""")

# ═════════════════════════════ 10. HASIL ═════════════════════════════
h1("10. Ringkasan Hasil Pengujian Terakhir")
p("Pengujian lengkap terakhir dijalankan 26 November 2026 di Jetson dengan CNC dan kamera tersambung; perbaikan mode penonton diuji 1 Desember 2026. Data lengkap: Software/qa/hasil_2026-11-26/Data_Pengujian_2026-11-26.xlsx.")
tbl(["Kategori", "Uji", "Hasil", "Status"], [
    ["API dan QoS", "Newman ke e-eye.cloud", "132 request, 286 assertion, 0 gagal; median 75 ms", "Lulus"],
    ["API dan QoS", "Uji fungsional dengan perangkat asli", "68 lulus, 4 gagal (selisih backlash 0,05 mm), 1 tidak dijalankan (homing); 57/58 endpoint fungsional", "Lulus dengan catatan"],
    ["API dan QoS", "QoS WebSocket 600 s", "15 Hz, jitter p50 52 ms / p95 147 ms, 14,7 FPS, 0 putus", "Lulus"],
    ["White box", "pytest backend", "236/236 lolos, coverage 75%", "Lulus"],
    ["White box", "Vitest dan unit Hardware", "10/10 dan 80/80 lolos", "Lulus"],
    ["Black box", "Playwright desktop / HP", "29/29; HP 26/28 (selektor tes khusus desktop)", "Lulus dengan catatan"],
    ["Performa", "Lighthouse", "Dijalankan manual", "-"],
    ["Keamanan", "Tes keamanan, bandit, header, nmap, ZAP", "79 lolos; 0 High/Medium; header lengkap; ZAP 0 FAIL", "Lulus"],
    ["Hardware", "t02 / t03 / t04", "7,1 ms / 67 ms (p50) / 16 FPS, video p50 0,84 s", "Lulus"],
    ["Hardware", "t05 / t06 / t07", "MAPE 3,35% / rate limit bekerja / watchdog 20/20", "Lulus"],
], [1500, 2600, 4238, 1300], small=True)
h2("10.1 Temuan terbuka")
bl([
    "Kompensasi backlash ikut terhitung di koordinat GRBL sehingga koordinat bergeser 0,05 mm per pembalikan arah.",
    "Setelah Jetson reboot, nilai backlash di Jetson 0 sampai pengaturan CNC diterapkan ulang dari web.",
    "Nilai soft limit tersimpan janggal (X min = X maks = -100); perlu dibetulkan sebelum soft limit diaktifkan.",
    "Penyimpanan microSD Jetson terpakai 94%; disarankan memindahkan dataset ke SSD NVMe.",
    "Akurasi posisi absolut (t01) dan ketajaman settle (t05b) perlu diulang dengan sampel/stage micrometer terpasang.",
])

# ═════════════════════════════ LAMPIRAN ═════════════════════════════
h1("Lampiran A. Daftar Endpoint API")
rows = list(csv.DictReader(open(os.path.join(ROOT, "Software/qa/postman/daftar_endpoint.tsv")), delimiter="\t"))
tbl(["No", "Metode", "URL", "Fungsi", "Akses"], [[r["No"], r["Metode"], r["URL Endpoint"], r["Deskripsi Fungsi"], r["Akses"]] for r in rows], [500, 900, 3300, 3700, 1238], small=True)
h1("Lampiran B. Variabel Lingkungan")
p("Nilai rahasia (password, JWT_SECRET_KEY, EDGE_DEVICE_TOKEN) tidak dicantumkan.")
tbl(["Variabel", "Lokasi", "Fungsi"], [
    ["DATABASE_URL, POSTGRES_*", "VPS", "Koneksi PostgreSQL"],
    ["JWT_SECRET_KEY", "VPS", "Kunci tanda tangan token login (wajib)"],
    ["EDGE_DEVICE_TOKEN", "VPS dan Jetson", "Token perangkat Edge, harus sama di kedua sisi"],
    ["EDGE_TOKEN_REQUIRED", "VPS", "Wajibkan token Edge (false hanya saat transisi)"],
    ["REDIS_URL", "VPS", "Alamat Redis; bila diisi dan Redis mati, server error (tidak memakai tiruan)"],
    ["VPS_WS_URL, VPS_BASE_URL", "Jetson", "Alamat WebSocket dan REST VPS"],
    ["WATCHDOG_TIMEOUT", "Jetson", "Detik tanpa pesan sebelum feed hold (3)"],
    ["SOFT_LIMITS_ENABLED, SOFT_LIMIT_{X,Y,Z}_{MIN,MAX}", "Jetson", "Soft limit awal"],
    ["TEST_LOGGING, TEST_TELEMETRY_INTERVAL", "Jetson", "Pencatatan data uji"],
    ["EXPECTED_Z_STEPS_PER_UNIT", "Jetson", "Nilai $102 GRBL yang diharapkan"],
    ["FLATFIELD_ENABLED", "Jetson", "Koreksi flat-field (0)"],
    ["SYNC_DISABLED", "Jetson", "Matikan sinkronisasi saat memakai backend lokal"],
    ["ALLOW_MOCK_HARDWARE", "Jetson", "Simulasi motor untuk pengembangan (0)"],
    ["TILE_UM_PER_PX, TILE_REF_PX", "Jetson", "Skala 7,0 µm/px pada tile 900x506"],
], [3600, 1600, 4438], small=True)
h1("Lampiran C. Konstanta Sistem")
tbl(["Konstanta", "Nilai", "Lokasi", "Arti"], [
    ["DEFAULT_FEED_RATE_MM_MIN", "250", "scan_planner.py", "Feed rate bawaan (mm/menit)"],
    ["MIN_MOVE_DELAY_S", "0,5 s", "scan_planner.py", "Jeda gerak minimum per tile"],
    ["ROW_CHANGE_SETTLE_S", "1,0 s", "scan_planner.py", "Jeda tambahan pindah baris"],
    ["CAPTURE_OVERHEAD_S", "0,43 s", "scan_planner.py", "Waktu capture per tile"],
    ["WS_MOTOR_INTERVAL_S / REST_MOTOR_INTERVAL_S", "0,25 s / 0,5 s", "hardware.py", "Rate limit gerak"],
    ["EDGE_HEARTBEAT_INTERVAL_S", "1,0 s", "hardware.py", "Interval PING ke Jetson"],
    ["GHOST_TIMEOUT_S", "90 s", "hardware.py", "Koneksi diam dianggap hantu"],
    ["STALE_RECONNECT_S", "30 s", "hardware.py", "Koneksi lama dianggap mati saat sambung ulang"],
    ["PILOT_IDLE_S", "600 s", "hardware.py", "Pilot diam diturunkan bila ada yang menunggu"],
    ["MAX_SPECTATORS", "2", "hardware.py", "Jumlah Spectator maksimum"],
    ["RETAKE_TIMEOUT_S", "15 s", "hardware.py", "Batas tunggu citra retake"],
    ["Tenggang citra tile", "6 s (Edge online)", "hardware.py", "Batas tunggu tiap tile saat scan"],
    ["CNC_DEFAULTS", "feed 250, backlash 0,05, akselerasi 10, settle 500 ms", "hardware.py", "Setelan CNC bawaan"],
    ["WATCHDOG_TIMEOUT", "3 s", "vps_bridge.py", "Batas watchdog"],
    ["Mode kamera", "1920x1080 @30 -> 1280x720 JPEG", "camera.py", "Pipeline GStreamer"],
    ["resize_factor / overlap_percentage", "0,5 / 0,4", "SP_LG.py", "Parameter stitching"],
    ["Outbox kontrol maksimum", "500 pesan", "client_outbox.py", "Batas antrean pesan kontrol per browser"],
], [3000, 2300, 1600, 2738], small=True)

json.dump(B, open(os.path.join(HERE, "doc.json"), "w"), ensure_ascii=False, indent=0)
print(len(B), "blok")
