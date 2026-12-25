# VruzyPro

Paket sumber VruzyPro untuk diunggah ke GitHub.

## Catatan penting

VruzyPro saat ini adalah aplikasi Python dengan dashboard web lokal yang dirancang untuk dijalankan di Termux/lingkungan Linux. ZIP ini **belum merupakan APK Android**. Workflow GitHub Actions hanya memeriksa sintaks Python dan tidak membuat APK.

## Menjalankan di Termux

1. Pasang Termux, lalu jalankan:

   ```bash
   pkg update -y && pkg upgrade -y
   pkg install python tesseract iputils termux-api -y
   ```

2. Masuk ke folder tempat `VruzyPro.py` disimpan, lalu pasang dependensi:

   ```bash
   pip install -r requirements.txt
   ```

3. Jalankan:

   ```bash
   python VruzyPro.py
   ```

Fitur tertentu membutuhkan aplikasi Termux:API terpasang di Android dan izin yang sesuai. Beberapa fitur jaringan juga bergantung pada izin dan kemampuan perangkat.

## Unggah ke GitHub

1. Ekstrak ZIP ini.
2. Buat repository baru bernama `VruzyPro` (atau gunakan repository yang sudah ada).
3. Pilih **Add file → Upload files**.
4. Unggah isi folder hasil ekstrak, lalu pilih **Commit changes**.

## Keamanan

Jangan unggah database operasional, backup database, file kunci enkripsi, kata sandi, token, atau data pelanggan ke repository publik. Gunakan repository privat bila kode berisi konfigurasi internal.
