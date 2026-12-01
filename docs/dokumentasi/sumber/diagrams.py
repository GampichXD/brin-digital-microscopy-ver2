"""Diagram alir proses bisnis dan arsitektur untuk dokumentasi (bukan UML).

Setiap diagram alir: kotak berurutan dari atas ke bawah, warna = pelaku (aktor).
Cabang keputusan ditulis sebagai kotak belah ketupat dengan jalur 'tidak' ke samping.
"""
import os
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

OUT = os.path.join(os.path.dirname(__file__), "fig")
os.makedirs(OUT, exist_ok=True)
plt.rcParams["font.family"] = "DejaVu Sans"

ACTOR = {
    "Pengguna": ("#DCEBFA", "#1F5FA8"),
    "Browser": ("#E4F4E4", "#2E7D32"),
    "VPS": ("#FFF1D6", "#B26A00"),
    "Jetson": ("#F3E5F5", "#7B1FA2"),
    "CNC/Kamera": ("#FDE2E1", "#C62828"),
    "Admin": ("#E0F2F1", "#00695C"),
}


def _box(ax, x, y, w, h, text, actor, diamond=False):
    fill, edge = ACTOR[actor]
    if diamond:
        ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y + h), (x + w, y + h / 2), (x + w / 2, y)],
                             closed=True, fc=fill, ec=edge, lw=1.6))
    else:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc=fill, ec=edge, lw=1.6))
    wrap = 30 if diamond else 46
    ax.text(x + w / 2, y + h / 2, "\n".join(textwrap.wrap(text, wrap)), ha="center", va="center",
            fontsize=9.2, color="#1a1a1a")
    ax.text(x - 0.15, y + h / 2, actor, ha="right", va="center", fontsize=8, color=edge, fontweight="bold")


def flow(name, title, steps):
    """steps: list of (actor, text) atau (actor, text, 'q', 'teks jalur tidak')."""
    n = len(steps)
    nq = sum(1 for st in steps if len(st) > 2 and st[2] == "q")
    H = (n - nq) * (0.62 + 0.33) + nq * (0.78 + 0.33) + 1.75
    fig, ax = plt.subplots(figsize=(8.6, H))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, H)
    ax.axis("off")
    ax.text(0.2, H - 0.25, title, fontsize=12.5, fontweight="bold", va="top")
    x, w, h = 1.6, 5.2, 0.62
    y = H - 1.15
    prev = None
    for st in steps:
        actor, text = st[0], st[1]
        q = len(st) > 2 and st[2] == "q"
        bh = 0.78 if q else h
        _box(ax, x, y - bh, w, bh, text, actor, diamond=q)
        if prev is not None:
            ax.annotate("", xy=(x + w / 2, y), xytext=(x + w / 2, prev),
                        arrowprops=dict(arrowstyle="-|>", color="#555", lw=1.3))
        if q:
            ax.annotate("", xy=(x + w + 0.55, y - bh / 2), xytext=(x + w, y - bh / 2),
                        arrowprops=dict(arrowstyle="-|>", color="#C62828", lw=1.3))
            ax.text(x + w + 0.62, y - bh / 2, "\n".join(textwrap.wrap(st[3], 22)), va="center", fontsize=8.3,
                    color="#C62828")
            ax.text(x + w / 2 + 0.12, y - bh - 0.05, "ya", fontsize=8, color="#2E7D32", va="top")
        prev = y - bh
        y -= bh + 0.33
    # legenda
    used = []
    for st in steps:
        if st[0] not in used:
            used.append(st[0])
    lx = 0.2
    for a in used:
        fill, edge = ACTOR[a]
        ax.add_patch(FancyBboxPatch((lx, 0.12), 0.28, 0.22, boxstyle="round,pad=0.01", fc=fill, ec=edge))
        ax.text(lx + 0.36, 0.23, a, fontsize=8, va="center")
        lx += 0.5 + len(a) * 0.11
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=170, bbox_inches="tight")
    plt.close(fig)


