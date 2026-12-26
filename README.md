# VruzyPro 3.0 — Premium Technician Suite

Fondasi aplikasi Android standalone berbasis Kotlin + WebView, dengan UI lokal offline-first.

## Modul yang sudah berfungsi
- Dashboard ringkasan.
- CRUD data pelanggan (nama, kontak, alamat, layanan, status, catatan).
- CRUD SPK/work order (keluhan, teknisi, prioritas, status, hasil pekerjaan).
- Inventaris aset jaringan (router, ONU, ODC, ODP, switch, access point).
- Laporan ringkas dan berbagi teks melalui Android share sheet.
- Backup dan pemulihan JSON dengan validasi struktur dasar.
- Informasi model perangkat dan status koneksi Android melalui bridge native.

## Belum diimplementasikan (tidak disimulasikan)
- OCR kamera/dokumen dan ekstraksi teks.
- Ping ICMP, traceroute, LAN discovery, throughput test.
- Integrasi API/server pelanggan, sinkronisasi cloud, autentikasi multi-user.
- Relasi topologi ODC → ODP → ONU dan integrasi router vendor.
- Database SQLite terenkripsi; data saat ini disimpan di localStorage WebView.

## Build
Gunakan Android Studio dengan Gradle 8.9+ dan JDK 17, atau GitHub Actions workflow `.github/workflows/android-apk.yml`.

```bash
gradle :app:assembleDebug
```

APK debug: `app/build/outputs/apk/debug/app-debug.apk`.

## Catatan keamanan/data
Data disimpan lokal pada WebView. Buat backup JSON sebelum menghapus data aplikasi atau memasang ulang. Jangan memasukkan password router atau kredensial sensitif ke catatan pelanggan.
