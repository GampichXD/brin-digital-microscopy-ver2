# Hasil Newman

132 request, 286 pemeriksaan, 0 request gagal. Waktu respons rata-rata 134 ms, median 75 ms, maks 838 ms.

| Kelompok | Request | Lolos | Rata-rata (ms) | Maks (ms) |
|---|---|---|---|---|
| 01 Publik dan login | 5 | 5/5 | 409 | 838 |
| 02 Akun operator uji | 10 | 10/10 | 354 | 826 |
| 03 Tanpa token ditolak (401) | 56 | 56/56 | 96 | 651 |
| 04 Operator ditolak di fitur admin (403) | 18 | 18/18 | 85 | 299 |
| 05 Siklus folder dataset | 21 | 21/21 | 136 | 579 |
| 06 Baca status dan konfigurasi | 7 | 7/7 | 90 | 184 |
| 07 Analisis citra | 4 | 4/4 | 92 | 130 |
| 08 Validasi input ditolak (422/400) | 7 | 7/7 | 69 | 85 |
| 09 Bersihkan akun uji | 4 | 4/4 | 221 | 464 |

## Per request

| Kelompok | Request | Metode | Status | Waktu (ms) | Lolos |
|---|---|---|---|---|---|
| 01 Publik dan login | Halaman web (frontend) | GET | 200 | 528 | ya |
| 01 Publik dan login | Versi build | GET | 200 | 75 | ya |
| 01 Publik dan login | Statistik telemetri | GET | 200 | 80 | ya |
| 01 Publik dan login | Login password salah | POST | 401 | 524 | ya |
| 01 Publik dan login | Login admin | POST | 200 | 838 | ya |
| 02 Akun operator uji | Registrasi operator | POST | 201 | 451 | ya |
| 02 Akun operator uji | Registrasi username kembar | POST | 400 | 76 | ya |
| 02 Akun operator uji | Login operator | POST | 200 | 526 | ya |
| 02 Akun operator uji | Daftar operator (admin) | GET | 200 | 77 | ya |
| 02 Akun operator uji | Ganti password, password lama salah | PUT | 401 | 453 | ya |
| 02 Akun operator uji | Ganti password sendiri | PUT | 200 | 826 | ya |
| 02 Akun operator uji | Login dengan password baru | POST | 200 | 471 | ya |
| 02 Akun operator uji | Ubah peran operator (admin) | PUT | 200 | 98 | ya |
| 02 Akun operator uji | Ubah peran, ID tidak ada | PUT | 404 | 62 | ya |
| 02 Akun operator uji | Reset password operator (admin) | PUT | 200 | 503 | ya |
| 03 Tanpa token ditolak (401) | Daftar operator tanpa token | GET | 401 | 180 | ya |
| 03 Tanpa token ditolak (401) | Ubah peran operator tanpa token | PUT | 401 | 109 | ya |
| 03 Tanpa token ditolak (401) | Hapus operator tanpa token | DELETE | 401 | 103 | ya |
| 03 Tanpa token ditolak (401) | Reset password tanpa token | PUT | 401 | 55 | ya |
| 03 Tanpa token ditolak (401) | Ganti password sendiri tanpa token | PUT | 401 | 59 | ya |
| 03 Tanpa token ditolak (401) | Buat folder dataset tanpa token | POST | 401 | 69 | ya |
| 03 Tanpa token ditolak (401) | Daftar folder dataset tanpa token | GET | 401 | 62 | ya |
| 03 Tanpa token ditolak (401) | Ubah folder dataset tanpa token | PUT | 401 | 238 | ya |
| 03 Tanpa token ditolak (401) | Hapus folder dataset tanpa token | DELETE | 401 | 95 | ya |
| 03 Tanpa token ditolak (401) | Tambah jumlah gambar tanpa token | PUT | 401 | 107 | ya |
| 03 Tanpa token ditolak (401) | Daftar gambar folder tanpa token | GET | 401 | 116 | ya |
| 03 Tanpa token ditolak (401) | Unggah file ke folder tanpa token | POST | 401 | 94 | ya |
| 03 Tanpa token ditolak (401) | Unduh satu file tanpa token | GET | 401 | 112 | ya |
| 03 Tanpa token ditolak (401) | Hapus gambar tanpa token | DELETE | 401 | 190 | ya |
| 03 Tanpa token ditolak (401) | Unduh folder (zip) tanpa token | GET | 401 | 61 | ya |
| 03 Tanpa token ditolak (401) | Putar video tanpa token | GET | 401 | 121 | ya |
| 03 Tanpa token ditolak (401) | Info penyimpanan tanpa token | GET | 401 | 60 | ya |
| 03 Tanpa token ditolak (401) | Indeks sinkronisasi tanpa token | GET | 401 | 59 | ya |
| 03 Tanpa token ditolak (401) | Ekspor semua dataset tanpa token | GET | 401 | 65 | ya |
| 03 Tanpa token ditolak (401) | Purge cache tanpa token | DELETE | 401 | 56 | ya |
| 03 Tanpa token ditolak (401) | Purge all tanpa token | DELETE | 401 | 55 | ya |
| 03 Tanpa token ditolak (401) | Konfigurasi sistem tanpa token | GET | 401 | 66 | ya |
| 03 Tanpa token ditolak (401) | Konfigurasi AI tanpa token | PUT | 401 | 58 | ya |
| 03 Tanpa token ditolak (401) | Default Auto Gather tanpa token | PUT | 401 | 59 | ya |
| 03 Tanpa token ditolak (401) | Reset konfigurasi tanpa token | POST | 401 | 57 | ya |
| 03 Tanpa token ditolak (401) | Aksi admin room tanpa token | POST | 401 | 56 | ya |
| 03 Tanpa token ditolak (401) | Gerak motor tanpa token | POST | 401 | 60 | ya |
| 03 Tanpa token ditolak (401) | Homing motor tanpa token | POST | 401 | 65 | ya |
| 03 Tanpa token ditolak (401) | Unlock motor tanpa token | POST | 401 | 62 | ya |
| 03 Tanpa token ditolak (401) | Set posisi motor tanpa token | POST | 401 | 67 | ya |
| 03 Tanpa token ditolak (401) | Restart Edge tanpa token | POST | 401 | 59 | ya |
| 03 Tanpa token ditolak (401) | Pengaturan kamera tanpa token | POST | 401 | 60 | ya |
| 03 Tanpa token ditolak (401) | Kalibrasi flat/dark tanpa token | POST | 401 | 353 | ya |
| 03 Tanpa token ditolak (401) | Pengaturan CNC tanpa token | POST | 401 | 69 | ya |
| 03 Tanpa token ditolak (401) | Soft limit CNC tanpa token | POST | 401 | 651 | ya |
| 03 Tanpa token ditolak (401) | Mulai grid scan tanpa token | POST | 401 | 164 | ya |
| 03 Tanpa token ditolak (401) | Status scan tanpa token | GET | 401 | 101 | ya |
| 03 Tanpa token ditolak (401) | Batalkan scan tanpa token | POST | 401 | 108 | ya |
| 03 Tanpa token ditolak (401) | Hapus hasil sesi scan tanpa token | DELETE | 401 | 105 | ya |
| 03 Tanpa token ditolak (401) | Retake tile tanpa token | POST | 401 | 56 | ya |
| 03 Tanpa token ditolak (401) | Mulai stitching tanpa token | POST | 401 | 64 | ya |
| 03 Tanpa token ditolak (401) | Status stitching tanpa token | GET | 401 | 79 | ya |
| 03 Tanpa token ditolak (401) | Tempatkan tile (unggah) tanpa token | POST | 401 | 58 | ya |
| 03 Tanpa token ditolak (401) | Tempatkan tile dari dataset tanpa token | POST | 401 | 58 | ya |
| 03 Tanpa token ditolak (401) | Tempatkan satu folder tanpa token | POST | 401 | 56 | ya |
| 03 Tanpa token ditolak (401) | Hardware bus tanpa token | POST | 401 | 58 | ya |
| 03 Tanpa token ditolak (401) | Unggah citra analisis tanpa token | POST | 401 | 62 | ya |
| 03 Tanpa token ditolak (401) | Jalankan alat analisis tanpa token | POST | 401 | 63 | ya |
| 03 Tanpa token ditolak (401) | Status analisis tanpa token | GET | 401 | 91 | ya |
| 03 Tanpa token ditolak (401) | Buat laporan tanpa token | POST | 401 | 81 | ya |
| 03 Tanpa token ditolak (401) | Lihat log tanpa token | GET | 401 | 62 | ya |
| 03 Tanpa token ditolak (401) | Tulis log tanpa token | POST | 401 | 70 | ya |
| 03 Tanpa token ditolak (401) | Hapus semua log tanpa token | DELETE | 401 | 54 | ya |
| 03 Tanpa token ditolak (401) | Daftar folder dengan JWT palsu | GET | 401 | 62 | ya |
| 03 Tanpa token ditolak (401) | Purge all dengan JWT palsu | DELETE | 401 | 57 | ya |
| 03 Tanpa token ditolak (401) | Indeks sinkron dengan token edge salah | GET | 401 | 77 | ya |
| 04 Operator ditolak di fitur admin (403) | Daftar operator sebagai operator | GET | 403 | 80 | ya |
| 04 Operator ditolak di fitur admin (403) | Ubah peran operator sebagai operator | PUT | 403 | 64 | ya |
| 04 Operator ditolak di fitur admin (403) | Hapus operator sebagai operator | DELETE | 403 | 79 | ya |
| 04 Operator ditolak di fitur admin (403) | Reset password sebagai operator | PUT | 403 | 64 | ya |
| 04 Operator ditolak di fitur admin (403) | Ekspor semua dataset sebagai operator | GET | 403 | 299 | ya |
| 04 Operator ditolak di fitur admin (403) | Purge cache sebagai operator | DELETE | 403 | 65 | ya |
| 04 Operator ditolak di fitur admin (403) | Purge all sebagai operator | DELETE | 403 | 81 | ya |
| 04 Operator ditolak di fitur admin (403) | Konfigurasi AI sebagai operator | PUT | 403 | 76 | ya |
| 04 Operator ditolak di fitur admin (403) | Default Auto Gather sebagai operator | PUT | 403 | 70 | ya |
| 04 Operator ditolak di fitur admin (403) | Reset konfigurasi sebagai operator | POST | 403 | 63 | ya |
| 04 Operator ditolak di fitur admin (403) | Aksi admin room sebagai operator | POST | 403 | 65 | ya |
| 04 Operator ditolak di fitur admin (403) | Set posisi motor sebagai operator | POST | 403 | 61 | ya |
| 04 Operator ditolak di fitur admin (403) | Restart Edge sebagai operator | POST | 403 | 71 | ya |
| 04 Operator ditolak di fitur admin (403) | Kalibrasi flat/dark sebagai operator | POST | 403 | 63 | ya |
| 04 Operator ditolak di fitur admin (403) | Pengaturan CNC sebagai operator | POST | 403 | 64 | ya |
| 04 Operator ditolak di fitur admin (403) | Soft limit CNC sebagai operator | POST | 403 | 131 | ya |
| 04 Operator ditolak di fitur admin (403) | Hardware bus sebagai operator | POST | 403 | 74 | ya |
| 04 Operator ditolak di fitur admin (403) | Hapus semua log sebagai operator | DELETE | 403 | 68 | ya |
| 05 Siklus folder dataset | Buat folder dataset | POST | 201 | 353 | ya |
| 05 Siklus folder dataset | Buat folder dengan nama kembar | POST | 400 | 82 | ya |
| 05 Siklus folder dataset | Daftar folder dataset | GET | 200 | 130 | ya |
| 05 Siklus folder dataset | Ubah nama folder | PUT | 200 | 75 | ya |
| 05 Siklus folder dataset | Unggah gambar ke folder | POST | 200 | 115 | ya |
| 05 Siklus folder dataset | Daftar gambar folder | GET | 200 | 74 | ya |
| 05 Siklus folder dataset | Unduh satu gambar | GET | 200 | 83 | ya |
| 05 Siklus folder dataset | Unduh file yang tidak ada | GET | 404 | 64 | ya |
| 05 Siklus folder dataset | Path traversal saat unduh | GET | 404 | 60 | ya |
| 05 Siklus folder dataset | Unduh folder sebagai zip | GET | 200 | 71 | ya |
| 05 Siklus folder dataset | Unduh zip dengan token di URL | GET | 200 | 227 | ya |
| 05 Siklus folder dataset | Unduh zip format YOLO | GET | 200 | 75 | ya |
| 05 Siklus folder dataset | Putar video yang tidak ada | GET | 404 | 96 | ya |
| 05 Siklus folder dataset | Buat laporan Word | POST | 200 | 579 | ya |
| 05 Siklus folder dataset | Buat laporan Excel | POST | 200 | 151 | ya |
| 05 Siklus folder dataset | Buat laporan PowerPoint | POST | 200 | 244 | ya |
| 05 Siklus folder dataset | Tambah jumlah gambar (0) | PUT | 200 | 84 | ya |
| 05 Siklus folder dataset | Hapus gambar, nama berbahaya | DELETE | 400 | 71 | ya |
| 05 Siklus folder dataset | Hapus gambar | DELETE | 200 | 87 | ya |
| 05 Siklus folder dataset | Hapus folder dataset | DELETE | 200 | 79 | ya |
| 05 Siklus folder dataset | Hapus folder yang sudah dihapus | DELETE | 404 | 64 | ya |
| 06 Baca status dan konfigurasi | Info penyimpanan | GET | 200 | 64 | ya |
| 06 Baca status dan konfigurasi | Indeks sinkronisasi | GET | 200 | 184 | ya |
| 06 Baca status dan konfigurasi | Konfigurasi sistem | GET | 200 | 70 | ya |
| 06 Baca status dan konfigurasi | Status scan | GET | 200 | 75 | ya |
| 06 Baca status dan konfigurasi | Status stitching | GET | 200 | 70 | ya |
| 06 Baca status dan konfigurasi | Tulis log aktivitas | POST | 200 | 79 | ya |
| 06 Baca status dan konfigurasi | Lihat log aktivitas | GET | 200 | 87 | ya |
| 07 Analisis citra | Unggah citra untuk analisis | POST | 200 | 130 | ya |
| 07 Analisis citra | Jalankan Sobel | POST | 200 | 80 | ya |
| 07 Analisis citra | Alat analisis tidak dikenal | POST | 400 | 76 | ya |
| 07 Analisis citra | Status analisis | GET | 200 | 81 | ya |
| 08 Validasi input ditolak (422/400) | Gerak motor tanpa body | POST | 422 | 66 | ya |
| 08 Validasi input ditolak (422/400) | Grid scan tanpa body | POST | 422 | 66 | ya |
| 08 Validasi input ditolak (422/400) | Soft limit dengan tipe salah | POST | 422 | 61 | ya |
| 08 Validasi input ditolak (422/400) | Pengaturan kamera tanpa body | POST | 422 | 66 | ya |
| 08 Validasi input ditolak (422/400) | Hapus sesi scan, ID tidak sah | DELETE | 400 | 85 | ya |
| 08 Validasi input ditolak (422/400) | Kalibrasi flat/dark, mode salah | POST | 422 | 77 | ya |
| 08 Validasi input ditolak (422/400) | Laporan, format tidak dikenal | POST | 404 | 65 | ya |
| 09 Bersihkan akun uji | Login operator dengan password reset | POST | 200 | 464 | ya |
| 09 Bersihkan akun uji | Hapus operator uji (admin) | DELETE | 200 | 301 | ya |
| 09 Bersihkan akun uji | Login operator yang sudah dihapus | POST | 401 | 61 | ya |
| 09 Bersihkan akun uji | Token operator yang dihapus ditolak | GET | 401 | 58 | ya |