def architecture():
    fig, ax = plt.subplots(figsize=(10, 5.6))
    ax.set_xlim(-0.6, 20.4)
    ax.set_ylim(1.0, 11)
    ax.axis("off")

    def blk(x, y, w, h, title, lines, actor):
        fill, edge = ACTOR[actor]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.2", fc=fill, ec=edge, lw=1.8))
        ax.text(x + w / 2, y + h - 0.35, title, ha="center", va="top", fontsize=10.5, fontweight="bold", color=edge)
        ax.text(x + w / 2, y + h - 0.95, "\n".join(lines), ha="center", va="top", fontsize=8.0, linespacing=1.45)

    blk(-0.4, 4.2, 5.0, 4.4, "Browser pengguna", ["React + Vite + TypeScript", "Tab: Live Stream, Database,", "Image Gathering, Image Analysis,", "Documentation, Admin Control", "REST (axios) + WebSocket"], "Browser")
    blk(5.9, 2.3, 7.0, 7.7, "VPS (Docker Compose)", ["Cloudflare (HTTPS, cache, proxy)", "nginx  (header keamanan, proxy)", "frontend: nginx statis hasil build", "backend: FastAPI + Uvicorn", "  - REST /api/auth, dataset, hardware,", "    analysis, documentation, logs", "  - WS /api/hardware/client/ws (browser)", "  - WS /api/hardware/ws (Jetson)", "  - RoomManager Pilot/Spectator/Antrean", "PostgreSQL (akun, folder, log, setelan)", "Redis pub/sub (perintah, video,", "  telemetri, progres scan/stitch)"], "VPS")
    blk(14.1, 5.4, 5.6, 4.6, "Jetson Orin Nano (Edge)", ["main.py (layanan systemd)", "vps_bridge: WS, watchdog, stream", "vps_syncer: sinkron dataset", "Handlers: motor, kamera, AI/CV", "YOLO TensorRT, SuperPoint+", "LightGlue (stitching), OpenCV"], "Jetson")
    blk(14.1, 1.4, 5.6, 3.1, "Perangkat fisik", ["Kamera IMX477 (CSI)", "Arduino + CNC Shield (GRBL)", "via USB-serial CH340", "Motor stepper X / Y / Z"], "CNC/Kamera")
    arrow = dict(arrowstyle="<|-|>", color="#444", lw=1.6)
    ax.annotate("", xy=(5.85, 6.4), xytext=(4.75, 6.4), arrowprops=arrow)
    ax.text(5.3, 6.6, "HTTPS\nWSS", ha="center", fontsize=8)
    ax.annotate("", xy=(14.05, 7.6), xytext=(12.95, 7.6), arrowprops=arrow)
    ax.text(13.5, 7.8, "WSS\n+token", ha="center", fontsize=8)
    ax.annotate("", xy=(16.9, 4.55), xytext=(16.9, 5.35), arrowprops=arrow)
    ax.text(17.1, 4.95, "GStreamer / serial 115200", fontsize=8, va="center")
    ax.text(10, 10.6, "Arsitektur tiga lapis: Browser - VPS - Jetson", ha="center", fontsize=12.5, fontweight="bold")
    fig.savefig(os.path.join(OUT, "arsitektur.png"), dpi=170, bbox_inches="tight")
    plt.close(fig)


architecture()

flow("p1_login", "Proses 1. Registrasi, login, dan pembagian kursi", [
    ("Pengguna", "Membuka e-eye.cloud, mengisi username dan password (registrasi selalu sebagai Operator)"),
    ("VPS", "Verifikasi password (bcrypt), terbitkan token JWT berisi username dan peran, catat waktu login"),
    ("Browser", "Simpan token, buka WebSocket /api/hardware/client/ws?token=..."),
    ("VPS", "Token sah?", "q", "Tutup koneksi (kode 4001), kembali ke login"),
    ("VPS", "RoomManager menempatkan: Admin mengambil kursi Pilot; lainnya Pilot bila kosong, Spectator (maks. 2), atau Antrean"),
    ("Browser", "Tampilkan peran (PILOT / Mode Penonton / Antrean); kirim HEARTBEAT tiap 20 s"),
    ("VPS", "Pilot diam 10 menit dan ada yang menunggu?", "q", "Tetap Pilot"),
    ("VPS", "Turunkan Pilot, promosikan Spectator/Antrean berikutnya; koneksi tanpa pesan 90 s dihapus"),
])

flow("p2_kendali", "Proses 2. Live stream dan kendali motor", [
    ("Pengguna", "Pilot menekan D-pad / joystick atau mengisi koordinat target"),
    ("Browser", "Kirim MOVE_MOTOR berisi G-code jog (mis. G1 X0.5 F250) lewat WebSocket"),
    ("VPS", "Peran Pilot/Admin, bus aktif, G-code valid, jeda >= 0,25 s, CNC online?", "q", "Tolak: COMMAND_REJECTED (NOT_PILOT, BUS_DISABLED, RATE_LIMIT, ...)"),
    ("VPS", "Publikasi ke Redis hardware_commands, diteruskan ke WS Jetson"),
    ("Jetson", "Soft limit dan kompensasi backlash, kirim G91 / G1 / G90 ke GRBL"),
    ("CNC/Kamera", "Motor bergerak; kamera terus mengirim frame JPEG"),
    ("Jetson", "Telemetri posisi/status (Idle, Run, Hold) dan frame video ke VPS"),
    ("VPS", "Outbox per browser: telemetri dikirim semua, video hanya frame terbaru"),
    ("Browser", "Perbarui HUD koordinat dan gambar live"),
])

flow("p3_gather", "Proses 3. Auto gather (grid scan) sampai simpan", [
    ("Pengguna", "Pilot mengisi kolom, baris, langkah X/Y, jeda; sistem menampilkan ETA"),
    ("VPS", "Pilot/Admin dan tidak ada scan lain?", "q", "Tolak 409; pengguna lain hanya menonton"),
    ("VPS", "Titik awal = posisi motor saat ini; susun urutan serpentine; balas STARTED"),
    ("VPS", "Untuk tiap tile: gerak ke koordinat, tunggu jeda (rumus 3-4), kirim CAPTURE_IMAGE"),
    ("Jetson", "Potret dari kamera, simpan di tmp_images/<sesi>, kirim citra ke VPS"),
    ("VPS", "Citra tiba dalam 6 s?", "q", "Tile ditandai gagal (kosong, bisa Retake)"),
    ("Browser", "Animasi grid serpentine, hitungan berhasil/gagal; penonton melihat kartu kecil"),
    ("Pengguna", "Review: Retake tile gagal, lalu SIMPAN ke folder dataset atau lanjut stitching"),
    ("VPS", "Salin tile ke folder dataset, Jetson menyinkronkan salinannya"),
])

flow("p4_stitch", "Proses 4. Tile stitching (mosaik)", [
    ("Pengguna", "Pilot memilih metode (SuperPoint+LightGlue TensorRT, SIFT, dll.) dan menekan STITCHING"),
    ("VPS", "Catat pemilik, publikasi START_STITCHING berisi daftar tile dan posisinya"),
    ("Jetson", "Hentikan stream sementara; ambil tile (lokal atau unduh dari VPS)"),
    ("Jetson", "Koreksi fotometrik (flat-field, gain); cari pasangan tile bertetangga (overlap 40%)"),
    ("Jetson", "Ekstraksi fitur SuperPoint dan pencocokan LightGlue pada area overlap"),
    ("Jetson", "Pergeseran tiap pasangan = median perpindahan titik cocok; gagal -> pakai pergeseran nominal"),
    ("Jetson", "Susun graf transformasi, blending feather, potong ROI, simpan mosaik + skala µm/px"),
    ("VPS", "Terima STITCH_PROGRESS / STITCH_COMPLETE, simpan hasil"),
    ("Browser", "Tampilkan mosaik; pengguna menyimpan atau mengirim ke Image Analysis"),
])

flow("p5_analisis", "Proses 5. Analisis citra dan hitung koloni", [
    ("Pengguna", "Unggah citra atau pilih dari dataset, pilih alat (colony count, morfologi, threshold, ...)"),
    ("VPS", "Simpan citra, Jetson online?", "q", "Proses di VPS (OpenCV cadangan; colony count butuh Jetson)"),
    ("VPS", "Kirim CV_* ke Jetson, balas STARTED dengan nama berkas hasil"),
    ("Jetson", "YOLO segmentasi (TensorRT INT8) atau OpenCV klasik; hitung luas, keliling, sirkularitas"),
    ("Jetson", "Kirim CV_RESULT (citra beranotasi + JSON statistik) atau CV_FAILED"),
    ("Browser", "Polling /api/analysis/status sampai selesai, tampilkan citra dan tabel statistik"),
    ("Pengguna", "Simpan hasil ke dataset atau buat laporan Word/Excel/PPT"),
])

flow("p6_dataset", "Proses 6. Pengelolaan dataset dan sinkronisasi Jetson", [
    ("Pengguna", "Membuat folder, mengunggah, mengganti nama, menghapus, atau mengunduh zip / format YOLO"),
    ("VPS", "Simpan berkas di static/datasets/<id> dan metadata di PostgreSQL"),
    ("Jetson", "vps_syncer berkala: unggah dataset lokal yang belum ada di VPS (token Edge)"),
    ("Jetson", "Unduh berkas VPS yang belum ada di Jetson (indeks /vps/sync-index)"),
    ("VPS", "Penghapusan folder/gambar dikirim juga ke Jetson (PURGE_DATASET_FILES)"),
    ("Browser", "Tanda sinkron (.synced) menunjukkan berkas sudah melewati pipa Edge-VPS"),
])

flow("p7_failsafe", "Proses 7. Fail-safe watchdog koneksi", [
    ("VPS", "Kirim PING ke Jetson setiap 1 detik"),
    ("Jetson", "Catat waktu pesan terakhir dari VPS"),
    ("Jetson", "Tidak ada pesan > 3 detik (WATCHDOG_TIMEOUT)?", "q", "Normal, lanjut"),
    ("CNC/Kamera", "Kirim feed hold (!) ke GRBL: motor berhenti, sisa gerak dibuang"),
    ("Jetson", "Sambung ulang WebSocket ke VPS"),
    ("Pengguna", "Perintah berikutnya melepas hold dengan soft reset; motor hanya menjalankan perintah baru"),
])

flow("p8_admin", "Proses 8. Administrasi sistem", [
    ("Admin", "Login sebagai Admin, tab Admin Control terbuka"),
    ("Admin", "Kelola operator: ubah peran, reset password, hapus; lihat status online dan login terakhir"),
    ("Admin", "Kelola room: jadikan Pilot/Spectator/Antrean, keluarkan (kick)"),
    ("Admin", "Atur kamera (shutter, ISO, Default = eksposur otomatis), CNC (feed, backlash, akselerasi), soft limit, ambang AI"),
    ("Admin", "Bus hardware on/off (fail-safe), restart Edge, set posisi, purge cache / seluruh dataset, ekspor cadangan"),
    ("VPS", "Simpan setelan di PostgreSQL dan teruskan ke Jetson lewat hardware_commands"),
])

flow("p9_laporan", "Proses 9. Dokumentasi dan laporan", [
    ("Browser", "Setiap aksi penting dicatat ke log aktivitas (POST /api/logs)"),
    ("Pengguna", "Tab Documentation: cari dan saring log, pilih folder dataset"),
    ("VPS", "Susun laporan Word / Excel / PowerPoint berisi metadata, mode akuisisi, thumbnail, statistik"),
    ("Pengguna", "Unduh laporan untuk arsip penelitian"),
])
print("ok", sorted(os.listdir(OUT)))
