#!/usr/bin/env python3
# RouterManager Ultimate Network Analyzer Edition - Termux local dashboard
# Customer data is stored locally in SQLite. Import only authorized ERPRO exports.
import csv, errno, hashlib, hmac, io, ipaddress, json, os, re, shutil, socket, sqlite3, subprocess, sys, tempfile, threading, time, webbrowser, struct, ssl
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from urllib.parse import urlparse

HOST, PORT = '127.0.0.1', 8765
ALLOWED_HOSTS = {f'127.0.0.1:{PORT}', f'localhost:{PORT}'}
MAX_BODY = 5_000_000
# Reuse an existing RouterManager database when this upgraded script is run
# from Downloads instead of the original Termux working directory.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_ANDROID_DATA_DIR = os.environ.get('VRUZY_DATA_DIR')

if _ANDROID_DATA_DIR:
    os.makedirs(_ANDROID_DATA_DIR, exist_ok=True)
    DB = os.path.join(_ANDROID_DATA_DIR, 'router_manager.db')
else:
    _DB_CANDIDATES = [
        os.path.join(_SCRIPT_DIR, 'router_manager.db'),
        os.path.expanduser('~/router_manager.db'),
        os.path.expanduser('~/storage/downloads/router_manager.db'),
        os.path.expanduser('~/storage/shared/Download/router_manager.db'),
        os.path.expanduser('~/storage/shared/Downloads/router_manager.db'),
    ]
    DB = next((candidate for candidate in _DB_CANDIDATES if os.path.isfile(candidate)), _DB_CANDIDATES[0])
ERPRO_COMPONENT = 'id.artcak.erpro/com.artcak.mki.SplashScreenActivity'
ROUTERS = {
    'router1': {'name': 'Router Utama', 'ip': '192.168.1.1'},
    'router2': {'name': 'Router Kedua', 'ip': '192.168.101.1'},
}
COMMON_GATEWAYS = ('192.168.1.1', '192.168.0.1', '192.168.100.1', '192.168.101.1',
                   '192.168.18.1', '192.168.8.1', '10.0.0.1')
STATUSES = {'ONLINE', 'LOS MERAH', 'NO INTERNET', 'OFFLINE', 'UNKNOWN'}

HTML = r'''<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VruzyPro</title><style>
/* ===== Tema Putih & Hitam. Ubah warna cukup di :root ===== */
:root{color-scheme:light;--putih:#fff;--hitam:#000;--latar:#f5f5f5;--garis:#ddd;--abu:#666;--text:#000;--muted:#666;--line:#ddd}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;min-height:100vh;background:var(--latar);color:var(--hitam);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1100px;margin:0 auto;padding:14px;min-width:0}
h3{font-size:17px;margin:18px 0 10px}p,.s,.net-hint{color:var(--abu)}.s,.net-hint{font-size:12px}
.eyebrow,.hero-art,.hero:after{display:none}
hr{border:0;border-top:1px solid var(--garis);margin:18px 0}

/* Menu atas */
nav{position:sticky;top:0;z-index:10;display:flex;gap:6px;padding:8px;overflow-x:auto;background:var(--putih);border-bottom:1px solid var(--garis)}
nav button{flex:1 0 66px;display:flex;flex-direction:column;align-items:center;gap:4px;font-size:11px;border-color:transparent!important}
nav button.on{background:var(--hitam);color:var(--putih)}
.nav-icon,.net-head svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}

/* Kartu */
.hero,.pane,.net-panel,.stats>div,.analyzer-tool,.net-profile,.net-metric,.net-host-card,#scan,.vinfo div{background:var(--putih);border:1px solid var(--garis);border-radius:16px;padding:16px}
.hero{margin-bottom:14px}.hero h1{margin:0;font-size:24px}.hero p{margin:4px 0 0}
.live{font-size:11px;font-weight:700;border:1px solid var(--hitam);border-radius:99px;padding:4px 12px}
.live i{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--hitam);margin-right:4px}
.pane{margin:12px 0}
summary{cursor:pointer;font-weight:700;list-style:none}summary::-webkit-details-marker{display:none}
summary:after{content:"+";float:right;font-size:18px;line-height:1}details[open]>summary:after{content:"−"}details[open]>summary{margin-bottom:12px}

/* Tombol: halus, membal, dan bergelombang saat diketuk */
button,.btn{position:relative;overflow:hidden;isolation:isolate;cursor:pointer;min-height:46px;padding:11px 18px;border:1.5px solid var(--hitam);border-radius:14px;background:var(--putih);color:var(--hitam);font:600 13px/1.3 inherit;font-family:inherit;text-align:center;text-decoration:none;box-shadow:0 2px 6px rgba(0,0,0,.08);-webkit-tap-highlight-color:transparent;touch-action:manipulation;user-select:none;transition:transform .25s cubic-bezier(.34,1.56,.64,1),box-shadow .25s,background-color .2s,color .2s}
@media(hover:hover){button:not(:disabled):hover,.btn:hover{transform:translateY(-2px);box-shadow:0 8px 18px rgba(0,0,0,.16)}}
button:not(:disabled):active,.btn:active,button.ditekan:not(:disabled){transform:scale(.94);box-shadow:0 1px 3px rgba(0,0,0,.15);transition-duration:.08s}
button:disabled{opacity:.4;cursor:not-allowed}
.net-primary,.ookla-go,#save,#masterSave,#suLoginBtn,.cat button.on,.net-side-action.active{background:var(--hitam);color:var(--putih)}
.ripple{position:absolute;z-index:-1;border-radius:50%;background:currentColor;opacity:.22;pointer-events:none;transform:scale(0);animation:riak .55s ease-out forwards}
@keyframes riak{to{transform:scale(1);opacity:0}}
:focus-visible{outline:3px solid var(--hitam);outline-offset:2px}

/* Input */
input,select,textarea{width:100%;max-width:100%;min-height:46px;margin:0 0 8px;padding:11px 14px;font-family:inherit;font-size:16px;background:var(--putih);color:var(--hitam);border:1.5px solid var(--garis);border-radius:12px;transition:border-color .2s,box-shadow .2s}
input:focus,select:focus,textarea:focus{outline:0;border-color:var(--hitam);box-shadow:0 0 0 3px rgba(0,0,0,.1)}
input[type=checkbox],input[type=radio]{width:auto;min-height:0;accent-color:#000}
input[type=range]{accent-color:#000}
textarea{resize:vertical}

/* Susunan */
.row,.net-actions,.acts{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.row>*,.net-actions>*{flex:1 1 140px;min-width:0;margin-bottom:0}
.acts>*{min-height:38px;padding:7px 12px;font-size:12px}
.stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0}
#suApp .stats{grid-template-columns:repeat(3,minmax(0,1fr))}
.stats b{display:block;font-size:28px}
.net-layout,.net-workspace,.net-list{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.net-action-sidebar,#odcList,#vlanList{display:none}
.net-head,.net-host-top,.net-item,.net-result-heading,.analyzer-tool-top,.analyzer-group-title,.ookla-top{display:flex;align-items:center;justify-content:space-between;gap:10px}
.net-head{justify-content:flex-start}
.net-grid,.all-tools,.analyzer-tool-grid,.net-quickbar,.analyzer-toolbar,.vinfo{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}
.cat,.items{display:grid;gap:8px;margin:10px 0}.cat{grid-template-columns:repeat(auto-fit,minmax(78px,1fr))}
.cat button{padding:10px 4px;font-size:12px}.items button{text-align:left}
.net-form-row{display:grid;grid-template-columns:1fr auto;gap:8px}
.net-metric span,.vinfo small{display:block;color:var(--abu);font-size:11px}.net-metric b,.vinfo b{font-size:18px;overflow-wrap:anywhere}
.net-item{border:1px solid var(--garis);border-radius:12px;padding:10px 12px}
.net-host-numbers{display:flex;flex-wrap:wrap;gap:12px;font-size:11px;color:var(--abu)}
.net-tag,.analyzer-count{border:1px solid var(--hitam);border-radius:99px;padding:3px 9px;font-size:10px;font-weight:700}
.net-tag.warn{border-style:dashed}.net-tag.good{background:var(--hitam);color:var(--putih)}
.net-plot{width:100%;height:38px;filter:grayscale(1) brightness(0)}
pre,.net-status,.net-output{white-space:pre-wrap;overflow:auto;overflow-wrap:anywhere;background:var(--latar);border:1px solid var(--garis);border-radius:12px;padding:12px;font-size:12px}
.net-output{max-height:320px}

/* Tes kecepatan */
.ookla-brand{font-weight:900;letter-spacing:.1em}.ookla-live{font-size:11px;font-weight:700}
.ookla-main{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;align-items:center}
.ookla-gauge-wrap{position:relative;max-width:340px;width:100%;margin:auto}.ookla-gauge{width:100%;display:block}
.gauge-track,.gauge-progress{fill:none;stroke-width:13;stroke-linecap:round}.gauge-track{stroke:#e5e5e5}
.gauge-progress{stroke:#000;stroke-dasharray:393;stroke-dashoffset:393;transition:stroke-dashoffset .7s ease}
.ookla-reading{position:absolute;inset:auto 0 3%;display:flex;flex-direction:column;align-items:center}
.ookla-reading strong{font-size:48px;line-height:1}
.ookla-stats{display:grid;gap:8px}.ookla-stat{display:flex;justify-content:space-between;align-items:center;gap:8px;border:1px solid var(--garis);border-radius:12px;padding:10px}
.ookla-stat b{font-size:20px}.ookla-dot{width:8px;height:8px;border-radius:50%;background:#000}
.ookla-server{display:flex;gap:8px;margin:12px 0}.ookla-server>div{flex:1;min-width:0;border:1px solid var(--garis);border-radius:12px;padding:10px}
.ookla-server small,.ookla-server b{display:block;overflow-wrap:anywhere}
.ookla-bottom{display:flex;flex-direction:column;align-items:center;gap:10px}
.ookla-go{width:92px;height:92px;border-radius:50%;font-size:20px;font-weight:900}

/* Tabel & status */
table{width:100%;border-collapse:collapse;background:var(--putih);font-size:12px}
th{background:var(--hitam);color:var(--putih);text-align:left}
th,td{padding:10px 8px;border-bottom:1px solid var(--garis);vertical-align:top;overflow-wrap:anywhere}
td small{display:block;color:var(--abu)}
.ONLINE,.LOS-MERAH,.NO-INTERNET,.OFFLINE{font-weight:800}
.LOS-MERAH{text-decoration:underline;text-decoration-thickness:2px}

/* Peta, dialog, notifikasi */
#suMap{border:1px solid var(--garis);border-radius:14px;filter:grayscale(1)}
dialog{width:min(680px,94vw);max-height:90vh;overflow:auto;padding:20px;border:1.5px solid var(--hitam);border-radius:18px;background:var(--putih);color:var(--hitam)}
dialog::backdrop{background:rgba(0,0,0,.55)}
.toast{position:fixed;z-index:999;left:50%;bottom:24px;transform:translateX(-50%);width:max-content;max-width:90vw;padding:12px 18px;border-radius:12px;background:var(--hitam);color:var(--putih);white-space:pre-line}
.toast:not(.ok){border:2px dashed var(--putih)}

@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.ripple{display:none}}
</style></head><body>
<nav>
<button data-tab="data" class="on"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/></svg>Data</button>
<button data-tab="input"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5"/><path d="M4 17v3h16v-3"/></svg>Impor</button>
<button data-tab="net"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9a12 12 0 0 1 16 0M7 12a8 8 0 0 1 10 0m-7 3a3 3 0 0 1 4 0"/><path d="M12 19h.01"/></svg>Modem</button>
<button data-tab="netmon"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h4l2-6 4 12 2-6h6"/><path d="M3 4v16h18"/></svg>NetMon</button>
<button data-tab="tools"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/><circle cx="8" cy="7" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="10" cy="17" r="2"/></svg>Tools</button>
<button data-tab="super"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 20 7v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7z"/><path d="m8.5 12 2.3 2.3 4.8-5"/></svg>Super</button>
<button id="erpro"><svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 7h6M8 12h8M8 16h5"/></svg>ERPRO</button>
</nav>
<main>
<header class="hero"><div class="hero-copy"><div class="eyebrow">NETWORK OPERATIONS CENTER</div><h1>VruzyPro</h1><p>Customer operations · Network intelligence · Field service</p><div class="live" style="display:inline-block;margin-top:14px"><i></i> LOCAL SYSTEM</div></div><div class="hero-art" role="img" aria-label="Ilustrasi jaringan ODC, ODP, dan pelanggan"><svg viewBox="0 0 260 150" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="netg" x1="0" x2="1"><stop stop-color="#2563eb"/><stop offset="1" stop-color="#10b981"/></linearGradient></defs><path d="M35 75 128 30 224 75M35 75l93 48 96-48M128 30v93" stroke="url(#netg)" stroke-width="3" fill="none" stroke-linecap="round" stroke-dasharray="5 6"/><rect x="8" y="57" width="54" height="36" rx="10" fill="#eaf2ff" stroke="#9bbcf0"/><rect x="101" y="12" width="54" height="36" rx="10" fill="#eafbf4" stroke="#85d7b5"/><rect x="198" y="57" width="54" height="36" rx="10" fill="#eaf2ff" stroke="#9bbcf0"/><rect x="101" y="105" width="54" height="36" rx="10" fill="#f1f5f9" stroke="#cbd5e1"/><g fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round"><path d="M24 68h22M24 75h22M24 82h14"/><path d="M117 23h22M117 30h22M117 37h14"/><path d="M211 68h28M211 75h28M211 82h16"/><path d="M117 116h22M117 123h22M117 130h14"/></g><g fill="#10b981"><circle cx="35" cy="75" r="4"/><circle cx="128" cy="30" r="4"/><circle cx="224" cy="75" r="4"/><circle cx="128" cy="123" r="4"/></g></svg></div></header>
<section id="data"><div class="stats"><div>Pelanggan<b id="total">0</b></div><div>Gangguan<b id="issues">0</b></div></div>
<input id="q" placeholder="Cari nama, ID, alamat, HP…"><select id="f"><option value="">Semua status</option><option>LOS MERAH</option><option>NO INTERNET</option><option>OFFLINE</option><option>ONLINE</option><option>UNKNOWN</option></select>
<div class="row"><button id="daily"> Laporan harian</button><button data-go="input"> Impor</button><button data-go="net"> Modem</button></div><details class="pane"><summary>⏰ Pekerjaan belum selesai lebih dari 1 hari</summary><div id="late"></div></details><details class="pane"><summary> Statistik operasional 30 hari terakhir</summary><div id="stats"></div>
</details><details class="pane"><summary> Pencadangan dan pemulihan basis data</summary><div class="row"><button id="bak">Backup</button></div><input type="file" id="resfile" accept=".db"><button id="res">Restore</button></details><p id="auto"></p><table><thead><tr><th>Identitas pelanggan</th><th>Status layanan</th><th>Pembaruan terakhir</th></tr></thead><tbody id="rows"></tbody></table></section>
<section id="input" hidden><h3>Impor rekap pekerjaan dari Excel</h3><input id="team" value="Adam &amp; Prasetyo" placeholder="Tim pelaksana (kosong = semua)"><textarea id="paste" rows="5" placeholder="Salin baris di Excel, lalu tempel di sini"></textarea><button id="pimp">Proses data tim</button><h3>Pembacaan dokumen SPK</h3><input type="file" id="shots" accept="image/*" multiple><button id="read">Ekstrak data dari gambar</button><p id="msg"></p>
<h3>Formulir data pelanggan</h3><input id="id" placeholder="No. pelanggan (wajib)"><input id="name" placeholder="Nama (wajib)"><input id="phone" placeholder="No. HP"><input id="address" placeholder="Alamat"><input id="area" placeholder="Area"><textarea id="note" placeholder="Kendala"></textarea><div class="row"><button id="save">Simpan data pelanggan</button><button id="clear">Reset formulir</button></div>
<h3>Impor dan ekspor data CSV</h3><input type="file" id="csv" accept=".csv"><div class="row"><button id="imp">Impor data CSV</button><button id="exp">Ekspor data CSV</button></div></section>
<section id="net" hidden><h3>Informasi modem dan jaringan Wi-Fi</h3><div id="scan">Memindai…</div></section>

<section id="tools" hidden>
<div class="eyebrow">PUSAT OPERASIONAL JARINGAN</div><h3>Perangkat Operasional dan Diagnostik</h3>
<p class="s">Pemeriksaan dan tindakan aman. Perubahan data hanya dilakukan setelah kamu menekan tombol Simpan.</p>
<div class="net-layout">
<div class="net-panel wide"><h3>1. Integritas dan Kesehatan Sistem</h3><p class="s">Cek integritas database, kelengkapan tabel inti, dan kesiapan paket Termux.</p>
<div class="net-actions"><button id="toolHealth" class="net-primary">Jalankan pemeriksaan sistem</button><button id="toolBackup">Buat cadangan dan verifikasi</button></div><div id="toolHealthOut" class="net-status">Belum diperiksa.</div></div>
<div class="net-panel wide"><h3>2. Validasi dan Kualitas Data Pelanggan</h3><p class="s">Cari nomor HP ganda, data pelanggan yang belum lengkap, dan data yang tidak diperbarui lebih dari 30 hari.</p>
<div class="net-actions"><button id="toolQuality" class="net-primary">Audit data pelanggan</button><button id="toolQualityCsv">Ekspor hasil audit CSV</button></div><div id="toolQualityOut" class="net-status">Tekan Audit untuk memulai.</div></div>
<div class="net-panel wide"><h3>3. Ekstraksi dan Pemetaan Jalur Fiber ODC–ODP</h3><p class="s">Tempel teks OCR/cuplikan bagian Data ONU. Sistem mencari ODC/ODP, menampilkan hasil, lalu menyimpan ke pelanggan yang dipilih.</p>
<input id="toolFiberCid" placeholder="ID pelanggan (contoh BM12345)"><textarea id="toolFiberText" rows="4" placeholder="Contoh: ODC: BTM014\nODP: A1-007\nSN: ABCD12345"></textarea>
<div class="net-actions"><button id="toolFiberExtract" class="net-primary">Ekstrak kode ODC/ODP</button><button id="toolFiberSave">Simpan ke profil pelanggan</button><button id="toolFiberMap">Periksa pemetaan router dan VLAN</button></div><div id="toolFiberOut" class="net-status">Hasil ekstraksi akan tampil di sini.</div></div>
<div class="net-panel wide"><h3>4. Pengelolaan Kredensial Wi-Fi</h3><p class="s">Tampilkan/sembunyikan, salin, atau hapus hanya kredensial Wi-Fi yang telah kamu simpan sendiri melalui QR.</p>
<div class="net-actions"><button id="toolWifiLoad" class="net-primary">Tampilkan jaringan tersimpan</button></div><div id="toolWifiOut" class="net-list"></div></div>
<div class="net-panel wide"><h3>5. Diagnostik dan Pemeriksaan Jaringan</h3><p class="s">Kalkulator subnet IPv4, uji port perangkat privat pada jaringanmu, dan ekspor hasil pemeriksaan.</p>
<div class="row"><input id="toolCidr" value="192.168.1.10/24" placeholder="IP/CIDR, contoh 192.168.1.10/24"><button id="toolSubnet">Kalkulasi subnet IPv4</button></div><pre id="toolSubnetOut">Hasil subnet akan muncul di sini.</pre>
<div class="row"><input id="toolPortHost" value="192.168.1.1" placeholder="IP privat perangkat"><input id="toolPortNum" type="number" value="80" min="1" max="65535" placeholder="Port"></div>
<div class="net-actions"><button id="toolPortCheck" class="net-primary">Uji koneksi port TCP</button><button id="toolDiagExport">Unduh laporan diagnostik</button></div><div id="toolDiagOut" class="net-status">Belum ada pemeriksaan port.</div></div>
</div></section>
<section id="super" hidden>
<h3>Manajemen Jaringan dan Pelanggan</h3><p class="s">Operasional ISP · ODP · ONU · Teknisi · Insiden · Peta · Laporan</p>
<div class="row"><button id="suRefresh">↻ Refresh</button><button id="suLogout">Keluar akun Super</button></div>
<div id="suLogin" class="pane"><h3>Autentikasi operator</h3><input id="suUser" placeholder="Username" autocomplete="username"><input id="suPass" type="password" placeholder="Password" autocomplete="current-password"><button id="suLoginBtn">Login</button><p id="suLoginMsg" class="s"></p><div id="suFirstSetup" hidden><hr><h3>Buat admin pertama kali</h3><p class="s">Hanya tersedia jika belum ada akun admin. Data aplikasi tidak dihapus.</p><input id="suNewUser" placeholder="Username admin" autocomplete="username"><input id="suNewPass" type="password" placeholder="Password baru (min. 8 karakter)" autocomplete="new-password"><input id="suNewPass2" type="password" placeholder="Ulangi password baru" autocomplete="new-password"><button id="suCreateAdminBtn" type="button">Buat admin</button><p id="suSetupMsg" class="s"></p></div></div>
<div id="suApp" hidden>
<details class="pane" open><summary>PROFIL UTAMA PELANGGAN · satu sumber data untuk seluruh modul</summary>
<p class="s">Pilih pelanggan lama atau isi pelanggan baru. Setelah disimpan, ID pelanggan akan otomatis dipakai pada ONU, koordinat, SPK, dan modul terkait.</p>
<div class="row"><select id="masterPick"><option value="">Pilih pelanggan tersimpan…</option></select><button id="masterLoad">Muat profil pelanggan</button></div>
<div class="row"><input id="masterCid" placeholder="ID pelanggan *"><input id="masterName" placeholder="Nama pelanggan *"></div>
<div class="row"><input id="masterPhone" placeholder="No. HP"><input id="masterArea" placeholder="Area / wilayah"></div>
<div class="row"><input id="masterAddress" placeholder="Alamat pelanggan"><select id="masterStatus"><option>UNKNOWN</option><option>ONLINE</option><option>LOS MERAH</option><option>NO INTERNET</option><option>OFFLINE</option></select></div>
<div class="row"><input id="masterOdc" placeholder="Kode ODC, contoh BTM014"><input id="masterOdp" placeholder="Kode ODP"></div>
<div class="row"><input id="masterRouter" placeholder="Router (otomatis dari VLAN)"><input id="masterVlan" type="number" placeholder="VLAN (otomatis dari ODC)"></div>
<div class="row"><input id="masterOnuSn" placeholder="Serial ONU"><input id="masterRx" type="text" placeholder="RX dBm (opsional)"></div>
<div class="row"><input id="masterLat" type="text" placeholder="Latitude"><input id="masterLon" type="text" placeholder="Longitude"></div>
<div class="row"><button id="masterSave">Simpan dan sinkronkan profil</button><button id="masterClear">Reset formulir</button></div>
<p id="masterMsg" class="s">Data utama menjadi sumber ID pelanggan untuk modul lainnya.</p>
</details>
<div class="stats"><div>SPK aktif<b id="suOpen">0</b></div><div>ODP<b id="suOdpCount">0</b></div><div>Insiden aktif<b id="suInc">0</b></div></div>
<details class="pane" open><summary>EKSTRAKSI OCR DOKUMEN SPK · tinjau hasil sebelum penyimpanan</summary><input type="file" id="suOcrFile" accept="image/*" multiple><div class="row"><button id="suOcrRead">Ekstrak dan tinjau dokumen</button><button id="suOcrSave" disabled>Simpan hasil ekstraksi</button></div><p class="s">Bisa memilih lebih dari satu screenshot untuk SPK yang sama. Gambar diperkecil di HP sebelum dibaca.</p><div id="suOcrReview"></div><pre id="suOcrResult">Pilih screenshot SPK. Belum ada data yang disimpan sebelum kamu menekan Simpan.</pre><details><summary>Teks OCR mentah (untuk pengecekan)</summary><pre id="suOcrRawText">Belum ada teks.</pre></details></details>
<details class="pane" open><summary>INTEGRASI ERPRO · sinkronisasi data clipboard</summary><p class="s">Buka ERPRO, salin teks SPK yang tersedia, lalu kembali dan ambil clipboard. Bagian yang tidak bisa disalin tetap memerlukan OCR/aksesibilitas yang diizinkan. Login ERPRO tidak diminta atau disimpan di sini. Password PPPoE disimpan terenkripsi lokal; akses tampil/salin dibatasi admin dan supervisor.</p><div class="row"><button id="erproOpen"> Buka ERPRO</button><button id="erproClip"> Ambil Clipboard</button></div><textarea id="erproText" rows="7" placeholder="Teks SPK yang disalin dari ERPRO akan muncul di sini. Kamu juga bisa tempel manual."></textarea><div class="row"><button id="erproPreview"> Analisis SPK</button><button id="erproSave" disabled> Simpan SPK</button></div><pre id="erproResult">Belum ada data ERPRO yang dianalisis.</pre><p id="erproStatus" class="s">Belum terhubung. Tombol Buka ERPRO hanya membuka aplikasi; sinkronisasi memakai teks yang kamu pilih untuk disalin.</p><div id="erproHistory"></div></details>
<details class="pane" open><summary>Manajemen teknisi dan akun operator</summary><div class="row"><input id="techName" placeholder="Nama teknisi"><input id="techPhone" placeholder="No. HP"></div><div class="row"><button id="techAdd">Daftarkan teknisi</button></div><div id="techList"></div><hr><div class="row"><input id="userName" placeholder="Username baru"><input id="userPass" type="password" placeholder="Password min. 8 karakter"></div><div class="row"><select id="userRole"><option value="technician">Teknisi</option><option value="supervisor">Supervisor</option><option value="admin">Admin</option></select><select id="userTech"><option value="">Tanpa teknisi</option></select></div><button id="userAdd">Buat akun</button><div id="userList"></div></details>
<details class="pane" open><summary>Inventaris ODP dan lokasi jaringan</summary><div class="row"><input id="odpId" placeholder="Kode ODP"><input id="odpName" placeholder="Nama ODP"></div><div class="row"><input id="odpArea" placeholder="Area"><input id="odpCap" type="number" placeholder="Kapasitas" value="8"></div><div class="row"><input id="odpLat" type="text" placeholder="Latitude"><input id="odpLon" type="text" placeholder="Longitude"></div><button id="odpAdd">Simpan data ODP</button><div id="odpList"></div>
<h3>Inventaris ODC</h3><div class="row"><input id="odcId" placeholder="Kode ODC"><input id="odcName" placeholder="Nama ODC"></div><div class="row"><input id="odcArea" placeholder="Area"><input id="odcLat" type="text" placeholder="Latitude"></div><div class="row"><input id="odcLon" type="text" placeholder="Longitude"><button id="odcAdd">Simpan data ODC</button></div><div id="odcList"></div>
<h3>Pemetaan VLAN dan router</h3><p class="s">Pemetaan ODC → Router → VLAN dari daftar jaringan.</p><div class="pane"><b>Backbone Batam</b><p>BW Batam Switch Port: <b>38</b><br>BW Backup Switch Port: <b>36</b><br>DNS 1: <b>103.88.170.179</b><br>DNS 2: <b>103.88.169.174</b></p></div><div id="vlanList"></div><div class="row"><input id="vlanOdc" placeholder="Kode ODC, contoh BTM014"><input id="vlanRouter" placeholder="Router, contoh Router 2"></div><div class="row"><input id="vlanId" type="number" placeholder="VLAN ID"><input id="vlanArea" placeholder="Nama / area ODC"></div><button id="vlanSave">Simpan pemetaan VLAN</button>
<h3>Koordinat geografis pelanggan</h3><div class="row"><input id="locCid" placeholder="ID pelanggan"><input id="locLat" type="text" placeholder="Latitude"></div><div class="row"><input id="locLon" type="text" placeholder="Longitude"><button id="locSave">Simpan lokasi</button></div><div id="suMap" style="height:300px;background:#f5f5f5;border-radius:10px;margin-top:8px;display:grid;place-items:center">Peta memerlukan koneksi internet untuk memuat OpenStreetMap.</div></details>
<details class="pane" open><summary>Riwayat pengukuran daya optik ONU</summary><div class="row"><input id="readCid" placeholder="ID pelanggan"><input id="readRx" type="text" placeholder="RX dBm, contoh -23.5"></div><div class="row"><input id="readTx" type="text" placeholder="TX dBm (opsional)"><input id="readSn" placeholder="Serial ONU"></div><div class="row"><input id="readOdp" placeholder="Kode ODP"><button id="readSave">Simpan pembacaan</button></div><div id="readingList"></div></details>
<details class="pane" open><summary>Perintah kerja dan penugasan teknisi</summary><div class="row"><input id="jobCid" placeholder="ID pelanggan"><select id="jobType"><option>Gangguan</option><option>Pemasangan</option><option>Maintenance</option><option>Survey</option></select></div><div class="row"><select id="jobPriority"><option>Normal</option><option>Tinggi</option><option>Darurat</option></select><select id="jobTech"><option value="">Belum ditugaskan</option></select></div><textarea id="jobDesc" rows="2" placeholder="Keterangan pekerjaan"></textarea><button id="jobAdd">Buat SPK</button><div id="jobList"></div></details>
<details class="pane" open><summary>Analisis gangguan kolektif per ODP</summary><p class="s">Mengelompokkan pelanggan LOS / OFFLINE berdasarkan ODP dan rentang waktu 60 menit. Hasil adalah indikasi, bukan diagnosis penyebab.</p><button id="incidentScan">Analisis gangguan sekarang</button><div id="incidentList"></div></details>
<details class="pane" open><summary>Laporan operasional</summary><div class="row"><input id="reportFrom" type="date"><input id="reportTo" type="date"></div><div class="row"><button id="reportCsv">Unduh CSV</button><button id="reportXlsx">Unduh Excel</button><button id="reportPdf">Unduh PDF</button></div><p id="reportMsg" class="s">Pilih periode laporan.</p></details>
</div></section>
<section id="netmon" hidden>
<div class="eyebrow">NETWORK DIAGNOSTICS</div><h3>Pemantauan Kinerja Jaringan</h3>
<p class="s">Ping realtime, kualitas koneksi, informasi Wi-Fi, pemindaian LAN, traceroute, DNS, speedtest, dan 37 alat analisis.</p>

<div class="net-workspace">
  <aside class="net-action-sidebar" aria-label="Aksi NetMon">
    <div class="net-side-title">AKSI NETMON</div>
    <button class="net-side-action active" data-net-action="lan_scan"><span>⌁</span><b>Scan LAN</b><small>Perangkat lokal</small></button>
    <button class="net-side-action" data-net-action="gateway_stability"><span>◉</span><b>Ping Gateway</b><small>Stabilitas router</small></button>
    <button class="net-side-action" data-net-action="traceroute"><span>⇢</span><b>Trace Route</b><small>Jalur koneksi</small></button>
    <button class="net-side-action" data-net-action="ip_analyzer"><span>⌗</span><b>IP Analyzer</b><small>Alamat IP</small></button>
    <button class="net-side-action" data-net-action="dns_lookup"><span>⌕</span><b>DNS Lookup</b><small>Resolusi domain</small></button>
    <button class="net-side-action" data-net-action="wifi_signal"><span>◔</span><b>Wi-Fi Monitor</b><small>Sinyal & koneksi</small></button>
    <button class="net-side-action" data-net-action="speed_monitor"><span>↯</span><b>Speed Test</b><small>Kecepatan internet</small></button>
    <button class="net-side-action" data-net-action="diagnostic_report"><span>♥</span><b>Health Check</b><small>Laporan jaringan</small></button>
  </aside>
  <div class="net-action-content">
    <div class="net-panel wide" style="margin:0 0 14px">
      <div class="net-head"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></svg><div><h3>Network Action Center</h3><div class="s">Pilih kategori di atas, lalu ketuk fiturnya. Hasil muncul di bawah.</div></div></div>
      <div class="analyzer-toolbar">
        <div><label for="anTarget">TARGET IP / HOST</label><input id="anTarget" value="1.1.1.1" placeholder="192.168.1.1 atau google.com"></div>
        <div><label for="anCidr">CIDR / SUBNET</label><input id="anCidr" placeholder="192.168.1.0/24"></div>
        <div><label for="anPort">TCP PORT</label><input id="anPort" type="number" min="1" max="65535" value="443"></div>
        <div class="wide-field"><label for="anUrl">HTTP / HTTPS URL</label><input id="anUrl" value="https://example.com" placeholder="https://alamat-situs.com"></div>
        <div><label for="anMac">MAC ADDRESS</label><input id="anMac" placeholder="AA:BB:CC:DD:EE:FF"></div>
        <div><label for="anDnsName">DNS HOSTNAME</label><input id="anDnsName" value="google.com" placeholder="domain.com"></div>
        <div><label for="anResolver">DNS SERVER</label><input id="anResolver" value="1.1.1.1" placeholder="1.1.1.1"></div>
      </div>
      <div class="net-result-heading"><b id="netActionTitle">Scan LAN</b><span class="analyzer-count">8 AKSI</span></div>
      <pre id="netActionOutput">Pilih salah satu dari 8 tombol aksi di sebelah kiri.</pre>
      <div class="net-status" id="analyzerGlobalStatus">Siap menjalankan pemeriksaan jaringan.</div>
      <div class="net-actions"><button id="analyzerExport" class="net-primary">Ekspor hasil terakhir</button><button id="analyzerHistoryReload">Muat ulang riwayat</button></div>
    </div>
  </div>
</div>
<div class="net-profile">
  <h4>Profil Router berdasarkan Gateway</h4>
  <p class="s">Simpan kredensial router milikmu secara terenkripsi. Profil dicocokkan dengan gateway aktif; tidak ada login otomatis atau percobaan password.</p>
  <div class="row"><input id="routerProfileGateway" placeholder="Gateway otomatis"><button id="routerProfileDetect">Deteksi gateway</button></div>
  <div class="row"><input id="routerProfileName" placeholder="Nama profil / merek router"><input id="routerProfileUser" placeholder="Username admin"></div>
  <div class="row"><input id="routerProfilePass" type="password" placeholder="Password admin"><button id="routerProfileSave" class="net-primary">Simpan profil terenkripsi</button></div>
  <div class="net-status" id="routerProfileStatus"></div><div class="net-list" id="routerProfileList"></div>
</div>

<div class="net-layout">
<div class="net-panel wide"><div class="net-head"><svg viewBox="0 0 24 24"><path d="M3 12h4l2-6 4 12 2-6h6"/></svg><div><h3>Status konektivitas jaringan</h3><div class="s">Informasi perangkat dan koneksi yang sedang digunakan</div></div></div>
<div class="net-grid"><div class="net-metric"><span>IP lokal</span><b id="nmLocalIp">—</b></div><div class="net-metric"><span>Gateway</span><b id="nmGateway">—</b></div><div class="net-metric"><span>IP publik</span><b id="nmPublicIp">—</b></div><div class="net-metric"><span>SSID Wi-Fi</span><b id="nmSsid">—</b></div><div class="net-metric"><span>Sinyal Wi-Fi</span><b id="nmRssi">—</b></div><div class="net-metric"><span>Kecepatan link</span><b id="nmLink">—</b></div></div>
<div class="net-actions"><button id="nmRefresh" class="net-primary">Perbarui informasi</button><button id="nmWifiScan">Pindai Wi-Fi sekitar</button></div><div class="net-status" id="nmInfoStatus"></div><div id="nmWifiResults" class="net-list"></div>
<div class="net-panel" style="margin-top:14px"><h3>Arsip jaringan Wi-Fi · impor kode QR Android</h3>
<p class="s">Di Android: Pengaturan → Wi-Fi → jaringan yang tersambung → Bagikan. Pindai QR dengan aplikasi pemindai QR, lalu tempel teks yang diawali <code>WIFI:</code> di bawah. Hanya impor jaringan yang kamu miliki atau diizinkan.</p>
<textarea id="nmWifiQr" rows="3" placeholder="WIFI:T:WPA;S:NamaWiFi;P:password;;" style="width:100%"></textarea>
<div class="net-actions"><button id="nmWifiImport" class="net-primary">Impor & simpan terenkripsi</button><button id="nmWifiSaved">Muat daftar tersimpan</button></div>
<div id="nmWifiSaveStatus" class="net-status"></div><div id="nmWifiSavedList" class="net-list"></div></div>
</div>
<div class="net-panel wide"><div class="net-head"><svg viewBox="0 0 24 24"><path d="M3 12h4l2-6 4 12 2-6h6"/><path d="M3 4v16h18"/></svg><div><h3>Pemantauan latensi dan packet loss</h3><div class="s">Pantau latency, rata-rata, packet loss, dan riwayat respons.</div></div></div>
<input id="nmHosts" value="8.8.8.8, 1.1.1.1, google.com" placeholder="Host atau IP, pisahkan dengan koma">
<div class="net-actions"><button id="nmStart" class="net-primary">Mulai monitoring</button><button id="nmStop" disabled>Hentikan</button><button id="nmPingOnce">Tes sekali</button></div><div class="net-status" id="nmPingStatus">Monitoring berhenti.</div><div id="nmPingCards" class="net-grid"></div>
</div>
<div class="net-panel"><div class="net-head"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 9h.01M7 14h.01M11 9h6M11 14h6"/></svg><div><h3>Perangkat pada jaringan lokal (LAN)</h3><div class="s">Memeriksa perangkat yang merespons di subnet lokal /24.</div></div></div>
<div class="net-grid" style="margin:10px 0"><div class="net-metric"><span>Perangkat terdeteksi</span><b id="nmDeviceCount">—</b></div><div class="net-metric"><span>Perangkat merespons ping</span><b id="nmDevicePingCount">—</b></div><div class="net-metric"><span>Entri ARP / Neighbor</span><b id="nmDeviceArpCount">—</b></div></div>
<div class="net-actions"><button id="nmLanScan" class="net-primary">Pindai perangkat Wi-Fi / LAN</button><button id="nmClientRefresh">Perbarui jumlah perangkat</button></div><div id="nmLanStatus" class="net-status">Jumlah perangkat mencakup HP ini dan perangkat lain yang berhasil terdeteksi dari ping serta tabel ARP/neighbor.</div><div id="nmLanResults" class="net-list"></div>
<p class="net-hint">Catatan: Android tidak selalu mengizinkan aplikasi membaca daftar klien lengkap dari router. Angka ini adalah jumlah perangkat yang berhasil terdeteksi dari HP, bukan jaminan total klien router. Untuk angka akurat termasuk perangkat yang memblokir ping, diperlukan akses daftar DHCP/klien pada router.</p>
</div>
<div class="net-panel"><div class="net-head"><svg viewBox="0 0 24 24"><path d="M4 5h16M4 12h10M4 19h7"/><circle cx="18" cy="12" r="2"/><circle cx="15" cy="19" r="2"/></svg><div><h3>Pemeriksaan resolusi DNS</h3><div class="s">Cari alamat IP dari nama host.</div></div></div>
<div class="net-form-row"><input id="nmDnsHost" value="google.com" placeholder="Contoh: google.com"><button id="nmDnsGo">Periksa</button></div><pre id="nmDnsOutput" class="net-output">Hasil DNS akan muncul di sini.</pre>
</div>
<div class="net-panel"><div class="net-head"><svg viewBox="0 0 24 24"><path d="M4 18 9 6l6 12 5-12"/><circle cx="4" cy="18" r="1.5"/><circle cx="9" cy="6" r="1.5"/><circle cx="15" cy="18" r="1.5"/><circle cx="20" cy="6" r="1.5"/></svg><div><h3>Pelacakan rute jaringan</h3><div class="s">Lihat jalur jaringan menuju host tujuan.</div></div></div>
<div class="net-form-row"><input id="nmTraceHost" value="1.1.1.1" placeholder="Host tujuan"><button id="nmTraceGo">Lacak rute</button></div><pre id="nmTraceOutput" class="net-output">Hasil traceroute akan muncul di sini.</pre>
</div>
<div class="net-panel wide ookla-panel"><div class="ookla-top"><div><div class="ookla-brand">SPEED<span>TEST</span></div><div class="s">Internet speed test · Powered by VruzyPro</div></div><span class="ookla-live"><i></i> READY</span></div>
<div class="ookla-main"><div class="ookla-gauge-wrap"><svg class="ookla-gauge" viewBox="0 0 320 190" role="img" aria-label="Speedtest gauge"><path class="gauge-track" d="M35 160 A125 125 0 0 1 285 160"/><path id="nmGaugeArc" class="gauge-progress" d="M35 160 A125 125 0 0 1 285 160"/></svg><div class="ookla-reading"><strong id="nmSpeedValue">0.00</strong><span id="nmSpeedUnit">Mbps</span><small id="nmSpeedPhase">YOUR INTERNET SPEED</small></div></div>
<div class="ookla-stats"><div class="ookla-stat"><span class="ookla-dot ping"></span><label>PING</label><b id="nmSpeedPing">— <small>ms</small></b></div><div class="ookla-stat"><span class="ookla-dot down"></span><label>DOWNLOAD</label><b id="nmSpeedDown">— <small>Mbps</small></b></div><div class="ookla-stat"><span class="ookla-dot up"></span><label>UPLOAD</label><b id="nmSpeedUp">— <small>Mbps</small></b></div></div></div>
<div class="ookla-server"><div><small>TEST SERVER</small><b id="nmSpeedServer">Server dipilih otomatis</b></div><div><small>PROVIDER</small><b id="nmSpeedSponsor">—</b></div></div>
<div class="ookla-bottom"><button id="nmSpeedGo" class="ookla-go"><span>▶</span> GO</button><div id="nmSpeedStatus" class="net-status">Tekan GO untuk menguji ping, download, dan upload. Tes menggunakan kuota internet.</div></div><pre id="nmSpeedOutput" class="net-output" hidden></pre>
</div>
<div class="net-panel wide"><div class="net-head"><svg viewBox="0 0 24 24"><path d="M12 3v18M3 12h18"/><circle cx="12" cy="12" r="8"/></svg><div><h3>Konfigurasi jaringan Batam</h3><div class="s">Referensi backbone VruzyPro.</div></div></div>
<div class="net-grid"><div class="net-metric"><span>BW Batam switch port</span><b>38</b></div><div class="net-metric"><span>BW Backup switch port</span><b>36</b></div><div class="net-metric"><span>DNS 1</span><b>103.88.170.179</b></div><div class="net-metric"><span>DNS 2</span><b>103.88.169.174</b></div></div>
<p class="net-hint">Pemindaian LAN hanya berjalan pada jaringan privat lokal perangkat ini. Wi-Fi scan membutuhkan Termux:API, izin Android, Wi-Fi aktif, dan izin lokasi sesuai versi Android.</p>
</div>
</div>
</section>
</main>
<dialog id="dlg"></dialog>
<script>
const $=id=>document.getElementById(id),F=['id','name','phone','address','area','note'],S=['UNKNOWN','ONLINE','LOS MERAH','NO INTERNET','OFFLINE'];
let all=[],cur,seen=0;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
async function api(p,o={}){let r=await fetch(p,{...o,headers:{'X-RouterManager':'1',...o.headers}});let d;try{d=await r.json()}catch(_){throw Error('Respons server tidak valid ('+r.status+')')}if(!r.ok||d.error)throw Error(d.error||('HTTP '+r.status));return d}
const run=fn=>async e=>{try{await fn(e)}catch(x){alert(x.message)}};
const MSG={'OTW':'saya teknisi internet, sedang menuju lokasi.','Sudah normal':'gangguan sudah kami perbaiki dan internet sudah normal. Terima kasih.','Jadwal ulang':'mohon maaf, kunjungan perlu dijadwal ulang. Kapan waktu yang cocok?'};
const phone=x=>(x.phone||'').replace(/\D/g,'').replace(/^0/,'62');
function acts(x){let hp=phone(x),al=(x.address||'').replace(/KELURAHAN.*$/,'').trim(),a=(u,t)=>`<a class="btn" target="_blank" href="${esc(u)}">${t}</a>`,b=(k,t)=>`<button data-q="${k}">${t}</button>`,wa=m=>`https://wa.me/${hp}?text=${encodeURIComponent('Halo '+x.name+', '+m)}`;
return (hp?a(wa('saya teknisi internet. '),' Chat')+a('tel:+'+hp,' Telepon')+Object.entries(MSG).map(([k,m])=>a(wa(m),k)).join(''):'')+(al?a('https://www.google.com/maps/dir/?api=1&destination='+encodeURIComponent(al),' Rute'):'')+b('lap',' Laporan')+b('more',' Foto · ONU · Riwayat')+b('done',' Selesai')+b('work',' ERPRO')+b('edit',' Edit')+b('del',' Hapus')}
function draw(){let q=$('q').value.toLowerCase(),f=$('f').value;$('total').textContent=all.length;$('issues').textContent=all.filter(x=>/LOS|NO INT|OFF/.test(x.status)).length;
let d=all.filter(x=>(!f||x.status===f)&&[x.id,x.name,x.address,x.area,x.phone,x.note].join(' ').toLowerCase().includes(q)).sort((a,b)=>String(b.updated_at).localeCompare(a.updated_at));
$('rows').innerHTML=d.map(x=>`<tr class="m" data-id="${esc(x.id)}"><td><b>${esc(x.name)}</b><small>${esc(x.id)} · ${esc(x.area||'-')}</small></td><td class="s ${x.status.replace(' ','-')}">${x.status}</td><td>${x.updated_at?x.updated_at.slice(8,10)+'/'+x.updated_at.slice(5,7):'-'}</td></tr><tr class="a" data-id="${esc(x.id)}"><td colspan="3"><div class="acts">${acts(x)}</div></td></tr>`).join('')||'<tr><td colspan="3">Tidak ada data.</td></tr>'}
async function load(){all=await api('/api/customers');draw()}
function tsv(t){let R=[],r=[],c='',q=false;for(let i=0;i<t.length;i++){let h=t[i];if(q){if(h==='"'){if(t[i+1]==='"'){c+='"';i++}else q=false}else c+=h}else if(h==='"'&&!c)q=true;else if(h==='\t'){r.push(c);c=''}else if(h==='\n'){r.push(c);R.push(r);r=[];c=''}else if(h!=='\r')c+=h}r.push(c);R.push(r);return R}
function rekap(text,team){let key=v=>v.toLowerCase().replace(/[^a-z0-9]/g,''),want=key(team),out=[];for(let row of tsv(text)){let c=row.map(v=>v.replace(/\s+/g,' ').trim()),i=c.findIndex(v=>/^BM ?\d{4,}$/i.test(v));if(i<2||(want&&!c.some(v=>key(v)===want)))continue;
let jenis=c.find(v=>/^(pemasangan|pengaduan|ubah)/i.test(v))||'',spk=c.find(v=>/\/BTM\//i.test(v))||'',st=c.findIndex((v,j)=>j>i&&/^(selesai|pending|gagal)/i.test(v)),ggn=/pemasangan/i.test(jenis)?'':c[i+1]||'',done=/^selesai/i.test(c[st]||'');
out.push([c[i].replace(' ',''),c[i-1],c[i-2],[jenis,ggn,c[st],st<0?'':c[st+1],spk].filter(Boolean).join(' | '),done?'ONLINE':/\blos\b/i.test(ggn)?'LOS MERAH':'UNKNOWN'])}return out}
function laporan(x){let L=(x.detail||'').split('\n'),get=k=>{let i=L.findIndex(l=>l.startsWith(k+':'));if(i<0)return'';let v=[L[i].slice(k.length+1).trim()];for(let j=i+1;j<L.length&&!/^[A-Z][A-Za-z. ]+:( |$)/.test(L[j]);j++)v.push(L[j]);return v.filter(Boolean).join('\n')};
let tek=get('Teknisi').split('\n').map(t=>t.replace(/^(Ketua|Anggota)\W*/i,'').trim()).filter(Boolean).join(', '),ket=get('Keterangan'),job=(get('Jenis SPK')+(ket?' ('+ket+')':'')).trim();
return ['LAPORAN SPK '+(get('Jenis SPK')||'GANGGUAN'),'--------------------------------','','No. pel : '+x.id,'Nama : '+x.name,'No. Tlp : '+(x.phone||''),'Alamat : '+(x.address||''),'Jenis pekerjaan : '+job,'Status : '+(/berhasil/i.test(get('Status Pengerjaan'))?'SELESAI, WiFi sudah bisa digunakan.':get('Status Pengerjaan')),'Teknisi : '+tek].join('\n')}
function show(x){cur=x;let hp=(x.phone||'').replace(/\D/g,'').replace(/^0/,'62'),al=(x.address||'').replace(/KELURAHAN.*$/,'').trim();
$('dlg').innerHTML=`<h3>${esc(x.name)}</h3><div>${esc(x.id)}<br>${esc(x.address||'Alamat belum ada')}<br>${esc(x.note)}</div><div class="row">${hp?`<a class="btn" target="_blank" href="https://wa.me/${hp}?text=${encodeURIComponent('Halo '+x.name+', saya teknisi internet. ')}"> WhatsApp</a><a class="btn" href="tel:+${hp}"> Telepon</a>`:''}${al?`<a class="btn" target="_blank" href="https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(al)}"> Rute</a>`:''}<button data-a="work"> Kerjakan di ERPRO</button><button data-a="lap"> Laporan WA</button></div><div id="lapbox" hidden><textarea id="lap" rows="12"></textarea><div class="row"><button data-a="send">Kirim ke WhatsApp</button></div></div><select id="st">${S.map(s=>`<option ${s===x.status?'selected':''}>${s}</option>`).join('')}</select><div id="more"></div><pre>${esc(x.detail)}</pre><div class="row"><button data-a="edit">Edit</button><button data-a="del">Hapus</button><button data-a="close">Tutup</button></div>`;$('dlg').showModal();more(x,hp).catch(()=>{})}
async function erpro(){let d=await api('/api/erpro');if(d.message.startsWith('ERPRO tidak'))alert(d.message)}
const post=x=>api('/api/customers',{method:'POST',body:JSON.stringify(x)});
function tab(t){for(let s of ['data','input','net','netmon','tools','super'])$(s).hidden=s!==t;document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('on',b.dataset.tab===t));if(t==='net')scan();if(t==='netmon'){netmonInfo();routerProfileRefresh();}if(t==='data')menu();if(t==='super')superInit()}
const clear=()=>{F.forEach(k=>$(k).value='');$('id').readOnly=false;cur=null};
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
$('q').oninput=$('f').onchange=draw;$('erpro').onclick=run(erpro);$('clear').onclick=clear;
$('dlg').addEventListener('close',()=>{if(!$('id').readOnly)cur=null});
$('rows').onclick=run(async e=>{let r=e.target.closest('[data-id]');if(!r||e.target.closest('a'))return;let x=all.find(y=>y.id===r.dataset.id),q=e.target.dataset.q;
if(r.classList.contains('a')&&!q)return;
if(q==='done'){if(confirm('Tandai '+x.name+' selesai?')){x.status='ONLINE';await post(x);await menu()}return}
show(x);if(q&&q!=='more')$('dlg').querySelector('[data-a='+q+']').click()});
document.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>tab(b.dataset.go));
$('dlg').onclick=run(async e=>{let a=e.target.dataset.a;if(!a)return;
if(a==='onu'){await api('/api/onu',{method:'POST',body:JSON.stringify({id:cur.id,sn:$('sn').value,odp:$('odp').value,redaman:$('red').value})});return more(cur)}
if(a==='lap'){$('lap').value=laporan(cur);$('lapbox').hidden=false;return}
if(a==='send'){window.open('https://wa.me/?text='+encodeURIComponent($('lap').value),'_blank');return}
if(a==='work'){try{await navigator.clipboard.writeText(cur.name)}catch(x){prompt('Salin nama ini:',cur.name)}return erpro()}
if(a==='del'){if(!confirm('Hapus '+cur.name+'?'))return;await api('/api/customers/'+encodeURIComponent(cur.id),{method:'DELETE'});await load()}
if(a==='edit'){F.forEach(k=>$(k).value=cur[k]||'');$('id').readOnly=true;tab('input');$('id').scrollIntoView()}$('dlg').close()});
$('dlg').onchange=run(async e=>{if(e.target.id==='st'){cur.status=e.target.value;await post(cur);await load()}});
$('save').onclick=run(async()=>{let x=Object.fromEntries(F.map(k=>[k,$(k).value.trim()]));x.status=cur?cur.status:'UNKNOWN';if(!x.id||!x.name)throw Error('No. pelanggan dan nama wajib diisi.');if(x.phone&&!/^\+?[\d\s().\/-]{8,25}$/.test(x.phone))throw Error('No. HP tidak valid. Contoh: 081234567890');let dup=!$('id').readOnly&&all.find(y=>y.id.toLowerCase()===x.id.toLowerCase());if(dup&&!confirm('ID '+dup.id+' sudah dipakai '+dup.name+'. Timpa datanya?'))return;await post(x);clear();await load();tab('data')});
$('read').onclick=run(async()=>{let n=new Set(),err=[],fs=[...$('shots').files];for(let [i,f] of fs.entries()){$('msg').textContent=`Membaca ${i+1}/${fs.length}…`;try{(await api('/api/spk',{method:'POST',body:f})).names.forEach(v=>n.add(v))}catch(x){err.push(x.message)}}$('msg').textContent=`${n.size} pelanggan terbaca. ${err.join('; ')}`;await load()});
$('pimp').onclick=run(async()=>{let d=rekap($('paste').value,$('team').value);if(!d.length)return alert('Tidak ada baris yang cocok. Salin baris lengkap dari Excel.');let csv=[['id','nama','alamat','kendala','status'],...d].map(r=>r.map(v=>'"'+v.replaceAll('"','""')+'"').join(',')).join('\n');let res=await api('/api/import',{method:'POST',body:csv});$('paste').value='';alert(res.imported+' data diambil.');await load();tab('data')});
$('imp').onclick=run(async()=>{let f=$('csv').files[0];if(!f)return alert('Pilih file CSV dulu.');let d=await api('/api/import',{method:'POST',body:await f.text()});alert(d.imported+' baris diimpor.');await load()});
$('exp').onclick=run(async()=>{let cell=v=>{v=String(v??'');if(/^[=@\t\r]|^[+\-](?![\d\s])/.test(v))v="'"+v;return '"'+v.replaceAll('"','""')+'"'};let rows=[['id','nama','alamat','area','status','kendala','kontak'],...all.map(x=>[x.id,x.name,x.address,x.area,x.status,x.note,x.phone])];let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(cell).join(',')).join('\r\n')],{type:'text/csv'}));a.download='pelanggan.csv';a.click()});
let scanning=false;
const scan=async()=>{if(scanning)return;scanning=true;try{let d=await api('/api/scan');$('scan').innerHTML=`<p>IP HP: ${esc(d.phone_ip||'-')}</p>`+(d.found.map(x=>`<p><a class="btn" target="_blank" href="${esc(x.url)}">${esc(x.ip)} · ${esc(x.label)}</a></p>`).join('')||'<p>Modem tidak ditemukan. Cek WiFi dan matikan data seluler.</p>')}catch(e){$('scan').textContent='Scan gagal: '+e.message}finally{scanning=false}};
setInterval(()=>{if(!$('net').hidden&&!document.hidden)scan()},10000);
async function poll(){try{let a=await api('/api/auto');$('auto').textContent=a.active?(a.message||' Impor otomatis aktif: cukup screenshot di ERPRO.'):' Folder screenshot tidak ditemukan. Jalankan termux-setup-storage.';if(a.count!==seen){seen=a.count;await load()}}catch(e){}setTimeout(poll,5000)}
const late=x=>/LOS|NO INT|OFF/.test(x.status)&&Date.now()-new Date((x.since||x.updated_at||'').replace(' ','T'))>864e5;
async function more(x,hp){if(hp===undefined)hp=(x.phone||'').replace(/\D/g,'').replace(/^0/,'62');let d=await api('/api/more?id='+encodeURIComponent(x.id));if(cur!==x)return;
let o=d.onu||{},r=parseFloat(String(o.redaman||'').replace(',','.'));
$('more').innerHTML=(hp?'<div class="row">'+Object.entries(MSG).map(([k,v])=>`<a class="btn" target="_blank" href="https://wa.me/${hp}?text=${encodeURIComponent('Halo '+x.name+', '+v)}">${k}</a>`).join('')+'</div>':'')+
`<h3>Data ONU</h3><input id="sn" placeholder="SN ONU" value="${esc(o.sn)}"><input id="odp" placeholder="ODP" value="${esc(o.odp)}"><input id="red" placeholder="Redaman (dBm), contoh -22.5" value="${esc(o.redaman)}">${r&&Math.abs(r)>25?'<p class="LOS-MERAH"> Redaman lemah (lebih buruk dari -25 dBm)</p>':''}<button data-a="onu">Simpan ONU</button>
<h3>Foto bukti</h3>${['sebelum','sesudah'].map(k=>`<label>Foto ${k}<input type="file" accept="image/*" data-photo="${k}"></label>`).join('')}<div id="pics"></div>
<h3>Riwayat</h3>${d.history.map(h=>`<p>${esc(h.ts.slice(0,16))} · ${esc(h.status)}<br><small>${esc(h.note)}</small></p>`).join('')||'<p>Belum ada.</p>'}`;
for(let f of d.photos){let res=await fetch('/api/photo/'+f.file,{headers:{'X-RouterManager':'1'}});if(cur!==x||!res.ok)continue;$('pics').insertAdjacentHTML('beforeend',`<p>${esc(f.kind)} · ${esc(f.ts.slice(0,16))}<br><img style="max-width:100%" src="${URL.createObjectURL(await res.blob())}"></p>`)}}
async function shrink(f){let b=await createImageBitmap(f),k=Math.min(1,1280/Math.max(b.width,b.height)),c=document.createElement('canvas');c.width=b.width*k;c.height=b.height*k;c.getContext('2d').drawImage(b,0,0,c.width,c.height);return new Promise(ok=>c.toBlob(ok,'image/jpeg',.8))}
$('dlg').addEventListener('change',run(async e=>{let k=e.target.dataset.photo;if(!k||!e.target.files[0])return;await api('/api/photo?kind='+k+'&id='+encodeURIComponent(cur.id),{method:'POST',body:await shrink(e.target.files[0])});await more(cur)}));
const menu=run(async()=>{await load();$('late').innerHTML=all.filter(late).map(x=>`<p><b>${esc(x.name)}</b> · ${esc(x.id)} · ${x.status}</p>`).join('')||'<p>Tidak ada.</p>';
let d=await api('/api/stats'),list=(t,a)=>`<p><b>${t}</b><br>${a.map(r=>esc(r[0])+': '+r[1]).join('<br>')||'-'}</p>`;$('stats').innerHTML=list('Status gangguan',d.status)+list('Area',d.area)+list('Sering bermasalah',d.repeat)});
$('daily').onclick=()=>{let day=new Date().toLocaleDateString('sv-SE'),d=all.filter(x=>(x.updated_at||'').startsWith(day)),done=d.filter(x=>x.status==='ONLINE');
if(!d.length)return alert('Belum ada data hari ini.');window.open('https://wa.me/?text='+encodeURIComponent(['LAPORAN HARIAN '+day,'Total: '+d.length+' | Selesai: '+done.length+' | Belum: '+(d.length-done.length),'',...d.map((x,i)=>(i+1)+'. '+x.name+' ('+x.id+') - '+(x.status==='ONLINE'?'Selesai':x.status))].join('\n')),'_blank')};
$('bak').onclick=run(async()=>{let r=await fetch('/api/backup-verified',{headers:{'X-RouterManager':'1'}});if(!r.ok)throw Error('Backup gagal');let a=document.createElement('a');a.href=URL.createObjectURL(await r.blob());a.download='backup-'+new Date().toLocaleDateString('sv-SE')+'.db';a.click()});
$('res').onclick=run(async()=>{let f=$('resfile').files[0];if(!f)return alert('Pilih file backup dulu.');if(!confirm('Ganti semua data dengan isi backup?'))return;await api('/api/restore',{method:'POST',body:f});alert('Data dipulihkan.');await menu()});
menu();poll();
// RouterManager Super client module
let suToken=sessionStorage.getItem('suToken')||'',suRole=sessionStorage.getItem('suRole')||'',suMapReady=false;
const suHeaders=()=>({'Content-Type':'application/json','X-User-Token':suToken,'X-RouterManager':'1'});
async function suApi(path,body){let r=await fetch('/api/super/'+path,{method:body?'POST':'GET',headers:suHeaders(),body:body?JSON.stringify(body):undefined});let d=await r.json();if(!r.ok||d.error)throw Error(d.error||'Permintaan gagal');return d}
const suRun=fn=>async(...args)=>{try{await fn(...args)}catch(e){alert(e.message)}};
function suAuth(){let ok=!!suToken;$('suLogin').hidden=ok;$('suApp').hidden=!ok}
async function superInit(){suAuth();if(suToken){try{await suRefresh()}catch(e){suToken='';sessionStorage.removeItem('suToken');suAuth();$('suLoginMsg').textContent=e.message}}try{let r=await fetch('/api/super/setup_status',{headers:{'X-RouterManager':'1'}});let d=await r.json();if(!r.ok)throw Error(d.error||'Status admin tidak tersedia');$('suFirstSetup').hidden=!d.setup_needed;if(d.setup_needed)$('suLoginMsg').textContent='Belum ada akun admin. Buat akun pertama di bawah.'}catch(e){$('suLoginMsg').textContent='Status admin tidak bisa diperiksa: '+e.message}}
$('suLoginBtn').onclick=suRun(async()=>{let d=await suApi('login',{username:$('suUser').value,password:$('suPass').value});suToken=d.token;suRole=d.role;sessionStorage.setItem('suToken',suToken);sessionStorage.setItem('suRole',suRole);$('suLoginMsg').textContent='Login berhasil · '+d.role;suAuth();await suRefresh()});
$('suCreateAdminBtn').onclick=suRun(async()=>{let username=$('suNewUser').value.trim(),password=$('suNewPass').value,password2=$('suNewPass2').value;if(password!==password2)throw Error('Konfirmasi password tidak sama');let r=await fetch('/api/super/setup',{method:'POST',headers:{'Content-Type':'application/json','X-RouterManager':'1'},body:JSON.stringify({username,password,password_confirm:password2})});let d=await r.json();if(!r.ok||d.error)throw Error(d.error||'Pembuatan admin gagal');$('suUser').value=username;$('suPass').value='';$('suNewPass').value='';$('suNewPass2').value='';$('suFirstSetup').hidden=true;$('suLoginMsg').textContent='Admin berhasil dibuat. Silakan login dengan password baru.';alert('Admin berhasil dibuat. Silakan login.');});
$('suLogout').onclick=()=>{suToken='';suRole='';sessionStorage.removeItem('suToken');sessionStorage.removeItem('suRole');suAuth()};
$('suRefresh').onclick=suRun(suRefresh);
let masterActive='';
function masterApplyIds(cid,odp,sn){
masterActive=cid||'';
['locCid','readCid','jobCid'].forEach(id=>{if($(id))$(id).value=masterActive});
if($('readOdp')&&odp)$('readOdp').value=odp;
if($('readSn')&&sn)$('readSn').value=sn;
}
async function masterRefreshList(){
let rows=await api('/api/customers');let sel=$('masterPick');let keep=sel.value;
sel.innerHTML='<option value="">Pilih pelanggan tersimpan…</option>'+rows.map(c=>`<option value="${esc(c.id)}">${esc(c.id)} · ${esc(c.name||'Tanpa nama')}</option>`).join('');
if(keep)sel.value=keep;
}
$('masterPick').onchange=()=>{if($('masterPick').value)$('masterCid').value=$('masterPick').value};
$('masterCid').addEventListener('change',()=>masterApplyIds($('masterCid').value.trim(),$('masterOdp').value,$('masterOnuSn').value));$('masterOdp').addEventListener('change',()=>{if($('readOdp'))$('readOdp').value=$('masterOdp').value});$('masterOnuSn').addEventListener('change',()=>{if($('readSn'))$('readSn').value=$('masterOnuSn').value});
$('masterLoad').onclick=suRun(async()=>{
let cid=$('masterPick').value||$('masterCid').value.trim();if(!cid)throw Error('Pilih atau isi ID pelanggan');
let d=await suApi('customer_master?id='+encodeURIComponent(cid));let c=d.customer||{},u=d.onu||{},loc=d.location||{},er=d.erpro||{},mp=d.mapping||{};
$('masterCid').value=c.id||cid;$('masterName').value=c.name||'';$('masterPhone').value=c.phone||'';$('masterAddress').value=c.address||'';$('masterArea').value=c.area||'';
$('masterStatus').value=c.status||'UNKNOWN';$('masterOdc').value=er.odc||'';$('masterOdp').value=u.odp||er.odp||'';
$('masterOnuSn').value=u.sn||er.onu_sn||'';$('masterLat').value=loc.lat??'';$('masterLon').value=loc.lon??'';
$('masterRouter').value=mp.router_name||er.router_name||'';$('masterVlan').value=mp.vlan_id||er.vlan_id||'';
masterApplyIds(cid,$('masterOdp').value,$('masterOnuSn').value);$('masterMsg').textContent='Data pelanggan dimuat. Modul terkait memakai ID '+cid+'.';
});
$('masterSave').onclick=suRun(async()=>{
let payload={id:$('masterCid').value,name:$('masterName').value,phone:$('masterPhone').value,address:$('masterAddress').value,area:$('masterArea').value,status:$('masterStatus').value,odc:$('masterOdc').value,odp:$('masterOdp').value,sn:$('masterOnuSn').value,rx_power:$('masterRx').value,lat:$('masterLat').value,lon:$('masterLon').value};
let d=await suApi('customer_master',payload);masterApplyIds(d.id,payload.odp,payload.sn);
if(d.router)$('masterRouter').value=d.router;if(d.vlan_id)$('masterVlan').value=d.vlan_id;
await masterRefreshList();$('masterPick').value=d.id;$('masterMsg').textContent='Tersimpan. ID '+d.id+' otomatis disalin ke form ONU, koordinat, dan SPK. Router '+(d.router||'belum dipetakan')+' · VLAN '+(d.vlan_id||'belum dipetakan')+'.';
await load();await suRefresh();
});
$('masterClear').onclick=()=>{['masterCid','masterName','masterPhone','masterArea','masterAddress','masterOdc','masterOdp','masterRouter','masterVlan','masterOnuSn','masterRx','masterLat','masterLon'].forEach(id=>$(id).value='');$('masterStatus').value='UNKNOWN';$('masterPick').value='';masterApplyIds('','','');$('masterMsg').textContent='Form data utama dibersihkan.'};

let suOcrRecords=[];
let suOcrRaw='';
const suNL=String.fromCharCode(10);
const suFields=[['spk_no','Nomor SPK (wajib — isi jika kosong)'],['name','Nama pelanggan'],['phone','No. HP'],['address','Alamat'],['area','Area'],['note','Catatan']];
const suDetailFields=[['id','ID pelanggan'],['name','Nama pelanggan'],['phone','No. HP'],['address','Alamat'],['area','Area'],['note','Catatan']];
function suOcrRender(){
  const box=$('suOcrReview');
  box.textContent='';
  if(!suOcrRecords.length){
    const p=document.createElement('p');
    p.className='s';
    p.textContent='Belum ada data SPK yang terbaca. Periksa teks mentah di bawah. Data tidak disimpan sebelum kamu menekan Simpan.';
    box.appendChild(p);
    return;
  }
  suOcrRecords.forEach(function(r,i){
    const card=document.createElement('div');
    card.style.cssText='border:1px solid #888;border-radius:12px;padding:10px;margin:10px 0';
    const h=document.createElement('h4');
    h.textContent='Data '+(i+1)+(r.detail?' - Data Pelanggan':' - SPK');
    card.appendChild(h);
    var flist=r.detail?suDetailFields:suFields;
    flist.forEach(function(f){
      const lab=document.createElement('label');
      lab.textContent=f[1];
      const inp=document.createElement('input');
      inp.dataset.idx=String(i);
      inp.dataset.field=f[0];
      inp.value=String(r[f[0]]||'');
      inp.style.width='100%';
      lab.appendChild(inp);
      card.appendChild(lab);
    });
    box.appendChild(card);
  });
}
function suShrinkImage(f){
  return new Promise(function(resolve,reject){
    if(!f||!f.type||f.type.indexOf('image/')!==0){
      return reject(new Error(f.name+' bukan file gambar'));
    }
    var reader=new FileReader();
    reader.onerror=function(){reject(new Error('Gagal membaca file: '+f.name));};
    reader.onload=function(ev){
      var img=new Image();
      img.onerror=function(){reject(new Error('Gambar tidak dapat dibuka: '+f.name));};
      img.onload=function(){
        try{
          var MAX=1800;
          var scale=Math.min(1,MAX/Math.max(img.width||1,img.height||1));
          var w=Math.max(1,Math.round((img.width||1)*scale));
          var h=Math.max(1,Math.round((img.height||1)*scale));
          var c=document.createElement('canvas');
          c.width=w; c.height=h;
          var ctx=c.getContext('2d');
          if(!ctx) return reject(new Error('Canvas tidak didukung di perangkat ini'));
          ctx.drawImage(img,0,0,w,h);
          c.toBlob(function(blob){
            if(!blob) return reject(new Error('Gambar tidak dapat dikonversi'));
            resolve(blob);
          },'image/jpeg',0.88);
        }catch(e){reject(e);}
      };
      img.src=ev.target.result;
    };
    reader.readAsDataURL(f);
  });
}
async function suOcrPreviewFile(f){
  const blob=await suShrinkImage(f);
  const r=await fetch('/api/super/ocr_preview',{method:'POST',headers:{'X-RouterManager':'1','X-User-Token':suToken,'Content-Type':'application/octet-stream'},body:blob});
  let d={};
  try{d=await r.json();}catch(e){throw Error('respons server tidak valid (HTTP '+r.status+')');}
  if(!r.ok||d.error) throw Error(d.error||('OCR gagal (HTTP '+r.status+')'));
  return d;
}
$('suOcrRead').onclick=suRun(async()=>{
  const list=[...($('suOcrFile').files||[])];
  if(!list.length) throw Error('Pilih satu atau lebih screenshot SPK terlebih dahulu');
  if(list.length>10) throw Error('Maksimal 10 screenshot dalam satu proses');
  let all=[], rawParts=[], problems=[];
  for(let n=0;n<list.length;n++){
    const f=list[n];
    $('suOcrResult').textContent='Membaca '+(n+1)+' dari '+list.length+': '+f.name+' ...';
    try{
      const d=await suOcrPreviewFile(f);
      rawParts.push('--- '+f.name+' ---'+suNL+(d.raw_text||'(tidak ada teks)'));
      if(d.warning) problems.push(f.name+': '+d.warning);
      all=all.concat(d.records||[]);
    }catch(e){
      problems.push(f.name+': '+e.message);
    }
  }
  const seen={};
  let dup=0;
  suOcrRecords=all.filter(function(r){
    const k=String(r.id||'').trim()+'|'+String(r.name||'').trim().toUpperCase();
    if(seen[k]){dup++;return false;}
    seen[k]=true;
    return true;
  });
  suOcrRaw=rawParts.join(suNL+suNL);
  $('suOcrRawText').textContent=suOcrRaw||'Belum ada teks yang terbaca.';
  suOcrRender();
  const lines=[suOcrRecords.length+' data siap ditinjau.'];
  if(dup) lines.push(dup+' data duplikat di dalam pilihan ini sudah digabung.');
  if(problems.length) lines.push('Perlu dicek:'+suNL+'- '+problems.join(suNL+'- '));
  lines.push('Belum ada yang tersimpan. Periksa isian, lalu tekan Simpan.');
  $('suOcrResult').textContent=lines.join(suNL);
  $('suOcrSave').disabled=!suOcrRecords.length;
});
$('suOcrSave').onclick=suRun(async()=>{
  if(!suOcrRecords.length) throw Error('Belum ada data hasil baca untuk disimpan');
  const recs=suOcrRecords.map(function(r){return Object.assign({},r);});
  document.querySelectorAll('#suOcrReview input').forEach(function(el){
    const i=Number(el.dataset.idx);
    recs[i][el.dataset.field]=el.value.trim();
  });
  const d=await suApi('ocr_save',{records:recs});
  const lines=['Tersimpan: '+(d.saved||0)+' data.'];
  (d.results||[]).forEach(function(x){lines.push('- '+x.name+' ('+x.id+'): '+x.action);});
  (d.skipped||[]).forEach(function(x){lines.push('- Data '+x.no+' dilewati: '+x.reason);});
  $('suOcrResult').textContent=lines.join(suNL);
  $('suOcrSave').disabled=(d.saved||0)>0;
  await load();
  await suRefresh();
});
let erproParsed=null;
$('erproOpen').onclick=suRun(async()=>{let d=await api('/api/erpro');$('erproStatus').textContent=d.message||'Perintah membuka ERPRO dikirim.'});
$('erproClip').onclick=suRun(async()=>{try{if(!navigator.clipboard?.readText)throw Error('Clipboard browser tidak tersedia. Tempel teks secara manual ke kotak.');let t=await navigator.clipboard.readText();if(!t.trim())throw Error('Clipboard kosong. Salin teks SPK di ERPRO dahulu.');$('erproText').value=t;$('erproStatus').textContent='Clipboard berhasil dibaca. Tekan Analisis SPK untuk memeriksa hasil.'}catch(e){$('erproStatus').textContent=e.message+' Jika izin clipboard ditolak, gunakan Tempel manual.'}});
$('erproPreview').onclick=suRun(async()=>{let d=await suApi('erpro_preview',{text:$('erproText').value});erproParsed=d.record;$('erproResult').textContent=JSON.stringify(erproParsed,null,2);$('erproSave').disabled=false;$('erproStatus').textContent='Pratinjau siap. Periksa nomor SPK, pelanggan, ODC/ODP, dan kredensial sebelum menyimpan.'});
$('erproSave').onclick=suRun(async()=>{if(!erproParsed)throw Error('Analisis SPK dahulu');let d=await suApi('erpro_save',{record:erproParsed});$('erproStatus').textContent='SPK '+d.spk_no+' tersimpan & tersinkron · ODC '+(d.odc||'-')+' · ODP '+(d.odp||'-')+' · '+(d.router||'Router belum dipetakan')+' · VLAN '+(d.vlan_id||'belum dipetakan');$('erproSave').disabled=true;await load();await suRefresh()});
async function erproHistory(){let d=await suApi('erpro_items');$('erproHistory').innerHTML='<b>SPK ERPRO tersimpan ('+d.items.length+')</b>'+d.items.map(x=>'<details class=\"pane\"><summary>'+esc(x.spk_no||x.customer_id||'SPK')+' · '+esc(x.customer_name||'Nama belum terbaca')+' · '+esc(x.updated_at)+'</summary><pre>'+esc(['Pelanggan: '+x.customer_id+' / '+x.customer_name,'Telepon: '+x.phone,'Alamat: '+x.address,'ODC: '+x.odc+' / Port '+x.odc_port,'ODP: '+x.odp+' / Port '+x.odp_port,'ONU: '+x.onu_model+' / SN '+x.onu_sn+' / MAC '+x.onu_mac,'PPPoE username: '+x.pppoe_username,'PPPoE password: '+(x.pppoe_password?'tersimpan terenkripsi':'belum tersedia'),'VLAN: '+(x.vlan_id||'-')+' · '+(x.router_name||'-'),'Teknisi: '+x.technician,'Status: '+x.status].join('\n'))+'</pre><button data-credential="'+x.id+'">Tampilkan / salin kredensial PPPoE</button><pre id="cred-'+x.id+'" hidden></pre></details>').join('')}
$('erproHistory').onclick=suRun(async e=>{let id=e.target.dataset.credential;if(!id)return;let d=await suApi('credential?id='+encodeURIComponent(id));let el=$('cred-'+id);el.hidden=false;el.textContent='Username: '+(d.username||'-')+'\nPassword: '+(d.password||'(tidak tersedia)');if(d.password){try{await navigator.clipboard.writeText(d.password);el.textContent+='\nPassword disalin ke clipboard.'}catch(_){el.textContent+='\nClipboard tidak diizinkan; salin manual.'}}});

async function suRefresh(){await masterRefreshList();let d=await suApi('dashboard');try{await erproHistory()}catch(e){}$('suOpen').textContent=d.open_jobs;$('suOdpCount').textContent=d.odp_count;$('suInc').textContent=d.active_incidents;
let t=await suApi('technicians');$('techList').innerHTML=t.items.map(x=>`<p>${esc(x.name)} · ${esc(x.phone||'-')} · ${x.active?'Aktif':'Nonaktif'}</p>`).join('')||'<p>Belum ada teknisi.</p>';
try{let u=await suApi('users');$('userList').innerHTML=u.items.map(x=>`<p>${esc(x.username)} · ${esc(x.role)}</p>`).join('')}catch(e){$('userList').textContent='Daftar akun hanya dapat dilihat admin.'}
let opts='<option value="">Belum ditugaskan</option>'+t.items.map(x=>`<option value="${x.id}">${esc(x.name)}</option>`).join('');$('jobTech').innerHTML=opts;$('userTech').innerHTML='<option value="">Tanpa teknisi</option>'+t.items.map(x=>`<option value="${x.id}">${esc(x.name)}</option>`).join('');
let oc=await suApi('odcs');$('odcList').innerHTML=oc.items.map(x=>'<p><b>'+esc(x.id)+'</b> · '+esc(x.name||'-')+' · '+esc(x.area||'-')+'</p>').join('')||'<p>Belum ada ODC.</p>';let vl=await suApi('vlans');$('vlanList').innerHTML=vl.items.map(x=>'<p><b>'+esc(x.odc_id)+'</b> · '+esc(x.router_name)+' · VLAN '+esc(x.vlan_id)+' · '+esc(x.area||'-')+'</p>').join('')||'<p>Belum ada pemetaan VLAN.</p>';let o=await suApi('odps');$('odpList').innerHTML=o.items.map(x=>`<p><b>${esc(x.id)}</b> · ${esc(x.area||'-')} · ${x.used}/${x.capacity} port</p>`).join('')||'<p>Belum ada ODP.</p>';
let w=await suApi('workorders');$('jobList').innerHTML=w.items.map(x=>`<p><b>${esc(x.id)}</b> · ${esc(x.customer_name||x.cid)} · ${esc(x.status)} · ${esc(x.technician_name||'Belum ditugaskan')} <button data-jobdone="${esc(x.id)}">Selesai</button></p>`).join('')||'<p>Belum ada SPK.</p>';
let rr=await suApi('readings');$('readingList').innerHTML=rr.items.map(x=>`<p>${esc(x.cid)} · ${esc(x.odp||'-')} · RX ${esc(x.rx_power)} dBm · ${esc(x.created_at)}</p>`).join('')||'<p>Belum ada data redaman.</p>';
let ii=await suApi('incidents');$('incidentList').innerHTML=ii.items.map(x=>`<p><b>${esc(x.id)}</b> · ${esc(x.odp_id)} · ${x.affected_count} pelanggan · ${esc(x.status)}</p>`).join('')||'<p>Belum ada insiden aktif.</p>';await suMap();}
$('vlanSave').onclick=suRun(async()=>{await suApi('vlans',{odc_id:$('vlanOdc').value,router_name:$('vlanRouter').value,vlan_id:$('vlanId').value,area:$('vlanArea').value});$('vlanOdc').value=$('vlanRouter').value=$('vlanId').value=$('vlanArea').value='';await suRefresh()});
$('techAdd').onclick=suRun(async()=>{await suApi('technicians',{name:$('techName').value,phone:$('techPhone').value});$('techName').value='';$('techPhone').value='';await suRefresh()});
$('userAdd').onclick=suRun(async()=>{await suApi('users',{username:$('userName').value,password:$('userPass').value,role:$('userRole').value,technician_id:$('userTech').value||null});$('userName').value='';$('userPass').value='';await suRefresh()});
$('odpAdd').onclick=suRun(async()=>{await suApi('odps',{id:$('odpId').value,name:$('odpName').value,area:$('odpArea').value,capacity:$('odpCap').value,lat:$('odpLat').value,lon:$('odpLon').value});await suRefresh()});
$('odcAdd').onclick=suRun(async()=>{await suApi('odcs',{id:$('odcId').value,name:$('odcName').value,area:$('odcArea').value,lat:$('odcLat').value,lon:$('odcLon').value});await suRefresh()});
$('locSave').onclick=suRun(async()=>{await suApi('location',{cid:$('locCid').value,lat:$('locLat').value,lon:$('locLon').value});await suRefresh()});
$('readSave').onclick=suRun(async()=>{await suApi('readings',{cid:$('readCid').value,rx_power:$('readRx').value,tx_power:$('readTx').value,sn:$('readSn').value,odp:$('readOdp').value,source:'manual'});await suRefresh()});
$('jobAdd').onclick=suRun(async()=>{await suApi('workorders',{cid:$('jobCid').value,type:$('jobType').value,priority:$('jobPriority').value,technician_id:$('jobTech').value||null,description:$('jobDesc').value});await suRefresh()});
$('jobList').onclick=suRun(async e=>{let id=e.target.dataset.jobdone;if(id){await suApi('workorder_done',{id});await suRefresh()}});
$('incidentScan').onclick=suRun(async()=>{let d=await suApi('incident_scan');$('incidentList').innerHTML=d.items.map(x=>`<p><b>${esc(x.odp_id)}</b> · ${x.affected_count} pelanggan · ${esc(x.id)} · ${esc(x.status)}</p>`).join('')||'<p>Tidak ditemukan indikasi gangguan massal.</p>';});
async function suMap(){let d=await suApi('map');let el=$('suMap');if(!d.points.length){el.textContent='Belum ada koordinat pelanggan/ODP. Isi latitude dan longitude untuk menampilkan peta.';return}if(!window.L){el.textContent='Peta memerlukan internet dan Leaflet. Data koordinat sudah tersimpan.';let sc=document.createElement('script');sc.src='https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';sc.onload=()=>{let css=document.createElement('link');css.rel='stylesheet';css.href='https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';document.head.appendChild(css);drawSuMap(d)};document.head.appendChild(sc);return}drawSuMap(d)}
function drawSuMap(d){let el=$('suMap');if(!el._map){el.innerHTML='';el._map=L.map(el).setView([d.points[0].lat,d.points[0].lon],13);L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap'}).addTo(el._map)}else{el._map.eachLayer(l=>{if(l instanceof L.Marker)L.removeLayer(l)})}d.points.forEach(p=>L.marker([p.lat,p.lon]).addTo(el._map).bindPopup(esc(p.label)));setTimeout(()=>el._map.invalidateSize(),100)}
function suDownload(path,name){return fetch('/api/super/'+path,{headers:{'X-User-Token':suToken,'X-RouterManager':'1'}}).then(async r=>{if(!r.ok){let d=await r.json();throw Error(d.error||'Gagal membuat laporan')}let b=await r.blob(),a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=name;a.click();URL.revokeObjectURL(a.href)})}
function suDates(){return {from:$('reportFrom').value,to:$('reportTo').value}}
$('reportCsv').onclick=suRun(async()=>{let d=suDates();await suDownload('report.csv?from='+d.from+'&to='+d.to,'routermanager-report.csv')});
$('reportXlsx').onclick=suRun(async()=>{let d=suDates();await suDownload('report.xlsx?from='+d.from+'&to='+d.to,'routermanager-report.xlsx')});
$('reportPdf').onclick=suRun(async()=>{let d=suDates();await suDownload('report.pdf?from='+d.from+'&to='+d.to,'routermanager-report.pdf')});

// NetMon V3 client module, integrated into the same RouterManager web app.
// Declare shared NetMon helpers before analyzer handlers can reference them.
const nmApi=(path,body)=>api('/api/netmon/'+path,body?{method:'POST',body:JSON.stringify(body)}:{});
const nmRun=fn=>async()=>{try{await fn()}catch(e){alert(e.message)}};

// Network Analyzer Ultimate: 25 core + 12 advanced tools.
const analyzerCoreTools = [
 ['ip_analyzer','IP Address Analyzer','Jenis IP, private/public, reverse DNS, dan klasifikasi alamat.'],
 ['subnet_calculator','Subnet Calculator','Network, broadcast, netmask, rentang host, dan jumlah alamat.'],
 ['gateway_detect','Gateway Auto Detector','Deteksi gateway aktif dari routing Android/Termux.'],
 ['dns_lookup','DNS Lookup','Resolusi A/AAAA melalui resolver sistem.'],
 ['dns_benchmark','DNS Benchmark','Bandingkan waktu respons beberapa DNS publik.'],
 ['lan_scan','LAN Device Scanner','Temukan perangkat yang merespons di subnet privat /24.'],
 ['mac_vendor','MAC Address Finder','Cari vendor dari database OUI lokal jika tersedia.'],
 ['ip_conflict','IP Conflict Detector','Periksa indikasi benturan IP dari neighbor/ARP table.'],
 ['ping_monitor','Multi Ping Monitor','Uji beberapa paket dan ringkas latency.'],
 ['packet_loss','Packet Loss Analyzer','Ukur persentase paket hilang pada target.'],
 ['latency_history','Latency History','Lihat riwayat hasil ping yang tersimpan.'],
 ['traceroute','Traceroute Analyzer','Lacak hop menuju target.'],
 ['port_check','Port Connectivity Checker','Uji satu port TCP pada IP privat yang diizinkan.'],
 ['http_response','HTTP Response Checker','Periksa status, header, dan waktu respons URL.'],
 ['ssl_check','SSL Certificate Checker','Periksa sertifikat TLS dan masa berlakunya.'],
 ['speed_monitor','Internet Speed Monitor','Jalankan tes kecepatan yang sudah tersedia.'],
 ['wifi_signal','Wi-Fi Signal Monitor','Baca RSSI, SSID, BSSID, dan link speed.'],
 ['wifi_channel','Wi-Fi Channel Analyzer','Kelompokkan kanal sekitar dari hasil Termux:API.'],
 ['interface_info','Network Interface Inspector','Lihat interface, IP, state, dan MTU.'],
 ['routing_table','Routing Table Viewer','Tampilkan tabel route perangkat.'],
 ['public_ip','Public IP Checker','Periksa IP publik melalui layanan IP eksternal.'],
 ['mtu_check','MTU & Fragmentation Checker','Lihat MTU interface dan hasil probe bila didukung.'],
 ['dhcp_info','DHCP Information Viewer','Baca parameter DHCP Android yang tersedia.'],
 ['connection_history','Connection History','Tampilkan rekam hasil pemeriksaan jaringan.'],
 ['diagnostic_report','Network Diagnostic Report','Gabungkan pemeriksaan inti menjadi laporan.']
];
const analyzerAdvancedTools = [
 ['traffic_monitor','Live Traffic Monitor','Baca byte masuk/keluar per interface.'],
 ['bandwidth_monitor','Upload/Download Monitor','Hitung laju trafik dari dua sampel berurutan.'],
 ['gateway_stability','Gateway Stability Test','Uji respons gateway berulang dan persentase sukses.'],
 ['dns_failover','DNS Failover Test','Bandingkan tiga resolver alternatif secara langsung.'],
 ['route_change','Route Change Detector','Deteksi perubahan tabel routing sejak pemeriksaan sebelumnya.'],
 ['duplicate_ip','Duplicate IP Alert','Cari indikasi IP dengan lebih dari satu MAC di neighbor cache.'],
 ['device_vendor','Device Vendor Detection','Identifikasi vendor perangkat lokal via OUI database.'],
 ['uptime_tracker','Network Uptime Tracker','Ringkas keberhasilan pemeriksaan gateway yang tercatat.'],
 ['quality_score','Connection Quality Score','Skor kualitas dari gateway, DNS, dan sinyal Wi-Fi.'],
 ['wifi_roaming','Wi-Fi Roaming Monitor','Catat perubahan BSSID/access point yang tersambung.'],
 ['event_timeline','Network Event Timeline','Lihat urutan aktivitas diagnostik tersimpan.'],
 ['auto_suggestion','Auto Diagnostic Suggestion','Saran perbaikan berbasis hasil tes aktual.']
];
let analyzerLastReport=null;
const analyzerEsc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function analyzerRenderTools(){
 const draw=(arr,id)=>$(id).innerHTML=arr.map(([action,title,desc])=>`<article class="analyzer-tool" data-tool-card="${action}"><div class="analyzer-tool-top"><h4>${analyzerEsc(title)}</h4></div><p>${analyzerEsc(desc)}</p><button type="button" data-analyzer-run="${action}">Jalankan analisis</button><pre id="an-out-${action}"></pre></article>`).join('');
 draw(analyzerCoreTools,'analyzerCore');draw(analyzerAdvancedTools,'analyzerAdvanced');
}
// Legacy 25+12 cards intentionally replaced by the compact 8-action sidebar.

function analyzerPayload(){return {host:$('anTarget').value.trim(),cidr:$('anCidr').value.trim(),port:Number($('anPort').value||443),url:$('anUrl').value.trim(),mac:$('anMac').value.trim(),dns_host:$('anDnsName').value.trim(),resolver:$('anResolver').value.trim()}}
function analyzerFormat(d){return (d.summary||'Pemeriksaan selesai.')+'\n\n'+JSON.stringify(d.data??d,null,2)}
async function analyzerRun(action){
 const out=$('netActionOutput'),btn=document.querySelector(`[data-net-action="${action}"]`);
 if(out)out.textContent='Sedang menjalankan pemeriksaan…';if(btn)btn.disabled=true;
 document.querySelectorAll('[data-net-action]').forEach(x=>x.classList.toggle('active',x===btn));
 const titles={lan_scan:'Scan LAN',gateway_stability:'Ping Gateway',traceroute:'Trace Route',ip_analyzer:'IP Analyzer',dns_lookup:'DNS Lookup',wifi_signal:'Wi-Fi Monitor',speed_monitor:'Speed Test',diagnostic_report:'Health Check'};
 $('netActionTitle').textContent=titles[action]||action;
 $('analyzerGlobalStatus').textContent='Menjalankan '+action.replaceAll('_',' ')+'…';
 try{
  let d;
  if(action==='speed_monitor'){d=await nmApi('speedtest',{});}
  else{d=await nmApi('analyze',{action,...analyzerPayload()});}
  analyzerLastReport={time:new Date().toISOString(),action,result:d};
  if(out)out.textContent=analyzerFormat(d);
  $('analyzerGlobalStatus').textContent=(d.summary||'Analisis selesai.')+' · '+new Date().toLocaleTimeString();
 }catch(e){if(out)out.textContent='GAGAL: '+e.message;$('analyzerGlobalStatus').textContent='Pemeriksaan gagal: '+e.message;}
 finally{if(btn)btn.disabled=false;}
}
document.querySelectorAll('[data-net-action]').forEach(b=>b.addEventListener('click',()=>{if(b.dataset.netAction==='gateway_stability'){let g=$('nmGateway').textContent;if(g&&g!=='—')$('anTarget').value=g;}analyzerRun(b.dataset.netAction)}));
$('analyzerExport').onclick=()=>{if(!analyzerLastReport){alert('Belum ada hasil analisis untuk diekspor.');return}let content='VruzyPro · Network Analyzer\nWaktu: '+analyzerLastReport.time+'\nAksi: '+analyzerLastReport.action+'\n\n'+analyzerFormat(analyzerLastReport.result);toolDownload('network-analyzer-'+analyzerLastReport.action+'-'+new Date().toISOString().slice(0,10)+'.txt',content)};
$('analyzerHistoryReload').onclick=()=>analyzerRun('event_timeline');
$('routerProfileDetect').onclick=nmRun(async()=>{await netmonInfo();await routerProfileRefresh()});
$('routerProfileSave').onclick=nmRun(async()=>{let gateway=$('routerProfileGateway').value.trim(),username=$('routerProfileUser').value.trim(),password=$('routerProfilePass').value;if(!gateway||!username||!password)throw Error('Isi gateway, username, dan password router.');let d=await nmApi('router-profile-save',{gateway,name:$('routerProfileName').value.trim(),username,password});$('routerProfilePass').value='';$('routerProfileStatus').textContent='Profil '+d.name+' tersimpan terenkripsi untuk '+d.gateway+'.';await routerProfileRefresh()});
async function routerProfileRefresh(){try{let d=await nmApi('router-profiles');let g=d.gateway||'';$('routerProfileGateway').value=g;$('routerProfileStatus').textContent=d.matched?'Profil cocok: '+d.matched.name+' · '+d.matched.gateway:(g?'Gateway terdeteksi. Belum ada profil tersimpan untuk gateway ini.':'Gateway belum terdeteksi.');$('routerProfileList').innerHTML=(d.items||[]).map(x=>`<div class="net-item"><div><b>${analyzerEsc(x.name||'Router')}</b><div class="s">${analyzerEsc(x.gateway)} · Username: ${analyzerEsc(x.username||'—')}</div></div><div class="net-actions"><button data-router-profile="reveal" data-id="${x.id}">Tampilkan</button><button data-router-profile="delete" data-id="${x.id}">Hapus</button></div></div>`).join('')||'<p class="s">Belum ada profil router.</p>';document.querySelectorAll('[data-router-profile]').forEach(b=>b.onclick=nmRun(async()=>{if(b.dataset.routerProfile==='delete'){if(!confirm('Hapus profil router ini?'))return;await nmApi('router-profile-delete',{id:Number(b.dataset.id)});await routerProfileRefresh();return}let v=await nmApi('router-profile-reveal',{id:Number(b.dataset.id)});$('routerProfileStatus').textContent='Gateway '+v.gateway+' · Username: '+v.username+' · Password: '+v.password;try{await navigator.clipboard.writeText(v.password)}catch(_){}}))}catch(e){$('routerProfileStatus').textContent=e.message}}

let nmRunning=false,nmPingTimer=null,nmSeries={};
function nmHostValues(){return [...new Set($('nmHosts').value.split(/[ ,;\n]+/).map(x=>x.trim()).filter(Boolean))].slice(0,8)}
function nmSpark(values){let good=values.filter(v=>v!==null);if(!good.length)return '';let lo=Math.min(...good,0),hi=Math.max(...good,1),span=Math.max(1,hi-lo);let pts=values.map((v,i)=>v===null?null:[i*100/Math.max(1,values.length-1),34-((v-lo)/span)*29]).filter(Boolean);return '<svg class="net-plot" viewBox="0 0 100 38" preserveAspectRatio="none"><polyline fill="none" stroke="#2563eb" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" points="'+pts.map(p=>p.join(',')).join(' ')+'"/></svg>'}
function nmRenderPing(){let items=Object.entries(nmSeries);$('nmPingCards').innerHTML=items.map(([host,d])=>{let avg=d.ok?d.sum/d.ok:null,loss=d.sent?100*(d.sent-d.ok)/d.sent:0;let last=d.hist.length?d.hist[d.hist.length-1]:null;let tag=last===null?'Terputus':last<60?'Bagus':last<150?'Sedang':'Lambat';return '<div class="net-host-card"><div class="net-host-top"><b>'+esc(host)+'</b><span class="net-tag '+(last!==null&&last<60?'good':last===null?'warn':'')+'">'+tag+'</span></div>'+nmSpark(d.hist)+'<div class="net-host-numbers"><span>Saat ini <strong>'+(last===null?'Timeout':last.toFixed(0)+' ms')+'</strong></span><span>Rata-rata <strong>'+(avg===null?'—':avg.toFixed(1)+' ms')+'</strong></span><span>Loss <strong>'+loss.toFixed(0)+'%</strong></span></div></div>'}).join('')||'<p class="net-hint">Masukkan host, lalu mulai monitoring.</p>'}
async function nmPingOnce(){let hosts=nmHostValues();if(!hosts.length)throw Error('Masukkan minimal satu host.');$('nmPingStatus').textContent='Memeriksa '+hosts.length+' host…';let d=await nmApi('ping',{hosts});for(let x of d.results){let a=nmSeries[x.host]||(nmSeries[x.host]={hist:[],sent:0,ok:0,sum:0});a.sent++;a.hist.push(x.ms===null?null:Number(x.ms));if(a.hist.length>30)a.hist.shift();if(x.ms!==null){a.ok++;a.sum+=Number(x.ms)}}nmRenderPing();$('nmPingStatus').textContent='Pemeriksaan terakhir: '+new Date().toLocaleTimeString()+' · '+d.results.filter(x=>x.ms!==null).length+'/'+d.results.length+' host merespons.'}
async function nmLoop(){if(!nmRunning)return;try{await nmPingOnce()}catch(e){$('nmPingStatus').textContent=e.message}if(nmRunning)nmPingTimer=setTimeout(nmLoop,2500)}
$('nmStart').onclick=nmRun(async()=>{if(nmRunning)return;nmRunning=true;$('nmStart').disabled=true;$('nmStop').disabled=false;await nmLoop()});
$('nmStop').onclick=()=>{nmRunning=false;clearTimeout(nmPingTimer);$('nmStart').disabled=false;$('nmStop').disabled=true;$('nmPingStatus').textContent='Monitoring dihentikan.'};
$('nmPingOnce').onclick=nmRun(nmPingOnce);
async function netmonInfo(){try{$('nmInfoStatus').textContent='Mengambil informasi jaringan…';let d=await nmApi('info');$('nmLocalIp').textContent=d.local_ip||'—';$('nmGateway').textContent=d.gateway||'—';$('nmPublicIp').textContent=d.public_ip||'Tidak tersedia';$('nmSsid').textContent=d.wifi?.ssid||'Tidak terdeteksi';$('nmRssi').textContent=d.wifi?.rssi!=null?d.wifi.rssi+' dBm':'—';$('nmLink').textContent=d.wifi?.link_speed_mbps!=null?d.wifi.link_speed_mbps+' Mbps':'—';$('nmInfoStatus').textContent=d.wifi_error||'Informasi berhasil diperbarui.'}catch(e){$('nmInfoStatus').textContent=e.message}}
$('nmRefresh').onclick=nmRun(netmonInfo);
$('nmWifiScan').onclick=nmRun(async()=>{let box=$('nmWifiResults');box.innerHTML='<p class="net-status">Memindai Wi-Fi sekitar…</p>';let d=await nmApi('wifi-scan');box.innerHTML=(d.items||[]).map(x=>'<div class="net-item"><div><strong>'+esc(x.ssid||'(SSID tersembunyi)')+'</strong><div class="s">'+esc(x.bssid||'')+' · '+esc(x.frequency_mhz||'—')+' MHz · Kanal '+esc(x.channel??'—')+'</div></div><span class="net-tag '+(x.rssi>-60?'good':x.rssi>-75?'':'warn')+'">'+esc(x.rssi)+' dBm</span></div>').join('')||'<p class="net-hint">Tidak ada jaringan yang ditemukan.</p>'});
$('nmWifiImport').onclick=nmRun(async()=>{let qr=$('nmWifiQr').value.trim();if(!qr.startsWith('WIFI:'))throw Error('Tempel isi QR Wi-Fi yang diawali WIFI:.');let d=await nmApi('wifi-qr-import',{qr});$('nmWifiSaveStatus').textContent='Tersimpan terenkripsi: '+d.ssid+' ('+d.security+').'; $('nmWifiQr').value='';await nmLoadSavedWifi()});
async function nmLoadSavedWifi(){let d=await nmApi('wifi-saved');$('nmWifiSavedList').innerHTML=(d.items||[]).map(x=>'<div class="net-item" data-wifi-row="'+esc(x.id)+'"><div style="min-width:0"><strong>'+esc(x.ssid)+'</strong><div class="s">'+esc(x.security)+' · disimpan '+esc(x.created_at)+'</div><div class="s" id="wifi-pass-'+esc(x.id)+'">Password: ••••••••</div></div><div class="net-actions" style="margin:0;flex:0 0 auto"><button type="button" data-wifi-action="toggle" data-wifi-id="'+esc(x.id)+'">Tampilkan</button><button type="button" data-wifi-action="copy" data-wifi-id="'+esc(x.id)+'">Salin</button><button type="button" data-wifi-action="delete" data-wifi-id="'+esc(x.id)+'">Hapus</button></div></div>').join('')||'<p class="net-hint">Belum ada kredensial tersimpan.</p>';document.querySelectorAll('[data-wifi-action]').forEach(b=>b.onclick=nmRun(async()=>{let id=b.dataset.wifiId,row=b.closest('[data-wifi-row]'),out=$('wifi-pass-'+id),action=b.dataset.wifiAction;if(action==='delete'){if(!confirm('Hapus kredensial Wi-Fi '+(row?.querySelector('strong')?.textContent||'ini')+'?'))return;await nmApi('wifi-delete',{id});$('nmWifiSaveStatus').textContent='Kredensial dihapus.';await nmLoadSavedWifi();return}let v=await nmApi('wifi-reveal',{id});if(action==='toggle'){let shown=b.dataset.shown==='1';if(shown){out.textContent='Password: ••••••••';b.dataset.shown='0';b.textContent='Tampilkan'}else{out.textContent='Password: '+v.password;b.dataset.shown='1';b.textContent='Sembunyikan'}$('nmWifiSaveStatus').textContent='Password '+v.ssid+(shown?' disembunyikan.':' ditampilkan.');return}if(action==='copy'){try{await navigator.clipboard.writeText(v.password);$('nmWifiSaveStatus').textContent='Password '+v.ssid+' disalin ke clipboard.'}catch(e){prompt('Salin password Wi-Fi '+v.ssid+':',v.password)}return}}))}
$('nmWifiSaved').onclick=nmRun(nmLoadSavedWifi);
async function nmLoadLanClients(){ $('nmLanStatus').textContent='Memindai perangkat di jaringan Wi-Fi/LAN yang sedang digunakan…';$('nmLanResults').innerHTML='';let d=await nmApi('lan-scan',{});$('nmDeviceCount').textContent=String(d.count??0);$('nmDevicePingCount').textContent=String(d.responding_count??0);$('nmDeviceArpCount').textContent=String(d.neighbor_count??0);$('nmLanStatus').textContent='Jaringan '+d.subnet+' · '+d.count+' perangkat terdeteksi (termasuk HP ini).';$('nmLanResults').innerHTML=(d.devices||d.items||[]).map(x=>'<div class="net-item"><div><strong>'+esc(x.ip)+'</strong><div class="s">'+esc(x.mac||'MAC belum tersedia')+' · '+esc(x.source||'Deteksi jaringan')+'</div></div><span class="net-tag '+(x.latency_ms!=null?'good':'')+'">'+(x.latency_ms!=null?esc(x.latency_ms)+' ms':'Terlihat di ARP')+'</span></div>').join('')||'<p class="net-hint">Belum ada perangkat lain yang terdeteksi. Coba ulangi saat perangkat lain aktif dan tersambung ke Wi-Fi yang sama.</p>';}
$('nmLanScan').onclick=nmRun(nmLoadLanClients);$('nmClientRefresh').onclick=nmRun(nmLoadLanClients);
$('nmDnsGo').onclick=nmRun(async()=>{let d=await nmApi('dns',{host:$('nmDnsHost').value.trim()});$('nmDnsOutput').textContent='Host: '+d.host+'\nWaktu: '+d.elapsed_ms+' ms\nAlamat IP:\n'+d.addresses.join('\n')});
$('nmTraceGo').onclick=nmRun(async()=>{$('nmTraceOutput').textContent='Menelusuri rute…';let d=await nmApi('trace',{host:$('nmTraceHost').value.trim()});$('nmTraceOutput').textContent=d.output||'Tidak ada hasil traceroute.'});
function speedNum(id,v,unit){$(id).innerHTML=(v==null||!Number.isFinite(Number(v))?'—':Number(v).toFixed(2))+' <small>'+unit+'</small>'}
function speedGauge(v){let arc=$('nmGaugeArc'),n=Math.max(0,Number(v)||0),pct=Math.min(1,Math.log10(n+1)/Math.log10(1001));arc.style.strokeDashoffset=String(393-(393*pct));$('nmSpeedValue').textContent=n.toFixed(2)}
$('nmSpeedGo').onclick=nmRun(async()=>{let b=$('nmSpeedGo');b.disabled=true;$('nmSpeedPhase').textContent='TEST IN PROGRESS';$('nmSpeedValue').textContent='…';$('nmSpeedPing').innerHTML='— <small>ms</small>';$('nmSpeedDown').innerHTML='— <small>Mbps</small>';$('nmSpeedUp').innerHTML='— <small>Mbps</small>';$('nmSpeedStatus').textContent='Mengukur ping dan memilih server…';$('nmSpeedServer').textContent='Mencari server terdekat…';$('nmSpeedSponsor').textContent='—';$('nmSpeedOutput').hidden=true;try{let d=await nmApi('speedtest',{});if(d.ping_ms!=null)speedNum('nmSpeedPing',d.ping_ms,'ms');if(d.download_mbps!=null){speedNum('nmSpeedDown',d.download_mbps,'Mbps');speedGauge(d.download_mbps)}if(d.upload_mbps!=null)speedNum('nmSpeedUp',d.upload_mbps,'Mbps');$('nmSpeedServer').textContent=d.server||'Server otomatis';$('nmSpeedSponsor').textContent=d.sponsor||'—';$('nmSpeedPhase').textContent='DOWNLOAD SPEED';$('nmSpeedStatus').textContent='Pengujian selesai. Hasil dapat berbeda tergantung kondisi jaringan dan server.';if(d.output){$('nmSpeedOutput').hidden=false;$('nmSpeedOutput').textContent=d.output}}catch(e){$('nmSpeedPhase').textContent='TEST FAILED';$('nmSpeedStatus').textContent=e.message;$('nmSpeedOutput').hidden=false;$('nmSpeedOutput').textContent=e.message}finally{b.disabled=false}});



// Five operator modules / fifteen actionable tools.
let toolFiberLast=null,toolLastQuality=null,toolDiagLog=[];
const toolDownload=(name,text,mime='text/plain;charset=utf-8')=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:mime}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)};
async function toolHealthRun(){let d=await api('/api/health');let c=d.counts||{},dep=d.dependencies||{};let status=d.ok?'SEHAT':'PERLU PERHATIAN';$('toolHealthOut').innerHTML='<b>'+status+'</b><br>SQLite: '+esc(d.integrity)+' · Foreign key error: '+d.foreign_key_errors+'<br>Tabel hilang: '+esc((d.missing_tables||[]).join(', ')||'Tidak ada')+'<br>Data: '+Object.entries(c).map(([k,v])=>esc(k)+' '+v).join(' · ')+'<br>Termux: '+Object.entries(dep).map(([k,v])=>esc(k)+': '+(v?'OK':'belum ada')).join(' · ')+'<br>Python '+esc(d.python)}
$('toolHealth').onclick=nmRun(toolHealthRun);
$('toolBackup').onclick=nmRun(async()=>{let r=await fetch('/api/backup',{headers:{'X-RouterManager':'1'}});if(!r.ok)throw Error('Backup gagal: HTTP '+r.status);let blob=await r.blob(),u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download='routermanager-verified-'+new Date().toISOString().replace(/[:.]/g,'-')+'.db';a.click();setTimeout(()=>URL.revokeObjectURL(u),1500);$('toolHealthOut').textContent='Backup database berhasil dibuat dan diunduh. Sertakan file router_manager.db.credential.key untuk memulihkan password terenkripsi.'});
$('toolQuality').onclick=nmRun(async()=>{await load();let groups={},duplicates=[],missing=[],stale=[],now=Date.now();for(let x of all){let ph=(x.phone||'').replace(/\D/g,'');if(ph.length>=8)(groups[ph]||(groups[ph]=[])).push(x);let gaps=[];if(!x.phone)gaps.push('HP');if(!x.address)gaps.push('alamat');if(!x.area)gaps.push('area');if(gaps.length)missing.push({id:x.id,name:x.name,gaps:gaps.join('/')});let t=Date.parse(String(x.updated_at||'').replace(' ','T'));if(!Number.isFinite(t)||now-t>30*86400000)stale.push({id:x.id,name:x.name,updated_at:x.updated_at||'tidak ada tanggal'})}for(let [phone,rows] of Object.entries(groups))if(rows.length>1)duplicates.push({phone,customers:rows.map(x=>x.id+' · '+x.name)});toolLastQuality={duplicates,missing,stale};$('toolQualityOut').innerHTML='<b>Audit selesai</b><br>Nomor HP duplikat: '+duplicates.length+' grup<br>Data kurang lengkap: '+missing.length+' pelanggan<br>Belum diperbarui >30 hari / tanpa tanggal: '+stale.length+' pelanggan'+(duplicates.length?'<hr><b>Duplikat</b>'+duplicates.slice(0,10).map(x=>'<p>'+esc(x.phone)+' → '+esc(x.customers.join(' | '))+'</p>').join(''):'')+(missing.length?'<hr><b>Data kurang</b>'+missing.slice(0,10).map(x=>'<p>'+esc(x.id+' · '+x.name+' — '+x.gaps)+'</p>').join(''):'')+(stale.length?'<hr><b>Data lama</b>'+stale.slice(0,10).map(x=>'<p>'+esc(x.id+' · '+x.name+' — '+x.updated_at)+'</p>').join(''):'')});
$('toolQualityCsv').onclick=nmRun(async()=>{if(!toolLastQuality)await $('toolQuality').onclick();if(!toolLastQuality)throw Error('Audit belum berhasil.');let rows=[['jenis','identitas','detail']];for(let x of toolLastQuality.duplicates)rows.push(['HP_DUPLIKAT',x.phone,x.customers.join(' | ')]);for(let x of toolLastQuality.missing)rows.push(['DATA_KURANG',x.id+' '+x.name,x.gaps]);for(let x of toolLastQuality.stale)rows.push(['DATA_LAMA',x.id+' '+x.name,x.updated_at]);let csv='\ufeff'+rows.map(r=>r.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');toolDownload('audit-pelanggan.csv',csv,'text/csv;charset=utf-8')});
function toolExtractFiber(){let raw=$('toolFiberText').value.replace(/[–—−]/g,'-'),odc='',odp='',sn='';let mo=raw.match(/\bODC\b\s*[:#=\-]?\s*((?:BTM\s*)?\d{3,4})\b/i),mp=raw.match(/\bODP\b\s*[:#=\-]?\s*([A-Z0-9][A-Z0-9./_\-]{2,50})/i),mc=raw.match(/\b(BTM\d{3,4})\s*[-/]\s*([A-Z]\d{1,2})\s*[-/]\s*(\d{1,3})\b/i),ms=raw.match(/\b(?:SN|Serial(?: Number)?)\s*[:#=\-]?\s*([A-Z0-9-]{4,})/i);odc=mo?mo[1].replace(/\s/g,'').toUpperCase():(mc?mc[1].toUpperCase():'');odp=mp?mp[1].trim().toUpperCase():(mc?mc[2].toUpperCase()+'-'+mc[3].padStart(3,'0'):'');let full=odp.match(/\b(BTM\d{3,4})[-/]([A-Z]\d{1,2})[-/](\d{1,3})\b/i);if(full){odc=odc||full[1].toUpperCase();odp=full[2].toUpperCase()+'-'+full[3].padStart(3,'0')}sn=ms?ms[1].toUpperCase():'';toolFiberLast={odc,odp,sn};$('toolFiberOut').textContent=(odc?'ODC: '+odc:'ODC belum terbaca')+' · '+(odp?'ODP: '+odp:'ODP belum terbaca')+(sn?' · SN: '+sn:'');if(!odc||!odp)throw Error('Kode belum lengkap. Periksa teks Data ONU atau isi ODC/ODP secara manual.');return toolFiberLast}
$('toolFiberExtract').onclick=nmRun(async()=>{toolExtractFiber()});
$('toolFiberSave').onclick=nmRun(async()=>{let r=toolExtractFiber(),id=$('toolFiberCid').value.trim();if(!id)throw Error('Isi ID pelanggan terlebih dahulu.');let d=await api('/api/fiber-link',{method:'POST',body:JSON.stringify({id,odc:r.odc,odp:r.odp,sn:r.sn})});$('toolFiberOut').textContent='Tersimpan untuk '+d.id+': '+d.odc+' / '+d.odp+' · '+(d.mapped?d.router+' VLAN '+d.vlan_id:'ODC belum punya mapping Router/VLAN') ;await load()});
$('toolFiberMap').onclick=nmRun(async()=>{let r=toolExtractFiber(),d=await api('/api/fiber-map?odc='+encodeURIComponent(r.odc));let m=d.mapping;$('toolFiberOut').innerHTML='<b>'+esc(d.odc)+'</b> · '+(m?('Router '+esc(m.router_name)+' · VLAN '+m.vlan_id+' · '+esc(m.area||'')):'Belum ada pemetaan Router/VLAN')+'<br>ODP terdaftar: '+d.odps.length+(d.odps.length?'<br>'+d.odps.map(x=>esc(x.id)).join(', '):'')});
$('toolWifiLoad').onclick=nmRun(async()=>{let d=await nmApi('wifi-saved');let box=$('toolWifiOut');box.innerHTML=(d.items||[]).map(x=>'<div class="net-item" data-wifi-row="'+esc(x.id)+'"><div style="min-width:0"><b>'+esc(x.ssid)+'</b><div class="s">'+esc(x.security)+' · Password: ••••••••</div><div class="s" id="tool-wifi-pass-'+esc(x.id)+'"></div></div><div class="net-actions" style="margin:0;flex:0 0 auto"><button data-tool-wifi="show" data-id="'+esc(x.id)+'">Tampilkan</button><button data-tool-wifi="copy" data-id="'+esc(x.id)+'">Salin</button><button data-tool-wifi="del" data-id="'+esc(x.id)+'">Hapus</button></div></div>').join('')||'<p class="net-hint">Belum ada Wi-Fi tersimpan.</p>';box.querySelectorAll('[data-tool-wifi]').forEach(b=>b.onclick=nmRun(async()=>{let id=b.dataset.id,row=b.closest('[data-wifi-row]'),out=$('tool-wifi-pass-'+id),action=b.dataset.toolWifi;if(action==='del'){if(!confirm('Hapus Wi-Fi ini?'))return;await nmApi('wifi-delete',{id});await $('toolWifiLoad').onclick();return}let d=await nmApi('wifi-reveal',{id});if(action==='show'){let active=b.dataset.active==='1';out.textContent=active?'':'Password: '+d.password;b.dataset.active=active?'0':'1';b.textContent=active?'Tampilkan':'Sembunyikan'}else{try{await navigator.clipboard.writeText(d.password);$('toolWifiOut').insertAdjacentHTML('afterbegin','<p class="s">Password '+esc(d.ssid)+' disalin.</p>')}catch(e){prompt('Salin password '+d.ssid+':',d.password)}}}))});
$('toolSubnet').onclick=nmRun(async()=>{let val=$('toolCidr').value.trim(),parts=val.split('/'),oct=parts[0].split('.').map(Number),prefix=parts.length>1?Number(parts[1]):24;if(oct.length!==4||oct.some(v=>!Number.isInteger(v)||v<0||v>255)||!Number.isInteger(prefix)||prefix<0||prefix>32)throw Error('Format CIDR tidak valid. Contoh 192.168.1.10/24');let ip=oct.reduce((n,v)=>n*256+v,0),size=2**(32-prefix),network=Math.floor(ip/size)*size,broadcast=network+size-1,fmt=n=>[Math.floor(n/16777216)%256,Math.floor(n/65536)%256,Math.floor(n/256)%256,n%256].join('.'),hosts=prefix>=31?size:Math.max(0,size-2);$('toolSubnetOut').textContent='Alamat: '+fmt(ip)+'/'+prefix+'\nNetwork: '+fmt(network)+'\nBroadcast: '+fmt(broadcast)+'\nRentang host: '+(prefix>=31?'—':fmt(network+1)+' – '+fmt(broadcast-1))+'\nJumlah alamat: '+size+'\nHost usable: '+hosts;toolDiagLog.push('Subnet '+val+': network '+fmt(network)+', broadcast '+fmt(broadcast)+', hosts '+hosts)});
$('toolPortCheck').onclick=nmRun(async()=>{let host=$('toolPortHost').value.trim(),port=Number($('toolPortNum').value);if(!host||!Number.isInteger(port))throw Error('Isi IP dan port.');let d=await nmApi('port-check',{host,port});let line=d.host+':'+d.port+' '+(d.open?'OPEN':'CLOSED / FILTERED')+' · '+d.elapsed_ms+' ms · '+d.detail;$('toolDiagOut').textContent=line;toolDiagLog.push(line)});
$('toolDiagExport').onclick=nmRun(async()=>{if(!toolDiagLog.length)throw Error('Belum ada hasil diagnostik untuk diekspor.');toolDownload('laporan-diagnostik-jaringan-'+new Date().toISOString().slice(0,10)+'.txt',['VruzyPro · Diagnostik Jaringan',new Date().toString(),'','',...toolDiagLog].join('\n'))});


/* notifikasi pengganti popup + Enter untuk login */
window.alert=m=>{let t=document.createElement('div');t.className='toast'+(/berhasil|tersimpan/i.test(m)?' ok':'');t.setAttribute('role','alert');t.textContent=m;(document.querySelector('dialog[open]')||document.body).append(t);setTimeout(()=>t.remove(),4500)};
['suUser','suPass'].forEach(i=>document.getElementById(i).addEventListener('keydown',e=>{if(e.key==='Enter')document.getElementById('suLoginBtn').click()}));



/* rapi5 */
(()=>{let G={'IP':'ip_analyzer subnet_calculator gateway_detect public_ip interface_info','DNS':'dns_lookup dns_benchmark dns_failover http_response ssl_check','LAN':'lan_scan mac_vendor device_vendor ip_conflict duplicate_ip','Kualitas':'ping_monitor packet_loss latency_history quality_score gateway_stability','Rute':'traceroute routing_table route_change port_check mtu_check','Wi-Fi':'wifi_signal wifi_channel wifi_roaming dhcp_info speed_monitor','Trafik':'traffic_monitor bandwidth_monitor uptime_tracker connection_history event_timeline','Laporan':'diagnostic_report auto_suggestion'};
let box=document.createElement('div'),c=document.createElement('div'),l=document.createElement('div');box.className='pane';c.className='cat';l.className='items';box.append(c,l);
let nama=id=>id.split('_').map(w=>/^(ip|dns|lan|mac|http|ssl|wifi|mtu|dhcp)$/.test(w)?w.toUpperCase():w[0].toUpperCase()+w.slice(1)).join(' ');
for(let k in G){let t=document.createElement('button');t.textContent=k;t.onclick=()=>{[...c.children].forEach(x=>x.classList.toggle('on',x===t));l.replaceChildren(...G[k].split(' ').map(id=>{let b=document.createElement('button');b.textContent=nama(id);b.onclick=async()=>{b.disabled=true;try{await analyzerRun(id);document.getElementById('netActionOutput').scrollIntoView({block:'center'})}catch(e){alert(e.message)}b.disabled=false};return b}))};c.append(t)}
let w=document.querySelector('#netmon .net-workspace');w.parentNode.insertBefore(box,w);c.firstChild.click()})();

/* super2 */
(()=>{let $=i=>document.getElementById(i),app=$('suApp');
for(let d of [...app.querySelectorAll(':scope>details')]){let last=d;for(let h of [...d.querySelectorAll(':scope>h3')]){let n=document.createElement('details'),m=document.createElement('summary');n.className='pane';m.textContent=h.textContent;n.append(m);while(h.nextSibling&&h.nextSibling.nodeName!=='H3')n.append(h.nextSibling);h.remove();last.after(n);last=n}}
let nm=[['PROFIL','Profil pelanggan'],['EKSTRAKSI','Baca SPK dari gambar'],['INTEGRASI','ERPRO'],['Manajemen','Teknisi dan akun'],['Inventaris ODP','ODP'],['Inventaris ODC','Tambah ODC'],['Pemetaan','Pilih VLAN'],['Koordinat','Lokasi dan peta'],['Riwayat','Redaman ONU'],['Perintah','SPK teknisi']];
for(let d of app.querySelectorAll('details')){let m=d.querySelector('summary'),x=nm.find(a=>m.textContent.startsWith(a[0]));if(x)m.textContent=x[1];d.open=false;d.addEventListener('toggle',()=>{let e=$('suMap');if(d.open&&e._map)setTimeout(()=>e._map.invalidateSize(),50)})}
let box=document.createElement('div'),sel=document.createElement('select'),info=document.createElement('div'),use=document.createElement('button'),rows=[];
box.className='vbox';info.className='vinfo';use.textContent='Pakai untuk pelanggan';use.className='net-primary';box.append(sel,info,use);$('vlanList').before(box);
let show=()=>{let r=rows.find(x=>x.id===sel.value);use.disabled=!r||!r.vlan;info.replaceChildren(...(r?[['ODC',r.id],['Area',r.area],['Router',r.router],['VLAN',r.vlan]]:[]).map(([k,v])=>{let e=document.createElement('div'),a=document.createElement('small'),b=document.createElement('b');a.textContent=k;b.textContent=v||'-';e.append(a,b);return e}))};
sel.onchange=show;
use.onclick=()=>{let r=rows.find(x=>x.id===sel.value);$('masterOdc').value=r.id;$('masterRouter').value=r.router;$('masterVlan').value=r.vlan;let d=$('masterOdc').closest('details');d.open=true;d.scrollIntoView()};
let t,load=async()=>{let o=(await suApi('odcs')).items,v=(await suApi('vlans')).items,m={};for(let x of o)m[x.id]={id:x.id,area:x.area||x.name};for(let x of v)m[x.odc_id]={id:x.odc_id,area:x.area||(m[x.odc_id]||{}).area,router:x.router_name,vlan:x.vlan_id};
rows=Object.values(m).sort((a,b)=>a.id.localeCompare(b.id));let old=sel.value;sel.replaceChildren(new Option('Pilih ODC / VLAN…',''),...rows.map(r=>new Option(r.id+' · '+(r.area||'-')+(r.vlan?' · VLAN '+r.vlan:' · belum ada VLAN'),r.id)));sel.value=old;show()};
new MutationObserver(()=>{clearTimeout(t);t=setTimeout(()=>load().catch(e=>alert(e.message)),150)}).observe($('vlanList'),{childList:true})})();

/* wifihitung */
(()=>{let make=(t,x,c)=>{let e=document.createElement(t);if(x)e.textContent=x;if(c)e.className=c;return e};
let box=make('div','','pane'),btn=make('button','Cek perangkat di WiFi ini','net-primary'),total=make('h3'),list=make('div'),link=make('a','','btn');
btn.style.width='100%';link.target='_blank';link.hidden=true;box.append(btn,total,list,link);
btn.onclick=async()=>{btn.disabled=true;total.textContent='Memindai, tunggu sebentar…';list.replaceChildren();link.hidden=true;
try{let d=await nmApi('lan-scan',{});let other=d.devices.filter(x=>x.ip!==d.local_ip&&x.ip!==d.gateway);
total.textContent=other.length+' perangkat lain terdeteksi'+(d.ssid?' di '+d.ssid:'');
list.replaceChildren(...d.devices.map(x=>make('p',x.ip+(x.ip===d.local_ip?' · HP ini':x.ip===d.gateway?' · Router':'')+(x.mac?' · '+x.mac:''))),make('p','Perangkat yang sedang tidur atau menolak ping bisa tidak terhitung.','s'));
if(d.gateway){link.href='http://'+d.gateway;link.textContent='Buka halaman router untuk daftar lengkap';link.hidden=false}}
catch(e){total.textContent=e.message}btn.disabled=false};
let n=document.getElementById('netmon');n.insertBefore(box,n.querySelector('.cat')?.parentNode||n.querySelector('.net-workspace'))})();

/* Animasi ketukan tombol */
document.addEventListener('pointerdown',e=>{
  const b=e.target.closest('button,.btn');
  if(!b||b.disabled)return;
  const r=b.getBoundingClientRect(),d=Math.hypot(r.width,r.height)*2,i=document.createElement('i');
  i.className='ripple';
  i.style.cssText=`width:${d}px;height:${d}px;left:${e.clientX-r.left-d/2}px;top:${e.clientY-r.top-d/2}px`;
  b.appendChild(i);b.classList.add('ditekan');
  setTimeout(()=>b.classList.remove('ditekan'),140);
  setTimeout(()=>i.remove(),600);
});
</script></body></html>
'''


LOG = "INSERT INTO history(cid,ts,status,note) VALUES(NEW.id,datetime('now','localtime'),NEW.status,NEW.note);"
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS history(cid TEXT, ts TEXT, status TEXT, note TEXT)',
    'CREATE TABLE IF NOT EXISTS onu(cid TEXT PRIMARY KEY, sn TEXT, odp TEXT, redaman TEXT)',
    'CREATE TABLE IF NOT EXISTS photos(cid TEXT, kind TEXT, ts TEXT, file TEXT)',
    'CREATE TABLE IF NOT EXISTS wifi_credentials(id INTEGER PRIMARY KEY AUTOINCREMENT, ssid TEXT NOT NULL, security TEXT NOT NULL, password_enc TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(ssid))',
    "CREATE TABLE IF NOT EXISTS router_profiles(id INTEGER PRIMARY KEY AUTOINCREMENT, gateway TEXT NOT NULL UNIQUE, name TEXT DEFAULT 'Router', username TEXT NOT NULL, password_enc TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS netmon_history(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, action TEXT NOT NULL, status TEXT DEFAULT 'INFO', detail TEXT DEFAULT '')",
    f"CREATE TRIGGER IF NOT EXISTS h_new AFTER INSERT ON customers WHEN NEW.status<>'UNKNOWN' BEGIN {LOG} END",
    f"CREATE TRIGGER IF NOT EXISTS h_upd AFTER UPDATE OF status ON customers WHEN NEW.status<>OLD.status AND NEW.status<>'UNKNOWN' BEGIN {LOG} END",
    """CREATE TRIGGER IF NOT EXISTS c_ren AFTER UPDATE OF id ON customers BEGIN
       UPDATE history SET cid=NEW.id WHERE cid=OLD.id; UPDATE onu SET cid=NEW.id WHERE cid=OLD.id;
       UPDATE photos SET cid=NEW.id WHERE cid=OLD.id; END""",
    """CREATE TRIGGER IF NOT EXISTS c_del AFTER DELETE ON customers BEGIN
       DELETE FROM history WHERE cid=OLD.id; DELETE FROM onu WHERE cid=OLD.id;
       DELETE FROM photos WHERE cid=OLD.id; END""",
)
PHOTO_DIR = os.path.join(os.path.dirname(DB), 'foto')


def stats():
    bad = "h.status IN ('LOS MERAH','NO INTERNET','OFFLINE') AND h.ts>=datetime('now','localtime','-30 days')"
    join_c = f'FROM history h JOIN customers c ON c.id=h.cid WHERE {bad}'
    with connect() as db:
        q = lambda sql: [list(r) for r in db.execute(sql)]
        return {'status': q(f'SELECT h.status,COUNT(*) {join_c} GROUP BY 1 ORDER BY 2 DESC'),
                'area': q(f"SELECT COALESCE(NULLIF(c.area,''),'Tanpa area'),COUNT(*) {join_c} GROUP BY 1 ORDER BY 2 DESC LIMIT 5"),
                'repeat': q(f'SELECT c.name,COUNT(*) {join_c} GROUP BY c.id HAVING COUNT(*)>1 ORDER BY 2 DESC LIMIT 5')}


def backup_bytes():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'b.db')
        with connect() as db:
            db.commit()
            out = sqlite3.connect(path)
            db.backup(out)
            out.close()
        with open(path, 'rb') as f:
            return f.read()


def restore(raw):
    if not raw.startswith(b'SQLite format 3'):
        raise ValueError('Bukan file backup')
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'r.db')
        with open(path, 'wb') as f:
            f.write(raw)
        src = sqlite3.connect(path)
        try:
            src.execute('SELECT id,name,status FROM customers LIMIT 1')
            with open(DB + '.bak', 'wb') as f:  # salinan data sebelum ditimpa
                f.write(backup_bytes())
            dst = sqlite3.connect(DB, timeout=10)
            src.backup(dst)
            dst.close()
        finally:
            src.close()


_DB_INIT_LOCK = threading.RLock()
_DB_INITIALIZED = False
_DB_SCHEMA_VERSION = 2

def _backup_database_before_migration():
    """Create a consistent SQLite backup and copy the encryption key before schema upgrades."""
    if not os.path.isfile(DB) or os.path.getsize(DB) == 0:
        return None
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = DB + '.pre_v2_' + stamp + '.bak'
    src = sqlite3.connect(DB, timeout=20)
    dst = sqlite3.connect(backup_path)
    try:
        src.backup(dst)
    finally:
        dst.close(); src.close()
    key_path = DB + '.credential.key'
    if os.path.isfile(key_path):
        shutil.copy2(key_path, backup_path + '.credential.key')
    return backup_path

def _initialize_database():
    global _DB_INITIALIZED
    with _DB_INIT_LOCK:
        if _DB_INITIALIZED:
            return
        existed = os.path.isfile(DB) and os.path.getsize(DB) > 0
        raw = sqlite3.connect(DB, timeout=20)
        raw.row_factory = sqlite3.Row
        try:
            raw.execute('PRAGMA busy_timeout=20000')
            try:
                raw.execute('PRAGMA journal_mode=WAL')
                raw.execute('PRAGMA synchronous=NORMAL')
            except sqlite3.DatabaseError:
                pass
            version = int(raw.execute('PRAGMA user_version').fetchone()[0])
            if existed and version < _DB_SCHEMA_VERSION:
                _backup_database_before_migration()
            with raw:
                raw.execute('''CREATE TABLE IF NOT EXISTS customers (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', phone TEXT DEFAULT '',
                    address TEXT DEFAULT '', area TEXT DEFAULT '', status TEXT DEFAULT 'UNKNOWN',
                    note TEXT DEFAULT '', updated_at TEXT DEFAULT '')''')
                cols = {c[1] for c in raw.execute('PRAGMA table_info(customers)')}
                if 'detail' not in cols:
                    raw.execute("ALTER TABLE customers ADD COLUMN detail TEXT DEFAULT ''")
                for sql in SCHEMA:
                    raw.execute(sql)
                # Additive indexes only: no existing records or table definitions are discarded.
                raw.execute('CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name COLLATE NOCASE)')
                raw.execute('CREATE INDEX IF NOT EXISTS idx_customers_status ON customers(status)')
                raw.execute('CREATE INDEX IF NOT EXISTS idx_history_cid_ts ON history(cid,ts)')
                raw.execute('CREATE INDEX IF NOT EXISTS idx_netmon_history_created ON netmon_history(created_at)')
                raw.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL, note TEXT NOT NULL)')
                if version < _DB_SCHEMA_VERSION:
                    raw.execute('INSERT OR IGNORE INTO schema_migrations(version,applied_at,note) VALUES(?,?,?)',
                                (_DB_SCHEMA_VERSION, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Safe additive upgrade; existing tables and records preserved'))
                    raw.execute('PRAGMA user_version=' + str(_DB_SCHEMA_VERSION))
            _DB_INITIALIZED = True
        finally:
            raw.close()

@contextmanager
def connect():
    _initialize_database()
    db = sqlite3.connect(DB, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA busy_timeout=20000')
    db.execute('PRAGMA foreign_keys=ON')
    try:
        with db:
            yield db
    finally:
        db.close()


def num(value, label, kind=float):
    """Ubah input jadi angka; koma desimal diterima (-23,5)."""
    text = str(value if value is not None else '').strip().replace(',', '.')
    try:
        n = kind(text)
        if n != n or n in (float('inf'), float('-inf')): raise ValueError
    except (ValueError, OverflowError):
        raise ValueError(f'{label} wajib berupa angka' + (' bulat' if kind is int else '') + (f', bukan "{text}"' if text else ''))
    return n

def clean_status(value):
    s = str(value or 'UNKNOWN').strip().upper().replace('_', ' ').replace('-', ' ')
    aliases = {'LOS': 'LOS MERAH', 'LOS RED': 'LOS MERAH', 'NOINET': 'NO INTERNET',
               'NO INET': 'NO INTERNET', 'NORMAL': 'ONLINE', 'CONNECTED': 'ONLINE'}
    s = aliases.get(s, s)
    return s if s in STATUSES else 'UNKNOWN'


def normalize_header(h):
    return ''.join(c for c in str(h).strip().lower() if c.isalnum())

HEADER_ALIASES = {
    'id': {'id','customerid','idpelanggan','kodepelanggan','pelangganid','nomorpelanggan'},
    'name': {'nama','name','customername','namapelanggan'},
    'address': {'alamat','address','alamatpelanggan'},
    'area': {'area','wilayah','odp','cluster','kecamatan'},
    'status': {'status','statuskoneksi','statusinternet','connectionstatus'},
    'note': {'kendala','gangguan','keluhan','laporan','note','notes','problem'},
    'phone': {'kontak','telepon','telephone','phone','nomorhp','nohp','whatsapp'},
}


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=6).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ''


def phone_ips():
    ips = []

    if os.environ.get('VRUZY_ANDROID') == '1':
        info = netmon_android_wifi_info() or {}
        if info.get('ip'):
            ips.append(info['ip'])

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('8.8.8.8', 80))
            ips.append(sock.getsockname()[0])
    except OSError:
        pass

    valid = []
    for ip in ips:
        try:
            if ipaddress.ip_address(ip).is_private and ip != '0.0.0.0':
                if ip not in valid:
                    valid.append(ip)
        except ValueError:
            pass
    return valid



def web_url(ip):
    for port, scheme in ((80, 'http'), (443, 'https')):
        try:
            with socket.create_connection((ip, port), timeout=1.5):
                return f'{scheme}://{ip}'
        except OSError:
            pass


def scan_gateways():
    # Gateway asli dari tabel rute (sebagian HP Android memblokir perintah ini)
    sure = re.findall(r'default via ([\d.]+) dev s?wlan', run(['ip', 'route', 'show', 'table', 'all']))
    ips = phone_ips()
    guesses = [ip.rsplit('.', 1)[0] + end for ip in ips for end in ('.1', '.254')]
    candidates = list(dict.fromkeys(sure + guesses + list(COMMON_GATEWAYS)))
    with ThreadPoolExecutor(10) as pool:
        urls = list(pool.map(web_url, candidates))
    found = [{'ip': ip, 'url': url or f'http://{ip}',
              'label': 'Gateway WiFi' if ip in sure else 'Kemungkinan gateway' if ip in guesses else 'Alamat umum modem'}
             for ip, url in zip(candidates, urls) if url or ip in sure]
    return {'phone_ip': ', '.join(ips), 'found': found}


MONTHS = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7,
          'agu': 8, 'agt': 8, 'ags': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'des': 12}


def ocr_lines(image):
    if os.environ.get('VRUZY_ANDROID') != '1':
        raise ValueError('OCR screenshot saat ini khusus aplikasi Android')
    try:
        from java import jclass
        bridge = jclass('com.vruzypro.app.AndroidOcrBridge')
        data = json.loads(str(bridge.recognize(image)))
    except Exception as e:
        raise ValueError('OCR Android gagal: ' + str(e)[:220])
    if not isinstance(data, dict):
        raise ValueError('Hasil OCR Android tidak valid')
    if data.get('error'):
        raise ValueError('OCR Android gagal: ' + str(data.get('error'))[:220])
    try:
        width = int(data.get('width') or 0)
        words = []
        for item in data.get('words') or []:
            text = str(item.get('text') or '').strip()
            if text:
                # Urutan wajib (y, x, teks): to_rows() dan filter kolom membaca tuple dengan urutan ini.
                words.append((float(item.get('y') or 0), float(item.get('x') or 0), text))
    except (TypeError, ValueError, AttributeError):
        raise ValueError('Hasil OCR Android tidak valid')
    if width <= 0:
        raise ValueError('Ukuran gambar tidak terbaca')
    if not words:
        raise ValueError('Teks tidak terbaca. Gunakan screenshot asli yang jelas dan tidak terpotong.')
    return width, words



def to_rows(width, words):
    rows = []
    for y, x, t in sorted(words):
        if rows and y - rows[-1][0] < width * 0.018:
            rows[-1][1].append((x, t))
        else:
            rows.append((y, [(x, t)]))
    return [(y, sorted(ws)) for y, ws in rows]


def join(words):
    return ' '.join(t for _, t in words).strip(' :')


LABELS = ('Jenis SPK', 'Status Pengerjaan', 'Status Tagihan', 'Tgl. Pengerjaan', 'Tgl. Permintaan',
          'Nomor SPK', 'Pengirim', 'Teknisi', 'Catatan', 'Data Onu', 'Jenis Gangguan',
          'Waktu Gangguan', 'Keterangan', 'Penyebab', 'Perbaikan')


def parse_date(text):
    d = re.search(r'(\d{1,2}) ?([A-Za-z]{3})\w* (\d{4}) (\d\d)\W(\d\d)', text)
    if not d or d[2].lower() not in MONTHS:
        return ''
    return f'{d[3]}-{MONTHS[d[2].lower()]:02}-{int(d[1]):02} {d[4]}:{d[5]}:00'


def parse_detail(width, rows):
    lines = [join(ws) for _, ws in rows]
    head = next((i for i, t in enumerate(lines[:-1]) if 'Nama' in t and 'Pelanggan' in t), None)
    value = lines[head + 1].rsplit(' ', 1) if head is not None else []
    if len(value) != 2 or not re.search(r'\d{4}', value[1]):
        raise ValueError('Nama / No. Pelanggan tidak terbaca. SS harus memuat bagian Data Pelanggan')
    name, cid = value
    text = '\n'.join(lines)
    phone = re.search(r'(?<![\d/-])(?:0|\+?62)\d{8,13}(?![\d/-])', text)
    email = re.search(r'\S+@\S+', text)
    data, current = {}, None
    for _, ws in rows:
        label = join([w for w in ws if w[0] < width * 0.39])
        val = join([w for w in ws if w[0] >= width * 0.39])
        key = next((k for k in LABELS if normalize_header(label).startswith(normalize_header(k))), None)
        if key:
            current = key
            data[key] = [val] if val else []
        elif current == 'Data Onu' and label and re.match(r'^(ODC|ODP|SN|SERIAL(?: NUMBER)?|MODEL ONU|MAC)\b', label.strip(), re.I):
            # OCR sering menaruh nama field di kolom kiri dan nilainya di kanan.
            # Pertahankan nama field agar ODC/ODP tidak hilang saat digabung.
            data[current].append(label.strip()+(': '+val if val else ':'))
        elif label and (not val or 'BUKTI' in label):
            current = None
        elif current and val and val != 'Copy':
            data[current].append(val)
    get = lambda k: ('\n' if k in ('Data Onu', 'Teknisi') else ' ').join(data.get(k, [])).strip()
    onu_text = get('Data Onu')
    odc, odp = infer_network_codes(onu_text)
    m_odc = re.search(r'\bODC\s*[:#=-]?\s*([A-Z0-9][A-Z0-9./_-]{1,40})', onu_text, re.I)
    m_odp = re.search(r'\bODP\s*[:#=-]?\s*([A-Z0-9][A-Z0-9./_-]{1,50})', onu_text, re.I)
    odc = m_odc.group(1).upper() if m_odc else odc
    odp = m_odp.group(1).upper() if m_odp else odp
    detail = [f'No. Pelanggan: {cid}'] + ([f'Email: {email[0]}'] if email else [])
    detail += [f'{k}:\n{get(k)}' if '\n' in get(k) else f'{k}: {get(k)}' for k in LABELS if get(k)]
    if odc: detail.append(f'Kode ODC: {odc}')
    if odp: detail.append(f'Kode ODP: {odp}')
    status = None
    if 'berhasil' in get('Status Pengerjaan').lower():
        if 'NORMAL KEMBALI' in get('Catatan').upper():
            status = 'ONLINE'
    elif re.search(r'\blos\b', get('Keterangan').lower()):
        status = 'LOS MERAH'
    note = ' | '.join(filter(None, [get('Jenis SPK'), get('Keterangan'), get('Catatan')]))
    return {'id': cid, 'name': name, 'phone': phone[0] if phone else '', 'note': note,
            'detail': '\n'.join(detail), 'status': status,
            'odc': odc, 'odp': odp, 'onu_raw': onu_text,
            'updated_at': parse_date(get('Tgl. Pengerjaan'))}


def save_detail(r):
    with connect() as db:
        if not db.execute('SELECT 1 FROM customers WHERE id=?', (r['id'],)).fetchone():
            old = db.execute("SELECT id FROM customers WHERE id LIKE 'SPK-%' AND upper(name)=upper(?) "
                             'ORDER BY updated_at DESC', (r['name'],)).fetchone()
            if old:
                db.execute('UPDATE customers SET id=? WHERE id=?', (r['id'], old['id']))
        db.execute('INSERT OR IGNORE INTO customers(id,name) VALUES(?,?)', (r['id'], r['name']))
        db.execute("UPDATE customers SET phone=COALESCE(NULLIF(:phone,''),phone) WHERE id=:id", r)
        db.execute('''UPDATE customers SET note=:note, detail=:detail, status=COALESCE(:status,status),
                      updated_at=CASE WHEN :updated_at<>'' THEN :updated_at ELSE updated_at END WHERE id=:id AND (:updated_at='' OR updated_at='' OR :updated_at >= updated_at)''', r)
        odc = str(r.get('odc') or '').strip().upper()
        odp = str(r.get('odp') or '').strip().upper()
        onu_raw = str(r.get('onu_raw') or '')
        sn_match = re.search(r'\b(?:SN|Serial(?: Number)?)\s*[:#=-]?\s*([A-Z0-9-]+)', onu_raw, re.I)
        sn = sn_match.group(1).strip() if sn_match else ''
        if odp or sn:
            db.execute("INSERT INTO onu(cid,sn,odp,redaman) VALUES(?,?,?,'') ON CONFLICT(cid) DO UPDATE SET sn=CASE WHEN excluded.sn<>'' THEN excluded.sn ELSE onu.sn END,odp=CASE WHEN excluded.odp<>'' THEN excluded.odp ELSE onu.odp END", (r['id'], sn, odp))
        if odc:
            db.execute("INSERT OR IGNORE INTO odcs(id,name,area,created_at) VALUES(?,?,?,?)", (odc, odc, '', datetime.now().isoformat(timespec='seconds')))
        if odp:
            db.execute("INSERT OR IGNORE INTO odps(id,name,area,capacity,odc_id,created_at) VALUES(?,?,?,?,?,?)", (odp, odp, '', 8, odc, datetime.now().isoformat(timespec='seconds')))


def read_spk(image):
    width, words = ocr_lines(image)
    full = to_rows(width, words)
    if any('Data Pelanggan' in join(ws) for _, ws in full):
        record = parse_detail(width, full)
        save_detail(record)
        return [record['name']]
    # daftar SPK: lewati ikon di kiri
    rows = to_rows(width, [w for w in words if w[1] > width * 0.12])
    records = parse_spk(width, [(y, ' '.join(t for _, t in ws)) for y, ws in rows])
    save_spk(records)
    return [r['name'] for r in records]


def parse_spk(width, lines):
    records = []
    for i, (_, line) in enumerate(lines):
        if 'Permintaan' not in line:
            continue
        head = [t for _, t in lines[max(0, i - 3):i] if not re.search('Implementasi|Dibayar', t)]
        if len(head) < 2:
            continue
        name, kind = head[-2], head[-1]
        data, field, done = {'Alamat': [], 'Keterangan': []}, None, ''
        for j in range(i + 1, len(lines)):
            y, text = lines[j]
            if 'Permintaan' in text or y - lines[j - 1][0] > width * 0.06:  # kartu berikutnya
                break
            m = re.match(r'(Tgl\.? ?Pengerjaan|Alamat|Keterangan)\s*[:;]?\s*(.*)', text)
            if m and 'Pengerjaan' in m[1]:
                done = m[2]
                continue
            if m:
                field, text = m[1], m[2]
            if field:
                data[field].append(text)
        address = ' '.join(data['Alamat']).strip()
        if not address:
            continue
        when = parse_date(done)
        area = re.search(r'KELURAHAN\s+(.+?)\s+KECAMATAN\s+(\w+)', address)
        key = normalize_header(name + address[:20])
        records.append({
            'id': 'SPK-' + hashlib.sha1(key.encode()).hexdigest()[:8].upper(),
            'spk_no': '',
            'name': name, 'address': address,
            'area': f'{area[1]}, {area[2]}'.title() if area else '',
            'note': f"{kind}: {' '.join(data['Keterangan'])}", 'updated_at': when})
    return records



def save_spk_to_erpro(rec):
    spk_no = str(rec.get('spk_no') or rec.get('id') or '').strip()
    name   = str(rec.get('name')   or '').strip()
    if not spk_no or not name:
        raise ValueError('Nomor SPK dan nama pelanggan wajib diisi')
    phone   = str(rec.get('phone')   or '').strip()
    addr    = str(rec.get('address') or '').strip()
    area    = str(rec.get('area')    or '').strip()
    odc     = str(rec.get('odc')     or '').strip()
    odp     = str(rec.get('odp')     or '').strip()
    onu_raw = str(rec.get('onu_raw') or '')
    sn_m = re.search(
        r'\b(?:SN|Serial(?: Number)?)\s*[:#=-]?\s*([A-Za-z0-9-]+)',
        onu_raw, re.I)
    sn  = sn_m.group(1).strip() if sn_m else ''
    now = datetime.now().isoformat(timespec='seconds')
    with connect() as db:
        rows = db.execute(
            "SELECT id FROM customers WHERE upper(name)=upper(?)"
            " AND id NOT LIKE 'SPK-%'", (name,)).fetchall()
        cust_id = rows[0]['id'] if len(rows) == 1 else ''
        exists = db.execute(
            'SELECT id FROM erpro_spk WHERE spk_no=?', (spk_no,)).fetchone()
        if exists:
            db.execute(
                "UPDATE erpro_spk SET"
                " customer_id=COALESCE(NULLIF(?,''),customer_id),"
                " customer_name=?,"
                " phone=COALESCE(NULLIF(?,''),phone),"
                " address=COALESCE(NULLIF(?,''),address),"
                " odc=COALESCE(NULLIF(?,''),odc),"
                " odp=COALESCE(NULLIF(?,''),odp),"
                " onu_sn=COALESCE(NULLIF(?,''),onu_sn),"
                " updated_at=? WHERE spk_no=?",
                (cust_id, name, phone, addr, odc, odp, sn, now, spk_no))
            return 'diperbarui'
        db.execute(
            "INSERT INTO erpro_spk"
            "(spk_no,customer_id,customer_name,phone,address,area,"
            " onu_sn,odc,odp,technician,status,created_at,updated_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (spk_no, cust_id, name, phone, addr, area,
             sn, odc, odp, '', '', now, now))
        return 'baru'


def save_spk(records):
    with connect() as db:
        for r in records:
            same = db.execute("SELECT id FROM customers WHERE upper(name)=upper(?) AND id NOT LIKE 'SPK-%'",
                              (r['name'],)).fetchall()
            if len(same) == 1:
                r['id'] = same[0]['id']
        # SPK yang lebih lama tidak menimpa data yang lebih baru
        db.executemany('''INSERT INTO customers(id,name,address,area,note,updated_at)
            VALUES(:id,:name,:address,:area,:note,:updated_at)
            ON CONFLICT(id) DO UPDATE SET address=excluded.address,area=excluded.area,note=excluded.note,
            updated_at=excluded.updated_at WHERE excluded.updated_at >= customers.updated_at''', records)
        db.executemany('''UPDATE customers SET address=COALESCE(NULLIF(address,''),:address),
            area=COALESCE(NULLIF(area,''),:area) WHERE id=:id''', records)


# Akses PIN lama telah dihapus dari dashboard lokal.
SHOT_DIRS = [os.path.expanduser('~/storage/' + d) for d in ('pictures/Screenshots', 'dcim/Screenshots')]
AUTO = {'count': 0, 'message': ''}


NOTIF_SEEN, NOTIF_LOG = DB + '.notif', os.path.join(os.path.dirname(DB), 'spk_notif.log')
NOTIF_APP = 'id.artcak.erpro'  # hanya notifikasi ERPRO yang diproses


def parse_notif(text):
    def get(*labels):
        for label in labels:
            m = re.search(rf'^[ \t*]*(?:{label})[ \t*]*:[ \t]*(.+)$', text, re.I | re.M)
            if m:
                return m[1].strip(' *')
        return ''
    ids = set(c.upper() for c in re.findall(r'\bBM\d{4,}\b', text, re.I))
    name = get(r'Nama Pelanggan', r'Nama')
    if len(ids) != 1 or not name:  # rekap berisi banyak pelanggan tidak ditebak
        return None
    job = get(r'Jenis pekerjaan', r'Jenis SPK', r'Jenis')
    ket = get(r'Keterangan', r'Gangguan', r'Kendala', r'Jenis Gangguan')
    state = get(r'Status Pengerjaan', r'Status')
    done = re.search(r'selesai|berhasil', state, re.I) and not re.search(r'belum|tidak', state, re.I)
    fields = (('Jenis SPK', job), ('Keterangan', ket), ('Status Pengerjaan', 'Berhasil' if done else state),
              ('Teknisi', get(r'Teknisi')))
    return {'id': ids.pop(), 'name': name,
            'phone': re.sub(r'[^\d+]', '', get(r'No\.? ?(?:Tlp|Telp|Hp)\.?', r'Telepon', r'Kontak')),
            'address': get(r'Alamat'), 'note': ' | '.join(filter(None, [job, ket, state])),
            'detail': '\n'.join(f'{k}: {v}' for k, v in fields if v),
            'status': 'ONLINE' if done else 'LOS MERAH' if re.search(r'\blos\b', ket, re.I) else None}


def save_notif(r):
    r = {**r, 'now': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    with connect() as db:
        db.execute('INSERT OR IGNORE INTO customers(id,name) VALUES(:id,:name)', r)
        db.execute("""UPDATE customers SET name=:name, phone=COALESCE(NULLIF(:phone,''),phone),
            address=COALESCE(NULLIF(:address,''),address), note=COALESCE(NULLIF(:note,''),note),
            detail=COALESCE(NULLIF(:detail,''),detail), status=COALESCE(:status,status),
            updated_at=:now WHERE id=:id""", r)


def check_notifications(seen):
    try:
        items = json.loads(run(['termux-notification-list']))
        items = [n for n in items if n.get('packageName') == NOTIF_APP]
    except (ValueError, TypeError, AttributeError):
        return
    for n in items:
        lines = n.get('lines') or []
        text = '\n'.join(str(t) for t in [n.get('title'), n.get('content'), *lines] if t)
        if not re.search(r'\bSPK\b|\bBM\d{4,}\b', text, re.I):
            continue
        key = hashlib.sha1(text.encode()).hexdigest()
        if key in seen:
            continue
        record = parse_notif(text)
        if record:
            save_notif(record)
            message = '✅ Dari notifikasi: ' + record['name']
        else:
            with open(NOTIF_LOG, 'a', encoding='utf-8') as f:
                f.write(f"--- {n['packageName']}\n{text}\n")
            message = '⚠️ Notifikasi SPK belum bisa dibaca, tersimpan di spk_notif.log'
        seen.add(key)
        with open(NOTIF_SEEN, 'a') as f:
            f.write(key + '\n')
        AUTO.update(count=AUTO['count'] + 1, message=message)


def watch_notifications():
    try:
        with open(NOTIF_SEEN) as f:
            seen = set(f.read().split())
    except OSError:
        seen = set()
    while True:
        try:
            check_notifications(seen)
        except (OSError, sqlite3.Error) as err:
            AUTO.update(count=AUTO['count'] + 1, message=f'⚠️ Notifikasi: {err}')
        time.sleep(10)


def watch():
    start, seen = time.time(), set()
    while True:
        for folder in SHOT_DIRS:
            try:
                entries = list(os.scandir(folder))
            except OSError:
                continue
            for e in entries:
                if e.path in seen or e.name.startswith('.') or not e.name.lower().endswith(('.jpg', '.jpeg', '.png')):
                    continue
                try:
                    changed = e.stat().st_mtime
                    if time.time() - changed < 2:
                        continue  # tunggu file selesai ditulis
                    seen.add(e.path)
                    if changed < start:
                        continue
                    with open(e.path, 'rb') as f:
                        names = read_spk(f.read())
                    if names:
                        AUTO.update(count=AUTO['count'] + 1, message='✅ Masuk otomatis: ' + ', '.join(names))
                except (OSError, ValueError, sqlite3.Error) as err:
                    AUTO.update(count=AUTO['count'] + 1, message=f'⚠️ {e.name}: {err}')
        time.sleep(4)



# ---------------- NetMon V3 web endpoints ----------------
NETMON_HOST_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$')

def netmon_valid_host(host):
    host=str(host or '').strip().rstrip('.')
    if not host or not NETMON_HOST_RE.fullmatch(host) or '..' in host:
        raise ValueError('Host tidak valid')
    return host

def netmon_exec(args, timeout=5, combine=True):
    """Jalankan perintah eksternal. Di Termux beberapa binary (ping/traceroute)
    bisa mengembalikan error ke stderr; gabungkan agar parsing tetap bekerja."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        out = (p.stdout or '')
        err = (p.stderr or '')
        if combine:
            return out + (('\n' + err) if err and err not in out else '')
        return out, err, p.returncode
    except subprocess.TimeoutExpired:
        return '' if combine else ('', 'timeout', -1)
    except OSError as e:
        return '' if combine else ('', str(e), -1)

def netmon_local_ip():
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect(('8.8.8.8',80))
            return sock.getsockname()[0]
    except OSError:
        return ''

def netmon_gateway():
    if os.environ.get('VRUZY_ANDROID') == '1':
        info = netmon_android_wifi_info() or {}
        if info.get('gateway'):
            return str(info['gateway'])

    out = netmon_exec(['ip', 'route', 'get', '8.8.8.8'], 3)
    match = re.search(r'\bvia\s+([\d.]+)', out)
    if match:
        return match.group(1)

    ip = netmon_local_ip()
    if ip:
        try:
            parsed = ipaddress.ip_address(ip)
            if parsed.is_private:
                return ip.rsplit('.', 1)[0] + '.1'
        except ValueError:
            pass
    return ''


def netmon_json_command(command):
    if os.environ.get('VRUZY_ANDROID') == '1':
        if command == 'termux-wifi-connectioninfo':
            return netmon_android_wifi_info()
        if command == 'termux-wifi-scaninfo':
            return netmon_android_wifi_scan()
        return None

    out = netmon_exec([command], 5)
    try:
        value = json.loads(out)
        return value if isinstance(value, (dict, list)) else None
    except (TypeError, ValueError):
        return None


def netmon_ping(host):
    host = netmon_valid_host(host)
    # Termux/Android: iputils-ping memakai -W dalam detik; busybox kadang beda.
    # Coba beberapa variasi agar ping tetap jalan di sebagian besar perangkat.
    for args in (
        ['ping', '-c', '1', '-W', '1', host],
        ['ping', '-c', '1', '-w', '2', host],
        ['ping', '-c', '1', host],
    ):
        out = netmon_exec(args, 4)
        if not out:
            continue
        if re.search(r'time\s*<\s*1', out, re.I):
            return 0.5
        m = re.search(r'time[=<]([\d.]+)\s*ms', out, re.I) or re.search(r'time[=<]([\d.]+)', out, re.I)
        if m:
            return float(m.group(1))
    return None

def parse_android_wifi_qr(payload):
    payload=str(payload or '').strip()
    if not payload.startswith('WIFI:') or len(payload)>4096:
        raise ValueError('Format QR Wi-Fi tidak valid')
    body=payload[5:]
    fields={}; key=''; value=''; escaped=False; parts=[]
    for ch in body:
        if escaped:
            value+=ch; escaped=False
        elif ch=='\\': escaped=True
        elif ch==';':
            if key: fields[key]=value
            key=''; value=''
        elif ch==':' and not key: key=value; value=''
        else: value+=ch
    if key: fields[key]=value
    ssid=fields.get('S','').strip(); password=fields.get('P',''); security=fields.get('T','nopass').upper()
    if not ssid: raise ValueError('SSID tidak ditemukan di QR')
    if security not in ('WPA','WEP','NOPASS','SAE','WPA2','WPA3'): security='UNKNOWN'
    if security not in ('NOPASS','UNKNOWN') and not password: raise ValueError('Password tidak ditemukan di QR')
    return ssid,security,password



def netmon_android_wifi_info():
    try:
        from java import jclass
        if globals().get('ANDROID_CONTEXT') is None:
            return None
        bridge = jclass('com.vruzypro.app.WifiBridge')
        data = json.loads(str(bridge.connectionInfo()))
        return data if isinstance(data, dict) else None
    except Exception:
        return None



def netmon_android_wifi_scan():
    try:
        from java import jclass
        if globals().get('ANDROID_CONTEXT') is None:
            return []
        bridge = jclass('com.vruzypro.app.WifiBridge')
        data = json.loads(str(bridge.scanResults()))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def netmon_info_data():
    local=netmon_local_ip()
    gw=netmon_gateway()
    wifi=netmon_android_wifi_info()
    public=''
    try:
        with urlopen('https://api.ipify.org',timeout=3) as response:
            public=response.read(80).decode('ascii','ignore').strip()
    except Exception:
        pass
    return {'local_ip':local,'gateway':gw,'public_ip':public,
            'wifi':wifi if isinstance(wifi,dict) else None,
            'wifi_error':'' if isinstance(wifi,dict) else 'Detail Wi-Fi memerlukan izin Lokasi dan Layanan Lokasi Android yang aktif.'}


# ---------------- Network Analyzer Ultimate helpers ----------------
_NETMON_RUNTIME = {}


def netmon_history_add(action, status='INFO', detail=''):
    try:
        with connect() as db:
            db.execute('INSERT INTO netmon_history(created_at,action,status,detail) VALUES(?,?,?,?)',
                       (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), str(action)[:64], str(status)[:24], str(detail)[:1200]))
    except sqlite3.Error:
        pass


def netmon_dns_query(host, server='1.1.1.1', timeout=2.5):
    host = netmon_valid_host(host)
    resolver = ipaddress.ip_address(str(server or '1.1.1.1').strip())
    if resolver.version != 4:
        raise ValueError('DNS server harus berupa IPv4.')
    labels = host.rstrip('.').split('.')
    if any(not x or len(x.encode('idna')) > 63 for x in labels):
        raise ValueError('Nama domain DNS tidak valid.')
    ident = secrets.randbelow(65536)
    qname = b''.join(bytes([len(x.encode('idna'))]) + x.encode('idna') for x in labels) + b'\0'
    packet = struct.pack('!HHHHHH', ident, 0x0100, 1, 0, 0, 0) + qname + struct.pack('!HH', 1, 1)
    started = time.time()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.sendto(packet, (str(resolver), 53))
        response, _ = sock.recvfrom(4096)
    elapsed = round((time.time() - started) * 1000, 2)
    if len(response) < 12:
        raise ValueError('Respons DNS tidak lengkap.')
    rid, flags, qd, an, _, _ = struct.unpack('!HHHHHH', response[:12])
    if rid != ident:
        raise ValueError('ID respons DNS tidak cocok.')
    rcode = flags & 0x0F
    offset = 12
    for _ in range(qd):
        while offset < len(response) and response[offset] != 0:
            if response[offset] & 0xC0 == 0xC0:
                offset += 2
                break
            offset += 1 + response[offset]
        else:
            offset += 1
        if offset + 4 > len(response):
            break
        offset += 4
    answers = []
    def skip_dns_name(buf, pos):
        while pos < len(buf):
            length = buf[pos]
            if length & 0xC0 == 0xC0:
                return pos + 2
            if length == 0:
                return pos + 1
            pos += 1 + length
        return pos
    for _ in range(an):
        offset = skip_dns_name(response, offset)
        if offset + 10 > len(response):
            break
        typ, cls, ttl, rdlen = struct.unpack('!HHIH', response[offset:offset+10])
        offset += 10
        raw = response[offset:offset+rdlen]
        offset += rdlen
        try:
            if cls == 1 and typ == 1 and len(raw) == 4:
                answers.append(socket.inet_ntop(socket.AF_INET, raw))
            elif cls == 1 and typ == 28 and len(raw) == 16:
                answers.append(socket.inet_ntop(socket.AF_INET6, raw))
        except OSError:
            pass
    return {'host': host, 'resolver': str(resolver), 'elapsed_ms': elapsed,
            'rcode': rcode, 'answer_count': an, 'addresses': sorted(set(answers))}


def netmon_trace(host):
    host = netmon_valid_host(host)
    traceroute = shutil.which('traceroute')
    tracepath = shutil.which('tracepath')
    if traceroute:
        output = netmon_exec([traceroute, '-m', '16', '-w', '1', '-q', '1', host], 22)
    elif tracepath:
        output = netmon_exec([tracepath, '-m', '16', host], 22)
    else:
        hops = []
        for ttl in range(1, 13):
            out = netmon_exec(['ping', '-c', '1', '-W', '1', '-t', str(ttl), host], 3)
            match = re.search(r'bytes from ([^: ]+)', out) or re.search(r'From ([^: ]+)', out)
            hops.append(f'{ttl:>2}  {match.group(1) if match else "*"}')
            if re.search(r'bytes from ', out):
                break
        output = 'Traceroute menggunakan TTL ping (fallback):\n' + '\n'.join(hops)
    return {'host': host, 'output': output or 'Tidak ada respons. traceroute/tracepath mungkin tidak tersedia atau hop memblokir probe.'}


def netmon_arp_entries():
    entries = {}
    try:
        with open('/proc/net/arp', 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.read().splitlines()[1:]
        for line in lines:
            p = line.split()
            if len(p) >= 6 and p[2] != '0x0' and re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', p[3]):
                entries.setdefault(p[0], set()).add(p[3].lower())
    except OSError:
        pass
    out = netmon_exec(['ip', 'neigh', 'show'], 3)
    for line in out.splitlines():
        m = re.search(r'^(\d{1,3}(?:\.\d{1,3}){3}).*?\blladdr\s+((?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})', line)
        if m:
            entries.setdefault(m.group(1), set()).add(m.group(2).lower())
    return entries


def netmon_vendor(mac):
    clean = re.sub(r'[^0-9A-Fa-f]', '', str(mac or '')).upper()
    if len(clean) != 12:
        raise ValueError('Format MAC harus 6 oktet, contoh AA:BB:CC:DD:EE:FF.')
    prefix = clean[:6]
    candidates = [
        os.path.expanduser('~/../usr/share/ieee-data/oui.txt'),
        '/data/data/com.termux/files/usr/share/ieee-data/oui.txt',
        '/data/data/com.termux/files/usr/share/arp-scan/ieee-oui.txt',
        '/usr/share/ieee-data/oui.txt', '/usr/share/arp-scan/ieee-oui.txt'
    ]
    for path in candidates:
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    compact = re.sub(r'[^0-9A-Fa-f]', '', line.split()[0] if line.split() else '').upper()
                    if compact == prefix and len(compact) >= 6:
                        return {'mac': ':'.join(clean[i:i+2] for i in range(0,12,2)), 'vendor': line.strip()[:180], 'source': path}
        except OSError:
            continue
    return {'mac': ':'.join(clean[i:i+2] for i in range(0,12,2)), 'vendor': 'Tidak ditemukan di database OUI lokal', 'source': 'OUI database tidak tersedia'}


def netmon_interface_data():
    out = netmon_exec(['ip', '-j', 'addr', 'show'], 4)
    try:
        value = json.loads(out)
        if isinstance(value, list):
            return value
    except (TypeError, ValueError):
        pass
    return netmon_exec(['ip', 'addr', 'show'], 4) or 'Perintah ip tidak tersedia.'


def netmon_route_data():
    return netmon_exec(['ip', 'route', 'show', 'table', 'all'], 4) or netmon_exec(['ip', 'route'], 4) or 'Tabel routing tidak tersedia.'


def netmon_traffic_data():
    result = {}
    try:
        with open('/proc/net/dev', 'r', encoding='utf-8', errors='ignore') as f:
            for line in f.read().splitlines()[2:]:
                if ':' not in line:
                    continue
                name, raw = line.split(':', 1)
                vals = raw.split()
                if len(vals) >= 16:
                    rx, tx = int(vals[0]), int(vals[8])
                    if name.strip() != 'lo':
                        result[name.strip()] = {'rx_bytes': rx, 'tx_bytes': tx}
    except (OSError, ValueError):
        pass
    return result


def netmon_dhcp_data():
    props = ['ipaddress', 'gateway', 'dns1', 'dns2', 'server', 'mask', 'lease']
    data = {}
    for key in props:
        value = netmon_exec(['getprop', 'dhcp.wlan0.' + key], 2).strip()
        if value:
            data[key] = value
    return data


def netmon_wifi_info():
    data = netmon_android_wifi_info()
    return data if isinstance(data, dict) else None


def netmon_analyze(action, x):
    host = netmon_valid_host(x.get('host') or '1.1.1.1')
    cidr = str(x.get('cidr') or '').strip()
    port = int(x.get('port') or 443)
    if not 1 <= port <= 65535:
        raise ValueError('Port harus 1 sampai 65535.')
    summary = 'Pemeriksaan selesai.'
    data = {}
    status = 'OK'

    if action == 'ip_analyzer':
        value = ipaddress.ip_address(host)
        data = {'address': str(value), 'version': value.version, 'private': value.is_private,
                'global': value.is_global, 'loopback': value.is_loopback, 'link_local': value.is_link_local,
                'multicast': value.is_multicast, 'reserved': value.is_reserved,
                'reverse_pointer': value.reverse_pointer}
        summary = f'{value} adalah IPv{value.version} ' + ('private' if value.is_private else 'public/non-private') + '.'
    elif action == 'subnet_calculator':
        source = cidr or (host + '/24' if '/' not in host else host)
        net = ipaddress.ip_network(source, strict=False)
        data = {'network': str(net.network_address), 'broadcast': str(net.broadcast_address),
                'netmask': str(net.netmask), 'prefix': net.prefixlen, 'total_addresses': net.num_addresses,
                'usable_hosts': net.num_addresses if net.version == 6 or net.prefixlen >= 31 else max(0, net.num_addresses - 2),
                'first_host': str(net.network_address if net.version == 6 or net.prefixlen >= 31 else net.network_address + 1),
                'last_host': str(net.broadcast_address if net.version == 6 or net.prefixlen >= 31 else net.broadcast_address - 1)}
        summary = f'Subnet {net} berhasil dihitung.'
    elif action == 'gateway_detect':
        route = netmon_exec(['ip', 'route', 'show', 'default'], 3)
        data = {'gateway': netmon_gateway() or None, 'local_ip': netmon_local_ip() or None, 'default_route': route or 'Tidak tersedia'}
        summary = 'Gateway ditemukan.' if data['gateway'] else 'Gateway belum terdeteksi.'
        status = 'OK' if data['gateway'] else 'WARN'
    elif action == 'dns_lookup':
        t = time.time(); ips = sorted({r[4][0] for r in socket.getaddrinfo(netmon_valid_host(x.get('dns_host') or host), None)})
        data = {'host': netmon_valid_host(x.get('dns_host') or host), 'addresses': ips, 'elapsed_ms': round((time.time()-t)*1000,2)}
        summary = f'DNS menemukan {len(ips)} alamat.'
    elif action in ('dns_benchmark', 'dns_failover'):
        name = netmon_valid_host(x.get('dns_host') or host)
        servers = ['1.1.1.1','8.8.8.8','9.9.9.9']
        if action == 'dns_benchmark' and x.get('resolver'):
            servers = list(dict.fromkeys([str(ipaddress.ip_address(x['resolver'])), *servers]))
        rows=[]
        for resolver in servers:
            try: rows.append(netmon_dns_query(name, resolver))
            except Exception as exc: rows.append({'host':name,'resolver':resolver,'error':str(exc)})
        data={'host':name,'tests':rows}
        good=[r for r in rows if r.get('addresses')]
        summary=f'{len(good)}/{len(rows)} DNS resolver berhasil menjawab.'
        status='OK' if good else 'WARN'
    elif action == 'lan_scan':
        ip = netmon_local_ip()
        if not ip: raise ValueError('IP lokal belum terdeteksi; sambungkan perangkat ke Wi-Fi/LAN.')
        parsed=ipaddress.ip_address(ip)
        if parsed.version != 4 or not parsed.is_private: raise ValueError('LAN scan dibatasi untuk IPv4 privat lokal.')
        net=ipaddress.ip_network(f'{ip}/24', strict=False)
        targets=[str(h) for h in net.hosts() if str(h)!=ip]
        with ThreadPoolExecutor(max_workers=32) as pool: vals=list(pool.map(netmon_ping, targets))
        items=[{'ip':h,'latency_ms':round(v,2)} for h,v in zip(targets,vals) if v is not None]
        data={'subnet':str(net),'count':len(items),'items':items}
        summary=f'{len(items)} perangkat merespons di {net}.'
        status='OK' if items else 'WARN'
    elif action == 'mac_vendor':
        data=netmon_vendor(x.get('mac') or '')
        summary=data['vendor']
        status='OK' if data['source'] != 'OUI database tidak tersedia' else 'WARN'
    elif action in ('ip_conflict','duplicate_ip'):
        target=str(x.get('host') or '').strip()
        try: addr=ipaddress.ip_address(target)
        except ValueError: raise ValueError('Masukkan IP target yang valid untuk pengecekan konflik.')
        entries=netmon_arp_entries(); macs=sorted(entries.get(str(addr), set()))
        probe=netmon_ping(str(addr))
        data={'ip':str(addr),'mac_addresses':macs,'responding':probe is not None,'latency_ms':probe,
              'possible_conflict':len(macs)>1,
              'note':'Neighbor cache hanya memberi indikasi; konflik IP perlu verifikasi perangkat/router.'}
        summary='Indikasi beberapa MAC untuk satu IP.' if len(macs)>1 else ('IP merespons; konflik tidak dapat dipastikan dari satu sisi.' if probe is not None else 'Tidak ada indikasi konflik dari neighbor cache.')
        status='WARN' if len(macs)>1 else 'INFO'
    elif action in ('ping_monitor','packet_loss','gateway_stability'):
        target = netmon_gateway() if action == 'gateway_stability' else host
        if not target: raise ValueError('Gateway tidak terdeteksi.')
        count = 6 if action == 'gateway_stability' else (8 if action == 'packet_loss' else 4)
        samples=[]
        for _ in range(count): samples.append(netmon_ping(target))
        good=[v for v in samples if v is not None]
        loss=round((count-len(good))*100/count,1)
        avg=round(sum(good)/len(good),2) if good else None
        data={'target':target,'sent':count,'received':len(good),'packet_loss_percent':loss,'avg_ms':avg,
              'min_ms':round(min(good),2) if good else None,'max_ms':round(max(good),2) if good else None,'samples_ms':samples}
        summary=f'{target}: {len(good)}/{count} paket diterima · loss {loss}% · rata-rata {avg if avg is not None else "—"} ms.'
        status='OK' if loss == 0 else ('WARN' if loss < 100 else 'ERROR')
    elif action == 'latency_history':
        with connect() as db: rows=[dict(r) for r in db.execute("SELECT created_at,action,status,detail FROM netmon_history WHERE action IN ('ping_monitor','packet_loss','gateway_stability') ORDER BY id DESC LIMIT 50")]
        data={'items':rows,'count':len(rows)}; summary=f'{len(rows)} pemeriksaan latency tersimpan.'
    elif action == 'traceroute':
        data=netmon_trace(host); summary='Traceroute selesai; tanda * berarti hop tidak merespons atau diblokir.'
    elif action == 'port_check':
        try: addr=ipaddress.ip_address(host)
        except ValueError: raise ValueError('Port check hanya menerima alamat IP privat IPv4.')
        if addr.version!=4 or not addr.is_private: raise ValueError('Port check dibatasi ke IP privat IPv4 pada jaringan yang diizinkan.')
        started=time.time()
        try:
            with socket.create_connection((str(addr),port),timeout=1.8): opened=True; detail='TCP handshake berhasil.'
        except OSError as exc: opened=False; detail=str(exc)[:250]
        data={'host':str(addr),'port':port,'open':opened,'elapsed_ms':round((time.time()-started)*1000,1),'detail':detail}
        summary=f'{addr}:{port} ' + ('OPEN' if opened else 'CLOSED / FILTERED')
        status='OK' if opened else 'WARN'
    elif action == 'http_response':
        url=str(x.get('url') or '').strip()
        parsed=urlparse(url)
        if parsed.scheme not in ('http','https') or not parsed.hostname or len(url)>2048: raise ValueError('URL harus lengkap dengan http:// atau https://.')
        started=time.time()
        req=Request(url, headers={'User-Agent':'RouterManager-Ultimate-NetworkAnalyzer/1.0'})
        try:
            with urlopen(req, timeout=7) as response:
                body=response.read(2048)
                data={'url':url,'status':response.status,'reason':response.reason,'final_url':response.geturl(),
                      'headers':dict(list(response.headers.items())[:20]),'sample_bytes':len(body),'elapsed_ms':round((time.time()-started)*1000,2)}
        except HTTPError as exc:
            data={'url':url,'status':exc.code,'reason':str(exc.reason),'headers':dict(list(exc.headers.items())[:20]) if exc.headers else {},'elapsed_ms':round((time.time()-started)*1000,2)}
        summary=f'HTTP status {data.get("status")} · {data.get("elapsed_ms")} ms.'
        status='OK' if int(data.get('status',500)) < 500 else 'WARN'
    elif action == 'ssl_check':
        name=netmon_valid_host(host)
        context=ssl.create_default_context(); started=time.time()
        with socket.create_connection((name,port),timeout=5) as raw:
            with context.wrap_socket(raw,server_hostname=name) as sock:
                cert=sock.getpeercert(); cipher=sock.cipher()
        data={'host':name,'port':port,'subject':cert.get('subject'),'issuer':cert.get('issuer'),
              'not_before':cert.get('notBefore'),'not_after':cert.get('notAfter'),
              'protocol':sock.version(),'cipher':cipher[0] if cipher else None,
              'elapsed_ms':round((time.time()-started)*1000,2)}
        summary=f'TLS terverifikasi untuk {name}.'
    elif action == 'speed_monitor':
        data={'note':'Gunakan tombol GO pada panel Speedtest untuk hasil lengkap.'}; summary='Panel Speedtest tersedia di bawah.'
    elif action == 'wifi_signal':
        wifi=netmon_wifi_info()
        if not wifi: raise ValueError('Data Wi-Fi perlu Termux:API, izin yang sesuai, dan koneksi Wi-Fi aktif.')
        data=wifi; summary=f'SSID {wifi.get("ssid") or "—"} · RSSI {wifi.get("rssi", "—")} dBm.'
    elif action == 'wifi_channel':
        scans=netmon_android_wifi_scan()
        if not isinstance(scans,list): raise ValueError('Wi-Fi scan memerlukan Termux:API dan izin Android.')
        counts={}; items=[]
        for row in scans:
            freq=int(row.get('frequency_mhz') or 0)
            ch=14 if freq==2484 else ((freq-2407)//5 if 2400<freq<2500 else ((freq-5950)//5 if freq>5950 else ((freq-5000)//5 if freq else None)))
            if ch is not None: counts[str(ch)]=counts.get(str(ch),0)+1
            items.append({'ssid':row.get('ssid') or '(hidden)','bssid':row.get('bssid'),'rssi':row.get('rssi'),'frequency_mhz':freq or None,'channel':ch})
        data={'channel_counts':counts,'networks':items}; summary=f'{len(items)} jaringan terdeteksi dari Wi-Fi scan.'
    elif action == 'interface_info':
        data=netmon_interface_data(); summary='Informasi interface diambil dari perintah ip.'
    elif action == 'routing_table':
        data={'routes':netmon_route_data()}; summary='Tabel routing perangkat berhasil dibaca.'
    elif action == 'public_ip':
        data={'public_ip':netmon_info_data().get('public_ip') or 'Tidak tersedia'}
        summary='IP publik berhasil diperiksa.' if data['public_ip'] != 'Tidak tersedia' else 'Layanan IP publik tidak dapat diakses.'
        status='OK' if data['public_ip'] != 'Tidak tersedia' else 'WARN'
    elif action == 'mtu_check':
        raw=netmon_exec(['ip','link','show'],4)
        mtus=re.findall(r'^[0-9]+:\s*([^:]+):.*?\bmtu\s+(\d+)',raw,re.M)
        data={'interfaces':[{'name':n,'mtu':int(m)} for n,m in mtus],
              'note':'Uji fragmentasi end-to-end membutuhkan dukungan ping -M do; tidak semua kernel Android mengizinkannya.'}
        summary=f'{len(mtus)} interface memiliki informasi MTU.'
    elif action == 'dhcp_info':
        data=netmon_dhcp_data(); summary=f'{len(data)} parameter DHCP terbaca dari Android.'
        status='OK' if data else 'WARN'
    elif action == 'connection_history' or action == 'event_timeline':
        with connect() as db: rows=[dict(r) for r in db.execute('SELECT created_at,action,status,detail FROM netmon_history ORDER BY id DESC LIMIT 100')]
        data={'items':rows,'count':len(rows)}; summary=f'{len(rows)} event jaringan tersimpan.'
    elif action == 'diagnostic_report':
        local=netmon_local_ip(); gw=netmon_gateway(); wifi=netmon_wifi_info()
        gateway_ping=netmon_ping(gw) if gw else None
        dns_rows=[]
        for resolver in ('1.1.1.1','8.8.8.8'):
            try: dns_rows.append(netmon_dns_query(x.get('dns_host') or 'google.com',resolver))
            except Exception as exc: dns_rows.append({'resolver':resolver,'error':str(exc)})
        data={'generated_at':datetime.now().isoformat(timespec='seconds'),'local_ip':local,'gateway':gw,
              'gateway_ping_ms':gateway_ping,'wifi':wifi,'dns_tests':dns_rows,'interfaces':netmon_interface_data(),
              'routes':netmon_route_data(),'traffic':netmon_traffic_data()}
        summary='Laporan diagnostik gabungan selesai. Perhatikan bagian error atau nilai kosong.'
    elif action == 'traffic_monitor':
        data={'interfaces':netmon_traffic_data()}; summary=f'{len(data["interfaces"])} interface trafik terbaca.'
    elif action == 'bandwidth_monitor':
        now=time.time(); current=netmon_traffic_data(); previous=_NETMON_RUNTIME.get('traffic_sample')
        rates={}
        if previous:
            elapsed=max(.001,now-previous['time'])
            for name,vals in current.items():
                old=previous['data'].get(name,{})
                rates[name]={'rx_mbps':round(max(0,vals['rx_bytes']-old.get('rx_bytes',vals['rx_bytes']))*8/elapsed/1_000_000,3),
                             'tx_mbps':round(max(0,vals['tx_bytes']-old.get('tx_bytes',vals['tx_bytes']))*8/elapsed/1_000_000,3)}
        _NETMON_RUNTIME['traffic_sample']={'time':now,'data':current}
        data={'rates_mbps':rates,'raw_counters':current,'note':'Tekan lagi setelah beberapa detik untuk membandingkan dua sampel.'}
        summary='Laju trafik dihitung dari selisih dua sampel.' if previous else 'Sampel awal tersimpan; jalankan lagi setelah beberapa detik.'
    elif action == 'route_change':
        route=netmon_route_data(); fingerprint=hashlib.sha256(str(route).encode()).hexdigest(); old=_NETMON_RUNTIME.get('route_fingerprint')
        changed=old is not None and old != fingerprint
        _NETMON_RUNTIME['route_fingerprint']=fingerprint
        data={'changed_since_last_check':changed,'fingerprint':fingerprint[:16],'routes':route}
        summary='Perubahan tabel routing terdeteksi.' if changed else ('Sampel route awal disimpan.' if old is None else 'Tidak ada perubahan route sejak pemeriksaan terakhir.')
        status='WARN' if changed else 'OK'
    elif action == 'device_vendor':
        entries=netmon_arp_entries(); devices=[]
        for ip,macs in sorted(entries.items()):
            for mac in sorted(macs):
                vendor=netmon_vendor(mac)
                devices.append({'ip':ip,'mac':mac,'vendor':vendor['vendor']})
        data={'devices':devices,'count':len(devices)}; summary=f'{len(devices)} entri neighbor diperiksa; vendor bergantung pada database OUI lokal.'
    elif action == 'uptime_tracker':
        with connect() as db: rows=[dict(r) for r in db.execute("SELECT created_at,status,detail FROM netmon_history WHERE action='gateway_stability' ORDER BY id DESC LIMIT 100")]
        ok=sum(1 for r in rows if r['status']=='OK'); total=len(rows)
        data={'sampled_checks':total,'successful_checks':ok,'sampled_success_rate_percent':round(ok*100/total,1) if total else None,'latest':rows[:10],
              'note':'Ini rasio sampel pemeriksaan yang pernah dijalankan, bukan pengukuran uptime kontinu di background.'}
        summary=f'{ok}/{total} sampel gateway sukses.' if total else 'Belum ada sampel; jalankan Gateway Stability Test dahulu.'
    elif action == 'quality_score':
        gw=netmon_gateway(); gp=netmon_ping(gw) if gw else None; dp=netmon_ping('1.1.1.1')
        wifi=netmon_wifi_info() or {}; rssi=wifi.get('rssi')
        score=100
        if gp is None: score-=40
        elif gp>100: score-=25
        elif gp>40: score-=12
        if dp is None: score-=35
        elif dp>150: score-=20
        elif dp>80: score-=10
        if rssi is not None:
            try:
                rssi=int(rssi)
                if rssi < -80: score-=20
                elif rssi < -70: score-=10
            except (ValueError,TypeError): pass
        data={'score':max(0,score),'grade':'Excellent' if score>=90 else 'Good' if score>=75 else 'Fair' if score>=55 else 'Poor',
              'gateway':gw,'gateway_latency_ms':gp,'internet_latency_ms':dp,'wifi_rssi_dbm':rssi}
        summary=f'Kualitas koneksi: {data["grade"]} ({data["score"]}/100).'
        status='OK' if score>=75 else 'WARN'
    elif action == 'wifi_roaming':
        wifi=netmon_wifi_info()
        if not wifi: raise ValueError('Termux:API tidak memberikan informasi koneksi Wi-Fi.')
        bssid=str(wifi.get('bssid') or wifi.get('bssid') or '')
        old=_NETMON_RUNTIME.get('wifi_bssid'); changed=bool(old and bssid and old.lower()!=bssid.lower())
        _NETMON_RUNTIME['wifi_bssid']=bssid or old
        data={'ssid':wifi.get('ssid'),'bssid':bssid or None,'previous_bssid':old,'roaming_detected':changed,'wifi':wifi}
        summary='BSSID berubah sejak sampel terakhir.' if changed else 'Tidak ada perubahan BSSID yang terlihat sejak sampel terakhir.'
        status='WARN' if changed else 'OK'
    elif action == 'auto_suggestion':
        gw=netmon_gateway(); gp=netmon_ping(gw) if gw else None; pub=netmon_ping('1.1.1.1')
        wifi=netmon_wifi_info() or {}; rssi=wifi.get('rssi'); suggestions=[]
        if not gw: suggestions.append('Gateway tidak terdeteksi: periksa koneksi Wi-Fi dan DHCP.')
        elif gp is None: suggestions.append('Gateway tidak merespons ping: periksa jarak Wi-Fi, router, atau aturan ICMP.')
        elif gp>80: suggestions.append('Latency gateway tinggi: dekatkan HP ke access point atau kurangi interferensi.')
        if pub is None: suggestions.append('Gateway mungkin aktif tetapi internet tidak terjangkau: periksa WAN, DNS, dan upstream.')
        if rssi is not None:
            try:
                if int(rssi)<-75: suggestions.append('Sinyal Wi-Fi lemah: pindah lebih dekat ke access point atau evaluasi kanal.')
            except (ValueError,TypeError): pass
        if not suggestions: suggestions.append('Tidak ditemukan gejala dasar yang kuat. Lanjutkan pemantauan latency dan packet loss.')
        data={'gateway':gw,'gateway_ping_ms':gp,'internet_ping_ms':pub,'wifi_rssi_dbm':rssi,'suggestions':suggestions}
        summary=f'{len(suggestions)} saran diagnostik dibuat dari hasil aktual.'
        status='WARN' if len(suggestions)>1 or gp is None or pub is None else 'OK'
    else:
        raise ValueError('Jenis Network Analyzer tidak dikenal.')

    try:
        detail=json.dumps({'summary':summary,'data':data},ensure_ascii=False,default=str)[:1150]
        netmon_history_add(action,status,detail)
    except Exception:
        pass
    return {'action':action,'summary':summary,'data':data,'status':status}



class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_data(self, obj, code=200, content_type='application/json; charset=utf-8'):
        raw = obj if isinstance(obj, bytes) else (json.dumps(obj, ensure_ascii=False).encode() if content_type.startswith('application/json') else str(obj).encode())
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)
        return True

    def body(self, limit=MAX_BODY):
        n = int(self.headers.get('Content-Length') or 0)
        if not 0 <= n <= limit:
            raise ValueError(f'Data terlalu besar (maks. {limit // 1_000_000} MB)')
        return self.rfile.read(n)

    def allowed(self, path):
        # Tolak permintaan dari situs lain yang dibuka di browser (CSRF / DNS rebinding)
        if self.headers.get('Host') in ALLOWED_HOSTS and (
                not path.startswith('/api/') or self.headers.get('X-RouterManager') == '1'):
            return True
        self.send_data({'error':'Akses ditolak'}, 403)
        return False

    def do_GET(self):
        path = urlparse(self.path).path
        if not self.allowed(path):
            return
        if path == '/':
            return self.send_data(HTML.encode(), content_type='text/html; charset=utf-8')
        if path == '/api/customers':
            with connect() as db:
                rows = [dict(x) for x in db.execute('SELECT *, (SELECT MAX(ts) FROM history WHERE cid=customers.id) AS since '
                                                   'FROM customers ORDER BY name COLLATE NOCASE')]
            return self.send_data(rows)
        if path.startswith('/api/customers/'):
            cid = unquote(path.split('/')[-1])
            with connect() as db:
                row = db.execute('SELECT * FROM customers WHERE id=?', (cid,)).fetchone()
            return self.send_data(dict(row) if row else {'error':'Pelanggan tidak ditemukan'}, 200 if row else 404)
        if path.startswith('/api/check/'):
            key = path.rsplit('/', 1)[-1]
            router = ROUTERS.get(key)
            if not router:
                return self.send_data({'error':'Router tidak dikenal'}, 404)
            try:
                with socket.create_connection((router['ip'], 80), timeout=2):
                    return self.send_data({'online':True,'detail':router['ip']+' menerima koneksi TCP pada port 80.'})
            except OSError:
                return self.send_data({'online':False,'detail':'Tidak terjangkau pada port 80; ini belum membuktikan router mati.'})
        if path.startswith('/api/open/'):
            key = path.rsplit('/', 1)[-1]
            router = ROUTERS.get(key)
            if not router:
                return self.send_data({'error':'Router tidak dikenal'}, 404)
            self.open_url('http://' + router['ip'])
            return self.send_data({'ok':True,'url':'http://' + router['ip']})
        if path == '/api/more':
            cid = parse_qs(urlparse(self.path).query).get('id', [''])[0]
            with connect() as db:
                onu = db.execute('SELECT * FROM onu WHERE cid=?', (cid,)).fetchone()
                q = lambda sql: [dict(r) for r in db.execute(sql, (cid,))]
                return self.send_data({'onu': dict(onu) if onu else None,
                    'history': q('SELECT * FROM history WHERE cid=? ORDER BY ts DESC LIMIT 20'),
                    'photos': q('SELECT * FROM photos WHERE cid=? ORDER BY ts DESC LIMIT 6')})
        if path.startswith('/api/photo/'):
            name = path.rsplit('/', 1)[-1]
            if not re.fullmatch(r'[0-9a-f]{32}\.jpg', name) or not os.path.isfile(os.path.join(PHOTO_DIR, name)):
                return self.send_data({'error':'Foto tidak ditemukan'}, 404)
            with open(os.path.join(PHOTO_DIR, name), 'rb') as f:
                return self.send_data(f.read(), content_type='image/jpeg')
        if path == '/api/stats':
            return self.send_data(stats())
        if path == '/api/backup':
            return self.send_data(backup_bytes(), content_type='application/octet-stream')
        if path == '/api/backup-verified':
            raw=backup_bytes()
            with tempfile.NamedTemporaryFile(prefix='rm_verify_',suffix='.db',delete=False) as tmp:
                tmp.write(raw); verify_path=tmp.name
            try:
                check=sqlite3.connect(verify_path)
                try: result=check.execute('PRAGMA integrity_check').fetchone()[0]
                finally: check.close()
                if result!='ok': raise ValueError('Backup gagal verifikasi integritas: '+str(result))
            finally:
                try: os.remove(verify_path)
                except OSError: pass
            return self.send_data(raw,content_type='application/octet-stream')
        if path == '/api/health':
            with connect() as db:
                integrity=db.execute('PRAGMA integrity_check').fetchone()[0]
                schema_version=db.execute('PRAGMA user_version').fetchone()[0]
                migration_rows=[dict(r) for r in db.execute('SELECT version,applied_at,note FROM schema_migrations ORDER BY version DESC LIMIT 5')]
                tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                required={'customers','history','onu','photos','wifi_credentials','super_users','odcs','odps','router_vlans','work_orders'}
                missing=sorted(required-tables)
                counts={}
                for table in sorted(required & tables):
                    counts[table]=db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
                fk_errors=len(db.execute('PRAGMA foreign_key_check').fetchall())
            try:
                import cryptography  # noqa: F401
                crypto_ok=True
            except ImportError: crypto_ok=False
            deps={'ping':bool(shutil.which('ping')),'tesseract':bool(shutil.which('tesseract')),
                  'termux_api':bool(shutil.which('termux-wifi-connectioninfo')),'cryptography':crypto_ok}
            return self.send_data({'ok':integrity=='ok' and not missing and fk_errors==0,
                'integrity':integrity,'schema_version':schema_version,'migrations':migration_rows,'missing_tables':missing,'foreign_key_errors':fk_errors,
                'counts':counts,'dependencies':deps,'python':sys.version.split()[0]})
        if path == '/api/fiber-map':
            q=parse_qs(urlparse(self.path).query);odc=str((q.get('odc') or [''])[0]).strip().upper()
            if not re.fullmatch(r'[A-Z0-9][A-Z0-9._-]{2,30}',odc):
                return self.send_data({'error':'Kode ODC tidak valid'},400)
            with connect() as db:
                mapping=db.execute('SELECT odc_id,router_name,vlan_id,area FROM router_vlans WHERE odc_id=?',(odc,)).fetchone()
                odps=[dict(r) for r in db.execute('SELECT id,name,area,capacity,odc_id FROM odps WHERE odc_id=? ORDER BY id',(odc,))]
            return self.send_data({'odc':odc,'mapping':dict(mapping) if mapping else None,'odps':odps})
        if path == '/api/auto':
            if os.environ.get('VRUZY_ANDROID') == '1':
                return self.send_data({'active': False, 'message': 'Import otomatis tidak tersedia di aplikasi Android. Gunakan menu OCR untuk membaca screenshot SPK.'})
            return self.send_data({**AUTO, 'active': any(os.path.isdir(d) for d in SHOT_DIRS)})
        if path == '/api/scan':
            return self.send_data(scan_gateways())
        if path == '/api/netmon/router-profiles':
            gateway=netmon_gateway()
            with connect() as db:
                rows=[dict(r) for r in db.execute('SELECT id,gateway,name,username,created_at,updated_at FROM router_profiles ORDER BY name COLLATE NOCASE')]
            matched=next((r for r in rows if r['gateway']==gateway),None)
            return self.send_data({'gateway':gateway,'matched':matched,'items':rows})
        if path == '/api/netmon/history':
            with connect() as db:
                rows=[dict(r) for r in db.execute('SELECT created_at,action,status,detail FROM netmon_history ORDER BY id DESC LIMIT 100')]
            return self.send_data({'items':rows,'count':len(rows)})
        if path == '/api/netmon/wifi-saved':
            with connect() as db:
                rows=[dict(r) for r in db.execute('SELECT id,ssid,security,created_at FROM wifi_credentials ORDER BY ssid COLLATE NOCASE')]
            return self.send_data({'items':rows})
        if path == '/api/netmon/info':
            return self.send_data(netmon_info_data())
        if path == '/api/netmon/wifi-scan':
            data=netmon_android_wifi_scan()
            if not isinstance(data,list):
                return self.send_data({'error':'Wi-Fi scan tidak tersedia. Pasang Termux:API, aktifkan Wi-Fi, dan izinkan akses lokasi.'},503)
            items=[]
            for item in data:
                freq=int(item.get('frequency_mhz') or 0)
                channel=14 if freq==2484 else ((freq-2407)//5 if freq<2500 and freq else ((freq-(5950 if freq>5950 else 5000))//5 if freq else None))
                items.append({'ssid':item.get('ssid') or '', 'bssid':item.get('bssid') or '', 'rssi':item.get('rssi'), 'frequency_mhz':freq or None, 'channel':channel})
            items.sort(key=lambda v: v.get('rssi') if v.get('rssi') is not None else -999, reverse=True)
            return self.send_data({'items':items})
        if path == '/api/erpro':
            am = ['am', 'start', '--user', '0', '-a']
            launch = am + ['android.intent.action.MAIN', '-c', 'android.intent.category.LAUNCHER', '-n', ERPRO_COMPONENT]
            store = am + ['android.intent.action.VIEW', '-d', 'market://details?id=id.artcak.erpro']
            for cmd, message in (
                    (launch, 'Membuka aplikasi ERPRO. Jika tidak muncul, izinkan Termux "Tampil di atas aplikasi lain".'),
                    (store, 'ERPRO tidak bisa dibuka langsung. Membuka Play Store: tekan "Buka" atau "Instal".')):
                try:
                    p = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                except (OSError, subprocess.TimeoutExpired):
                    continue
                if p.returncode == 0 and 'Error' not in p.stdout + p.stderr:
                    return self.send_data({'ok': True, 'message': message})
            return self.send_data({'error': 'Gagal membuka ERPRO. Buka manual dari menu HP.'}, 500)
        return self.send_data({'error':'Endpoint tidak ditemukan'}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        if not self.allowed(path):
            return
        try:
            if path.startswith('/api/netmon/'):
                raw=self.body(100_000)
                x=json.loads(raw.decode('utf-8')) if raw else {}
                if not isinstance(x,dict):raise ValueError('Format data NetMon tidak valid')
                if path == '/api/netmon/router-profile-save':
                    gateway=str(x.get('gateway') or '').strip()
                    try: addr=ipaddress.ip_address(gateway)
                    except ValueError: raise ValueError('Gateway harus berupa alamat IP.')
                    if addr.version!=4 or not addr.is_private: raise ValueError('Hanya gateway IPv4 privat yang diizinkan.')
                    username=str(x.get('username') or '').strip(); password=str(x.get('password') or '')
                    name=str(x.get('name') or 'Router').strip()[:80] or 'Router'
                    if not username or not password: raise ValueError('Username dan password wajib diisi.')
                    encrypted=credential_encrypt(password); now=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    with connect() as db:
                        db.execute('INSERT INTO router_profiles(gateway,name,username,password_enc,created_at,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(gateway) DO UPDATE SET name=excluded.name,username=excluded.username,password_enc=excluded.password_enc,updated_at=excluded.updated_at',(str(addr),name,username,encrypted,now,now))
                    return self.send_data({'ok':True,'gateway':str(addr),'name':name})
                if path == '/api/netmon/router-profile-reveal':
                    try: ident=int(x.get('id'))
                    except (TypeError,ValueError): raise ValueError('ID profil tidak valid.')
                    with connect() as db: row=db.execute('SELECT gateway,username,password_enc FROM router_profiles WHERE id=?',(ident,)).fetchone()
                    if not row: raise ValueError('Profil router tidak ditemukan.')
                    return self.send_data({'gateway':row['gateway'],'username':row['username'],'password':credential_decrypt(row['password_enc'])})
                if path == '/api/netmon/router-profile-delete':
                    try: ident=int(x.get('id'))
                    except (TypeError,ValueError): raise ValueError('ID profil tidak valid.')
                    with connect() as db: cur=db.execute('DELETE FROM router_profiles WHERE id=?',(ident,))
                    if not cur.rowcount: raise ValueError('Profil router tidak ditemukan.')
                    return self.send_data({'ok':True})
                if path == '/api/netmon/analyze':
                    action=str(x.get('action') or '').strip()
                    allowed={'ip_analyzer','subnet_calculator','gateway_detect','dns_lookup','dns_benchmark','lan_scan','mac_vendor','ip_conflict','ping_monitor','packet_loss','latency_history','traceroute','port_check','http_response','ssl_check','speed_monitor','wifi_signal','wifi_channel','interface_info','routing_table','public_ip','mtu_check','dhcp_info','connection_history','diagnostic_report','traffic_monitor','bandwidth_monitor','gateway_stability','dns_failover','route_change','duplicate_ip','device_vendor','uptime_tracker','quality_score','wifi_roaming','event_timeline','auto_suggestion'}
                    if action not in allowed: raise ValueError('Aksi Network Analyzer tidak dikenal.')
                    return self.send_data(netmon_analyze(action,x))
                if path == '/api/netmon/wifi-qr-import':
                    ssid,security,password=parse_android_wifi_qr(x.get('qr'))
                    if not password and security!='NOPASS': raise ValueError('Password tidak tersedia di QR')
                    encrypted=credential_encrypt(password) if password else ''
                    now=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    with connect() as db:
                        db.execute('INSERT INTO wifi_credentials(ssid,security,password_enc,created_at) VALUES(?,?,?,?) ON CONFLICT(ssid) DO UPDATE SET security=excluded.security,password_enc=excluded.password_enc,created_at=excluded.created_at',(ssid,security,encrypted,now))
                    return self.send_data({'ok':True,'ssid':ssid,'security':security})
                if path == '/api/netmon/wifi-reveal':
                    try: ident=int(x.get('id'))
                    except (TypeError,ValueError): raise ValueError('ID kredensial tidak valid')
                    with connect() as db: row=db.execute('SELECT ssid,password_enc FROM wifi_credentials WHERE id=?',(ident,)).fetchone()
                    if not row: raise ValueError('Kredensial tidak ditemukan')
                    password=credential_decrypt(row['password_enc']) if row['password_enc'] else '(jaringan tanpa password)'
                    return self.send_data({'ssid':row['ssid'],'password':password})
                if path == '/api/netmon/wifi-delete':
                    try: ident=int(x.get('id'))
                    except (TypeError,ValueError): raise ValueError('ID kredensial tidak valid')
                    with connect() as db:
                        cur=db.execute('DELETE FROM wifi_credentials WHERE id=?',(ident,))
                    if not cur.rowcount: raise ValueError('Kredensial Wi-Fi tidak ditemukan')
                    return self.send_data({'ok':True,'deleted':cur.rowcount})
                if path == '/api/netmon/port-check':
                    host=str(x.get('host') or '').strip()
                    try: addr=ipaddress.ip_address(host)
                    except ValueError: raise ValueError('Gunakan alamat IP privat IPv4 perangkat lokal')
                    if addr.version!=4 or not addr.is_private: raise ValueError('Hanya IP privat IPv4 yang diizinkan')
                    try: port=int(x.get('port'))
                    except (TypeError,ValueError): raise ValueError('Port harus angka 1-65535')
                    if not 1<=port<=65535: raise ValueError('Port harus angka 1-65535')
                    started=time.time()
                    try:
                        with socket.create_connection((str(addr),port),timeout=1.5): opened=True; detail='Koneksi TCP berhasil.'
                    except OSError as e: opened=False; detail=str(e) or 'Tidak ada respons.'
                    return self.send_data({'host':str(addr),'port':port,'open':opened,'elapsed_ms':round((time.time()-started)*1000,1),'detail':detail})
                if path == '/api/netmon/ping':
                    hosts=x.get('hosts') or []
                    if not isinstance(hosts,list) or not 1<=len(hosts)<=8:raise ValueError('Masukkan 1 sampai 8 host untuk dipantau')
                    cleaned=list(dict.fromkeys(netmon_valid_host(h) for h in hosts))
                    with ThreadPoolExecutor(max_workers=min(8,len(cleaned))) as pool:
                        values=list(pool.map(netmon_ping,cleaned))
                    return self.send_data({'results':[{'host':h,'ms':v} for h,v in zip(cleaned,values)]})
                if path == '/api/netmon/lan-scan':
                    ip=netmon_local_ip()
                    if not ip:raise ValueError('IP lokal tidak terdeteksi. Sambungkan HP ke Wi-Fi terlebih dahulu.')
                    parsed=ipaddress.ip_address(ip)
                    if not parsed.is_private or parsed.version!=4:raise ValueError('Pemindaian LAN hanya tersedia pada jaringan IPv4 privat lokal')
                    net=ipaddress.ip_network(f'{ip}/24',strict=False)
                    targets=[str(h) for h in net.hosts() if str(h)!=ip]
                    # Ping discovery plus the Android/Linux neighbor cache. Some devices
                    # block ICMP but still appear in ARP/neigh, so merge both sources.
                    with ThreadPoolExecutor(max_workers=64) as pool:
                        vals=list(pool.map(netmon_ping,targets))
                    responding={h:round(v,2) for h,v in zip(targets,vals) if v is not None}
                    neighbors=netmon_arp_entries()
                    merged={}
                    for host,latency in responding.items():
                        merged[host]={'ip':host,'latency_ms':latency,'mac':None,'source':'Ping'}
                    for host,macs in neighbors.items():
                        try:
                            if ipaddress.ip_address(host) not in net or host==ip: continue
                        except ValueError: continue
                        row=merged.setdefault(host,{'ip':host,'latency_ms':None,'mac':None,'source':'ARP / Neighbor'})
                        row['mac']=sorted(macs)[0] if macs else None
                        row['source']='Ping + ARP / Neighbor' if host in responding else 'ARP / Neighbor'
                    devices=[{'ip':ip,'latency_ms':None,'mac':None,'source':'HP ini · perangkat yang menjalankan VruzyPro'}]
                    devices.extend(merged.values())
                    devices.sort(key=lambda z:tuple(int(part) for part in z['ip'].split('.')))
                    items=[{'ip':h,'latency_ms':v} for h,v in sorted(responding.items(),key=lambda z:tuple(int(part) for part in z[0].split('.')))]
                    wifi=netmon_wifi_info() or {}
                    return self.send_data({'subnet':str(net),'count':len(devices),'responding_count':len(responding),
                        'neighbor_count':sum(1 for z in devices if z.get('mac')),'devices':devices,'items':items,
                        'local_ip':ip,'gateway':netmon_gateway(),'ssid':wifi.get('ssid') or None,
                        'note':'Jumlah adalah HP ini ditambah perangkat lain yang terdeteksi dari ping dan neighbor cache; bukan daftar DHCP router yang dijamin lengkap.'})
                if path == '/api/netmon/dns':
                    host=netmon_valid_host(x.get('host'))
                    start=time.time()
                    records=socket.getaddrinfo(host,None)
                    ips=sorted({r[4][0] for r in records})
                    return self.send_data({'host':host,'addresses':ips,'elapsed_ms':round((time.time()-start)*1000,1)})
                if path == '/api/netmon/trace':
                    host=netmon_valid_host(x.get('host'))
                    return self.send_data(netmon_trace(host))
                if path == '/api/netmon/speedtest':
                    from urllib.request import Request

                    headers = {
                        'User-Agent': 'VruzyPro-Android/1.1',
                        'Cache-Control': 'no-cache'
                    }
                    latencies = []

                    for _ in range(3):
                        try:
                            started = time.perf_counter()
                            request = Request(
                                'https://speed.cloudflare.com/__down?bytes=1',
                                headers=headers
                            )
                            with urlopen(request, timeout=12) as response:
                                response.read(1)
                            latencies.append((time.perf_counter() - started) * 1000)
                        except Exception:
                            pass

                    download_mbps = None
                    upload_mbps = None
                    messages = []

                    try:
                        target = 5_000_000
                        downloaded = 0
                        started = time.perf_counter()
                        request = Request(
                            'https://speed.cloudflare.com/__down?bytes=' + str(target),
                            headers=headers
                        )
                        with urlopen(request, timeout=40) as response:
                            while downloaded < target:
                                chunk = response.read(min(65536, target - downloaded))
                                if not chunk:
                                    break
                                downloaded += len(chunk)
                        elapsed = max(0.001, time.perf_counter() - started)
                        if downloaded < 100000:
                            raise ValueError('Data download terlalu sedikit')
                        download_mbps = downloaded * 8 / elapsed / 1_000_000
                        messages.append(
                            'Download: %.2f MB dalam %.2f detik.'
                            % (downloaded / 1_000_000, elapsed)
                        )
                    except Exception as e:
                        messages.append('Download gagal: ' + str(e)[:160])

                    try:
                        payload = os.urandom(2_000_000)
                        started = time.perf_counter()
                        request = Request(
                            'https://speed.cloudflare.com/__up',
                            data=payload,
                            headers=dict(headers, **{'Content-Type': 'application/octet-stream'}),
                            method='POST'
                        )
                        with urlopen(request, timeout=45) as response:
                            response.read(1024)
                        elapsed = max(0.001, time.perf_counter() - started)
                        upload_mbps = len(payload) * 8 / elapsed / 1_000_000
                        messages.append(
                            'Upload: 2 MB data acak dalam %.2f detik.' % elapsed
                        )
                    except Exception as e:
                        messages.append(
                            'Upload gagal pada server tes: ' + str(e)[:160]
                        )

                    if download_mbps is None and upload_mbps is None:
                        return self.send_data({
                            'error': 'Speed test HTTPS tidak dapat menghubungi server tes. '
                                     + ' '.join(messages)
                        }, 502)

                    messages.append(
                        'Server: speed.cloudflare.com. Tanpa speedtest-cli. '
                        'Upload hanya berisi data acak, bukan data pengguna. '
                        'Server tes dapat melihat alamat IP perangkat.'
                    )

                    return self.send_data({
                        'ping_ms': round(min(latencies), 2) if latencies else None,
                        'download_mbps': (
                            round(download_mbps, 2) if download_mbps is not None else None
                        ),
                        'upload_mbps': (
                            round(upload_mbps, 2) if upload_mbps is not None else None
                        ),
                        'server': 'Cloudflare · speed.cloudflare.com',
                        'sponsor': 'Tes HTTPS langsung',
                        'output': '\n'.join(messages)
                    })
            if path == '/api/fiber-link':
                x=json.loads(self.body(100_000).decode('utf-8'))
                if not isinstance(x,dict): raise ValueError('Format data tidak valid')
                cid=str(x.get('id') or '').strip();odc=str(x.get('odc') or '').strip().upper();odp=str(x.get('odp') or '').strip().upper();sn=str(x.get('sn') or '').strip()
                if not cid: raise ValueError('ID pelanggan wajib diisi')
                if not re.fullmatch(r'[A-Z0-9][A-Z0-9._-]{2,30}',odc): raise ValueError('Kode ODC tidak valid')
                if not re.fullmatch(r'[A-Z0-9][A-Z0-9./_-]{2,50}',odp): raise ValueError('Kode ODP tidak valid')
                now=datetime.now().isoformat(timespec='seconds')
                with connect() as db:
                    if not db.execute('SELECT 1 FROM customers WHERE id=?',(cid,)).fetchone(): raise ValueError('Pelanggan tidak ditemukan')
                    mapping=db.execute('SELECT router_name,vlan_id,area FROM router_vlans WHERE odc_id=?',(odc,)).fetchone()
                    db.execute("INSERT INTO odcs(id,name,area,router_name,vlan_id,created_at) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET router_name=CASE WHEN excluded.router_name<>'' THEN excluded.router_name ELSE odcs.router_name END,vlan_id=COALESCE(excluded.vlan_id,odcs.vlan_id)",(odc,odc,mapping['area'] if mapping else '',mapping['router_name'] if mapping else '',mapping['vlan_id'] if mapping else None,now))
                    db.execute("INSERT INTO odps(id,name,area,capacity,odc_id,router_name,created_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET odc_id=excluded.odc_id,router_name=CASE WHEN excluded.router_name<>'' THEN excluded.router_name ELSE odps.router_name END",(odp,odp,mapping['area'] if mapping else '',8,odc,mapping['router_name'] if mapping else '',now))
                    db.execute("INSERT INTO onu(cid,sn,odp,redaman) VALUES(?,?,?,'') ON CONFLICT(cid) DO UPDATE SET sn=CASE WHEN excluded.sn<>'' THEN excluded.sn ELSE onu.sn END,odp=excluded.odp",(cid,sn,odp))
                    row=db.execute('SELECT detail FROM customers WHERE id=?',(cid,)).fetchone();lines=[v for v in (row['detail'] or '').splitlines() if not re.match(r'^Kode ODC:|^Kode ODP:',v.strip(),re.I)]
                    lines.extend(['Kode ODC: '+odc,'Kode ODP: '+odp])
                    db.execute('UPDATE customers SET detail=?,area=CASE WHEN length(?)>0 THEN ? ELSE area END,updated_at=? WHERE id=?',('\n'.join(lines),mapping['area'] if mapping else '',mapping['area'] if mapping else '',now,cid))
                return self.send_data({'ok':True,'id':cid,'odc':odc,'odp':odp,'router':mapping['router_name'] if mapping else '', 'vlan_id':mapping['vlan_id'] if mapping else None,'mapped':bool(mapping)})
            if path == '/api/customers':
                x = json.loads(self.body().decode('utf-8'))
                if not isinstance(x, dict):
                    raise ValueError('Format data tidak valid')
                field = lambda k: str(x.get(k) or '').strip()
                cid, name = field('id'), field('name')
                if not cid or not name:
                    return self.send_data({'error':'ID dan nama wajib diisi'}, 400)
                status = clean_status(x.get('status'))
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                values = (cid,name,field('phone'),field('address'),field('area'),status,field('note'),now)
                with connect() as db:
                    old = db.execute('SELECT id FROM customers WHERE id=? COLLATE NOCASE', (cid,)).fetchone()
                    if old: values = (old[0],) + values[1:]
                    db.execute('''INSERT INTO customers(id,name,phone,address,area,status,note,updated_at) VALUES(?,?,?,?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET name=excluded.name,phone=excluded.phone,address=excluded.address,area=excluded.area,status=excluded.status,note=excluded.note,updated_at=excluded.updated_at''', values)
                return self.send_data({'ok':True})
            if path == '/api/onu':
                x = json.loads(self.body().decode('utf-8'))
                if not isinstance(x, dict): raise ValueError('Format data tidak valid')
                with connect() as db:
                    if not db.execute('SELECT 1 FROM customers WHERE id=?', (str(x.get('id') or '').strip(),)).fetchone():
                        raise ValueError('Pelanggan tidak ditemukan')
                    db.execute('INSERT OR REPLACE INTO onu VALUES(?,?,?,?)',
                               tuple(str(x.get(k) or '').strip() for k in ('id','sn','odp','redaman')))
                return self.send_data({'ok':True})
            if path == '/api/photo':
                q = parse_qs(urlparse(self.path).query)
                cid, kind, raw = q.get('id', [''])[0], q.get('kind', [''])[0], self.body()
                if kind not in ('sebelum','sesudah') or not raw.startswith(b'\xff\xd8'):
                    raise ValueError('Foto tidak valid')
                name = os.urandom(16).hex() + '.jpg'
                with connect() as db:
                    if not db.execute('SELECT 1 FROM customers WHERE id=?', (cid,)).fetchone():
                        raise ValueError('Pelanggan tidak ditemukan')
                    os.makedirs(PHOTO_DIR, exist_ok=True)
                    with open(os.path.join(PHOTO_DIR, name), 'wb') as f:
                        f.write(raw)
                    db.execute("INSERT INTO photos VALUES(?,?,datetime('now','localtime'),?)", (cid, kind, name))
                return self.send_data({'ok':True})
            if path == '/api/restore':
                restore(self.body(50_000_000))
                return self.send_data({'ok':True})
            if path == '/api/spk':
                return self.send_data({'ok':True,'names':read_spk(self.body())})
            if path == '/api/import':
                raw = self.body().decode('utf-8-sig')
                delimiter = max(',;\t', key=raw.split('\n', 1)[0].count)
                reader = csv.DictReader(io.StringIO(raw, newline=''), delimiter=delimiter)
                if not reader.fieldnames:
                    return self.send_data({'error':'CSV kosong atau header tidak ditemukan'}, 400)
                mapped = {}
                for original in reader.fieldnames:
                    h = normalize_header(original)
                    for key, aliases in HEADER_ALIASES.items():
                        if h in aliases: mapped[key] = original
                if 'id' not in mapped or 'name' not in mapped:
                    return self.send_data({'error':'Kolom ID dan nama tidak ditemukan. Gunakan template CSV.'}, 400)
                count = 0
                # Hanya timpa kolom yang benar-benar ada di CSV
                columns = [k for k in HEADER_ALIASES if k != 'id' and k in mapped] + ['updated_at']
                updates = ','.join(f"{c}=COALESCE(NULLIF(excluded.{c},'{'UNKNOWN' if c == 'status' else ''}'),{c})" for c in columns)
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                with connect() as db:
                    for row in reader:
                        cid = (row.get(mapped['id']) or '').strip()
                        name = (row.get(mapped['name']) or '').strip()
                        if not cid or not name: continue
                        def val(k): return (row.get(mapped[k]) or '').strip() if k in mapped else ''
                        values = (cid,name,val('phone'),val('address'),val('area'),clean_status(val('status')),val('note'),now)
                        db.execute(f'''INSERT INTO customers(id,name,phone,address,area,status,note,updated_at) VALUES(?,?,?,?,?,?,?,?)
                        ON CONFLICT(id) DO UPDATE SET {updates}''', values)
                        count += 1
                return self.send_data({'ok':True,'imported':count})
            return self.send_data({'error':'Endpoint tidak ditemukan'}, 404)
        except (ValueError, UnicodeDecodeError, sqlite3.Error, csv.Error, OSError, TypeError, KeyError, AttributeError, OverflowError) as e:
            return self.send_data({'error':str(e)}, 400)

    def do_DELETE(self):
        path = urlparse(self.path).path
        if not self.allowed(path):
            return
        if path.startswith('/api/customers/'):
            cid = unquote(path.split('/')[-1])
            with connect() as db:
                for r in db.execute('SELECT file FROM photos WHERE cid=?', (cid,)).fetchall():
                    try: os.remove(os.path.join(PHOTO_DIR, r['file']))
                    except OSError: pass
                cur = db.execute('DELETE FROM customers WHERE id=?', (cid,))
            return self.send_data({'ok':True,'deleted':cur.rowcount})
        return self.send_data({'error':'Endpoint tidak ditemukan'}, 404)

    @staticmethod
    def open_url(url):
        try: subprocess.Popen(['termux-open-url',url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except FileNotFoundError: webbrowser.open(url)


def main():
    global PORT
    with connect():
        pass
    threading.Thread(target=watch, daemon=True).start()
    threading.Thread(target=watch_notifications, daemon=True).start()
    # Bind the first available localhost port. Android/Termux may report
    # EADDRINUSE even when socket inspection tools are permission-restricted.
    server = None
    selected_port = PORT
    last_error = None
    for candidate_port in range(PORT, PORT + 21):
        try:
            server = ThreadingHTTPServer((HOST, candidate_port), Handler)
            selected_port = candidate_port
            break
        except OSError as exc:
            last_error = exc
            if exc.errno != errno.EADDRINUSE:
                raise
    if server is None:
        raise OSError(f'Tidak menemukan port kosong dari {PORT} sampai {PORT + 20}') from last_error
    PORT = selected_port
    ALLOWED_HOSTS.clear()
    ALLOWED_HOSTS.update({f'127.0.0.1:{PORT}', f'localhost:{PORT}'})
    url = f'http://{HOST}:{PORT}'
    print('\nVRUZYPRO - TERMUX')
    print('Dashboard:', url)
    print('Database :', DB)
    print('CLI interaktif: python RouterManager_Super_Termux.py --cli')
    print('Tekan CTRL+C untuk berhenti.')
    threading.Timer(1.0, lambda: Handler.open_url(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: print('\nVruzyPro dihentikan.')
    finally: server.server_close()


# ---------------- RouterManager Super extension ----------------
import secrets
from datetime import timedelta
SUPER_SESSIONS = {}
SUPER_LOCK = threading.RLock()

def credential_encrypt(value):
    value=str(value or '').strip()
    if not value:return ''
    from cryptography.fernet import Fernet
    key_path=DB+'.credential.key'
    if os.path.exists(key_path):
        with open(key_path,'rb') as f:key=f.read().strip()
    else:
        key=Fernet.generate_key(); fd=os.open(key_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f:f.write(key)
    return 'enc:'+Fernet(key).encrypt(value.encode()).decode('ascii')

def credential_decrypt(value):
    if not value:return ''
    if not str(value).startswith('enc:'):raise ValueError('Kredensial belum terenkripsi; impor ulang SPK untuk menyimpannya dengan aman')
    from cryptography.fernet import Fernet,InvalidToken
    key_path=DB+'.credential.key'
    if not os.path.exists(key_path):raise ValueError('Kunci enkripsi tidak ditemukan. Pulihkan file kunci bersama database backup.')
    with open(key_path,'rb') as f:key=f.read().strip()
    try:return Fernet(key).decrypt(str(value)[4:].encode()).decode()
    except InvalidToken:raise ValueError('Kunci enkripsi tidak cocok')

def extract_network_codes(raw):
    """Extract ODC/ODP from text copied or OCR'd from the Data ONU section."""
    text=str(raw or '').replace('–','-').replace('—','-').replace('−','-')
    # Prefer explicitly labelled fields; OCR may omit the colon or add spaces.
    odc_match=re.search(r'(?im)\bODC\b\s*[:#=\-]?\s*((?:BTM\s*)?\d{3,4})\b',text)
    odp_match=re.search(r'(?im)\bODP\b\s*[:#=\-]?\s*([A-Z0-9][A-Z0-9./_\-]{2,50})',text)
    odc=odc_match.group(1).upper().replace(' ','') if odc_match else ''
    odp=odp_match.group(1).strip(' .,:;') .upper() if odp_match else ''
    # Common combined notation: BTM014-A1-007 (ODC + ODP splitter/port).
    combined=re.search(r'\b(BTM\d{3,4})\s*[-/]\s*([A-Z]\d{1,2})\s*[-/]\s*(\d{1,3})\b',text,re.I)
    if combined:
        odc=odc or combined.group(1).upper()
        odp=odp or (combined.group(2).upper()+'-'+combined.group(3).zfill(3))
    # If the labelled ODP contains the complete combined notation, split it too.
    full=re.search(r'\b(BTM\d{3,4})[-/]([A-Z]\d{1,2})[-/](\d{1,3})\b',odp,re.I)
    if full:
        odc=odc or full.group(1).upper()
        odp=full.group(2).upper()+'-'+full.group(3).zfill(3)
    return odc,odp

def infer_network_codes(raw):
    return extract_network_codes(raw)

def super_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 180_000).hex()

def super_init():
    with connect() as db:
        statements = [
          "CREATE TABLE IF NOT EXISTS super_users(username TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL, technician_id INTEGER, active INTEGER DEFAULT 1, created_at TEXT)",
          "CREATE TABLE IF NOT EXISTS technicians(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT DEFAULT '', active INTEGER DEFAULT 1, created_at TEXT)",
          "CREATE TABLE IF NOT EXISTS odps(id TEXT PRIMARY KEY, name TEXT DEFAULT '', area TEXT DEFAULT '', capacity INTEGER DEFAULT 8, lat REAL, lon REAL, notes TEXT DEFAULT '', created_at TEXT)",
          "CREATE TABLE IF NOT EXISTS onu_readings(id INTEGER PRIMARY KEY AUTOINCREMENT, cid TEXT NOT NULL, sn TEXT DEFAULT '', odp TEXT DEFAULT '', rx_power REAL, tx_power REAL, source TEXT DEFAULT 'manual', created_at TEXT)",
          "CREATE TABLE IF NOT EXISTS work_orders(id TEXT PRIMARY KEY, cid TEXT NOT NULL, type TEXT DEFAULT 'Gangguan', priority TEXT DEFAULT 'Normal', status TEXT DEFAULT 'Menunggu', technician_id INTEGER, description TEXT DEFAULT '', created_at TEXT, updated_at TEXT, started_at TEXT, finished_at TEXT)",
          "CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY, odp_id TEXT NOT NULL, status TEXT DEFAULT 'Terindikasi', summary TEXT DEFAULT '', affected_count INTEGER DEFAULT 0, created_at TEXT, closed_at TEXT)",
          "CREATE TABLE IF NOT EXISTS incident_customers(incident_id TEXT, cid TEXT, PRIMARY KEY(incident_id,cid))",
          "CREATE TABLE IF NOT EXISTS customer_locations(cid TEXT PRIMARY KEY, lat REAL NOT NULL, lon REAL NOT NULL, updated_at TEXT)",
          "CREATE TABLE IF NOT EXISTS super_audit(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, action TEXT, detail TEXT, created_at TEXT)",
          "CREATE TABLE IF NOT EXISTS erpro_spk(id INTEGER PRIMARY KEY AUTOINCREMENT, spk_no TEXT UNIQUE, customer_id TEXT DEFAULT '', customer_name TEXT DEFAULT '', phone TEXT DEFAULT '', address TEXT DEFAULT '', odc TEXT DEFAULT '', odc_port TEXT DEFAULT '', odp TEXT DEFAULT '', odp_port TEXT DEFAULT '', onu_model TEXT DEFAULT '', onu_sn TEXT DEFAULT '', onu_mac TEXT DEFAULT '', pppoe_username TEXT DEFAULT '', pppoe_password TEXT DEFAULT '', technician TEXT DEFAULT '', status TEXT DEFAULT '', raw_text TEXT DEFAULT '', created_at TEXT, updated_at TEXT)",
          "CREATE TABLE IF NOT EXISTS odcs(id TEXT PRIMARY KEY, name TEXT DEFAULT '', area TEXT DEFAULT '', lat REAL, lon REAL, notes TEXT DEFAULT '', created_at TEXT)"
        ]
        for sql in statements: db.execute(sql)
        for table,col,decl in [('odcs','router_name',"TEXT DEFAULT ''"),('odcs','vlan_id','INTEGER'),('odps','odc_id',"TEXT DEFAULT ''"),('odps','router_name',"TEXT DEFAULT ''"),('erpro_spk','vlan_id','INTEGER'),('erpro_spk','router_name',"TEXT DEFAULT ''")]:
            present={r[1] for r in db.execute(f'PRAGMA table_info({table})')}
            if col not in present: db.execute(f'ALTER TABLE {table} ADD COLUMN {col} {decl}')
        db.execute("CREATE TABLE IF NOT EXISTS router_vlans(odc_id TEXT PRIMARY KEY,router_name TEXT NOT NULL,vlan_id INTEGER NOT NULL,area TEXT DEFAULT '',updated_at TEXT)")
        seed=[('BTM017','Router 4',301,'SWADEBI'),('BTM018','Router 4',301,'B.LAUT'),('BTM026','Router 4',3763,'MAHKOTA'),('BTM013','Router 2',3752,'CG'),('BTM014','Router 2',3753,'BELIMBING'),('BTM015','Router 2',3754,'B.KOLAM'),('BTM019','Router 3',3750,'ABADI'),('BTM020','Router 3',3751,'B.DALAM'),('BTM021','Router 3',3756,'B.WAHYU'),('BTM023','Router 3',3757,'TJ.BUNTUNG B'),('BTM022','Router 3',3758,'TJ.BUNTUNG A'),('BTM024','Router 3',3759,'PALAPA'),('BTM025','Router 3',3760,'NUSA JAYA'),('BTM027','Router 5',3800,'TIBAN 1'),('BTM028','Router 5',3801,'TIBAN MAS INDAH')]
        for oid,router,vlan,area in seed:
            db.execute('INSERT OR IGNORE INTO router_vlans(odc_id,router_name,vlan_id,area,updated_at) VALUES(?,?,?,?,?)',(oid,router,vlan,area,datetime.now().isoformat(timespec='seconds')))
            db.execute('INSERT OR IGNORE INTO odcs(id,name,area,router_name,vlan_id,created_at) VALUES(?,?,?,?,?,?)',(oid,area,area,router,vlan,datetime.now().isoformat(timespec='seconds')))
        db.execute("CREATE INDEX IF NOT EXISTS idx_readings_cid_date ON onu_readings(cid,created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_work_status ON work_orders(status,created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_incidents_odp ON incidents(odp_id,status)")
        count=db.execute('SELECT COUNT(*) FROM super_users').fetchone()[0]
    if count == 0 and os.environ.get('VRUZY_ANDROID') != '1':
        print('\n=== SETUP AKUN SUPER ADMIN ===')
        import getpass
        username=input('Username admin [admin]: ').strip() or 'admin'
        while True:
            password=getpass.getpass('Password admin (min. 8 karakter): ')
            if len(password)>=8: break
            print('Password minimal 8 karakter.')
        salt=os.urandom(16)
        with connect() as db:
            db.execute('INSERT INTO super_users(username,salt,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                       (username,salt.hex(),super_hash(password,salt),'admin',datetime.now().isoformat(timespec='seconds')))
        print('Akun Super Admin berhasil dibuat. Simpan password dengan aman.\n')

def super_audit(db, username, action, detail=''):
    db.execute('INSERT INTO super_audit(username,action,detail,created_at) VALUES(?,?,?,?)',
               (username,action,detail,datetime.now().isoformat(timespec='seconds')))

def super_user(handler):
    token=handler.headers.get('X-User-Token','')
    with SUPER_LOCK:
        sess=SUPER_SESSIONS.get(token)
        if not sess or sess['expires'] < time.time():
            SUPER_SESSIONS.pop(token,None); return None
        return sess

def super_json(handler):
    raw=handler.body(1_000_000)
    x=json.loads(raw.decode('utf-8')) if raw else {}
    if not isinstance(x,dict): raise ValueError('Format JSON tidak valid')
    return x

def super_date_filter(q):
    start=q.get('from',[''])[0]; end=q.get('to',[''])[0]
    if start and not re.fullmatch(r'\d{4}-\d\d-\d\d',start): raise ValueError('Tanggal awal tidak valid')
    if end and not re.fullmatch(r'\d{4}-\d\d-\d\d',end): raise ValueError('Tanggal akhir tidak valid')
    return start,end

def super_report_rows(start='',end=''):
    sql="""SELECT w.id,w.cid,COALESCE(c.name,'') customer_name,w.type,w.priority,w.status,
      COALESCE(t.name,'') technician_name,w.description,w.created_at,w.started_at,w.finished_at
      FROM work_orders w LEFT JOIN customers c ON c.id=w.cid LEFT JOIN technicians t ON t.id=w.technician_id WHERE 1=1"""
    args=[]
    if start: sql+=' AND date(w.created_at)>=date(?)';args.append(start)
    if end: sql+=' AND date(w.created_at)<=date(?)';args.append(end)
    sql+=' ORDER BY w.created_at DESC'
    with connect() as db:return [dict(r) for r in db.execute(sql,args)]



import threading

_SETUP_LOCK = threading.Lock()
_SETUP_ATTEMPTS = {}

def super_setup_status(self):
    with connect() as db:
        count = db.execute('SELECT COUNT(*) FROM super_users').fetchone()[0]
    return self.send_data({'setup_needed': count == 0})

def super_create_first_admin(self):
    if os.environ.get('VRUZY_ANDROID') != '1':
        return self.send_data({'error': 'Setup ini hanya untuk aplikasi Android'}, 403)

    remote = self.client_address[0]
    now = time.time()
    attempts = [t for t in _SETUP_ATTEMPTS.get(remote, []) if now - t < 300]
    if len(attempts) >= 8:
        return self.send_data({'error': 'Terlalu banyak percobaan. Coba lagi beberapa menit.'}, 429)
    _SETUP_ATTEMPTS[remote] = attempts + [now]

    try:
        length = int(self.headers.get('Content-Length', '0'))
    except ValueError:
        length = 0
    if length <= 0 or length > 8192:
        return self.send_data({'error': 'Data pengaturan tidak valid'}, 400)

    try:
        x = json.loads(self.rfile.read(length).decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return self.send_data({'error': 'Data pengaturan tidak valid'}, 400)
    if not isinstance(x, dict):
        return self.send_data({'error': 'Data pengaturan tidak valid'}, 400)

    username = str(x.get('username', '')).strip()
    password = str(x.get('password', ''))
    password2 = str(x.get('password_confirm', ''))

    if not re.fullmatch(r'[A-Za-z0-9_.-]{3,32}', username):
        return self.send_data({'error': 'Username 3-32 karakter: huruf, angka, titik, _ atau -'}, 400)
    if len(password) < 8 or len(password) > 256:
        return self.send_data({'error': 'Password harus 8-256 karakter'}, 400)
    if password != password2:
        return self.send_data({'error': 'Konfirmasi password tidak sama'}, 400)

    with _SETUP_LOCK:
        with connect() as db:
            count = db.execute('SELECT COUNT(*) FROM super_users').fetchone()[0]
            if count != 0:
                return self.send_data({'error': 'Admin sudah ada. Gunakan login.'}, 409)
            salt = os.urandom(16)
            db.execute(
                "INSERT INTO super_users(username,salt,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                (username, salt.hex(), super_hash(password, salt), 'admin',
                 datetime.now().isoformat(timespec='seconds'))
            )
            super_audit(db, username, 'FIRST_ADMIN_SETUP',
                        'Admin pertama dibuat melalui Android')

    _SETUP_ATTEMPTS.pop(remote, None)
    return self.send_data({'ok': True})

def super_route_get(self,path):
    if path == '/api/super/setup_status':
        return super_setup_status(self)
    if path == '/api/super/login':
        return self.send_data({'error':'Gunakan POST untuk login'},405)
    sess=super_user(self)
    if not sess:return self.send_data({'error':'Login Super diperlukan'},401)
    if path == '/api/super/customer_master':
        q=parse_qs(urlparse(self.path).query);cid=str((q.get('id') or [''])[0]).strip()
        if not cid:raise ValueError('ID pelanggan belum dipilih')
        with connect() as db:
            c=db.execute('SELECT * FROM customers WHERE id=?',(cid,)).fetchone()
            if not c:raise ValueError('Pelanggan tidak ditemukan')
            u=db.execute('SELECT * FROM onu WHERE cid=?',(cid,)).fetchone()
            loc=db.execute('SELECT * FROM customer_locations WHERE cid=?',(cid,)).fetchone()
            er=db.execute('SELECT odc,odp,router_name,vlan_id,onu_sn FROM erpro_spk WHERE customer_id=? ORDER BY updated_at DESC LIMIT 1',(cid,)).fetchone()
            inferred_odc, inferred_odp = infer_network_codes(c['detail'] or '')
            detail_odc = re.search(r'(?im)^Kode ODC:\s*(.+)$', c['detail'] or '')
            detail_odp = re.search(r'(?im)^Kode ODP:\s*(.+)$', c['detail'] or '')
            odc_value = er['odc'] if er and er['odc'] else (detail_odc.group(1).strip() if detail_odc else inferred_odc)
            odp_value = u['odp'] if u and u['odp'] else (er['odp'] if er and er['odp'] else (detail_odp.group(1).strip() if detail_odp else inferred_odp))
            mapping=db.execute('SELECT router_name,vlan_id FROM router_vlans WHERE odc_id=?',(odc_value,)).fetchone()
        er_data=dict(er) if er else {}
        if odc_value: er_data['odc']=odc_value
        if odp_value: er_data['odp']=odp_value
        return self.send_data({'customer':dict(c),'onu':dict(u) if u else None,'location':dict(loc) if loc else None,'erpro':er_data or None,'mapping':dict(mapping) if mapping else None})
    if path == '/api/super/erpro_items':
        if sess['role'] not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat melihat data SPK ERPRO'},403)
        with connect() as db:
            rows=[dict(r) for r in db.execute("SELECT id,spk_no,customer_id,customer_name,phone,address,odc,odc_port,odp,odp_port,onu_model,onu_sn,onu_mac,pppoe_username,CASE WHEN length(pppoe_password)>0 THEN 'ENCRYPTED' ELSE '' END pppoe_password,technician,status,vlan_id,router_name,updated_at FROM erpro_spk ORDER BY updated_at DESC LIMIT 200")]
        return self.send_data({'items':rows})
    if path == '/api/super/credential':
        if sess['role'] not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat melihat kredensial'},403)
        q=parse_qs(urlparse(self.path).query);rid=int((q.get('id') or ['0'])[0])
        with connect() as db:row=db.execute('SELECT customer_id,pppoe_username,pppoe_password FROM erpro_spk WHERE id=?',(rid,)).fetchone()
        if not row:raise ValueError('Data SPK tidak ditemukan')
        secret=credential_decrypt(row['pppoe_password']) if row['pppoe_password'] else ''
        with connect() as db:super_audit(db,sess['username'],'VIEW_PPPOE_CREDENTIAL',row['customer_id'])
        return self.send_data({'username':row['pppoe_username'],'password':secret})
    if path == '/api/super/vlans':
        with connect() as db:return self.send_data({'items':[dict(r) for r in db.execute('SELECT * FROM router_vlans ORDER BY router_name,odc_id')]})
    if path == '/api/super/odcs':
        with connect() as db:return self.send_data({'items':[dict(r) for r in db.execute('SELECT * FROM odcs ORDER BY id')]})
    if path == '/api/super/dashboard':
        with connect() as db:
            return self.send_data({'open_jobs':db.execute("SELECT COUNT(*) FROM work_orders WHERE status NOT IN ('Selesai','Dibatalkan')").fetchone()[0],
              'odp_count':db.execute('SELECT COUNT(*) FROM odps').fetchone()[0],
              'active_incidents':db.execute("SELECT COUNT(*) FROM incidents WHERE status<>'Selesai'").fetchone()[0], 'role':sess['role']})
    if path == '/api/super/technicians':
        with connect() as db:return self.send_data({'items':[dict(r) for r in db.execute('SELECT * FROM technicians ORDER BY name')]})
    if path == '/api/super/users':
        if sess['role']!='admin':return self.send_data({'error':'Hanya admin yang dapat melihat akun'},403)
        with connect() as db:return self.send_data({'items':[dict(r) for r in db.execute('SELECT username,role,technician_id,active,created_at FROM super_users ORDER BY username')]})
    if path == '/api/super/odps':
        with connect() as db:
            rows=[dict(r) for r in db.execute("SELECT o.*,(SELECT COUNT(*) FROM onu u WHERE u.odp=o.id) used FROM odps o ORDER BY o.id")]
        return self.send_data({'items':rows})
    if path == '/api/super/workorders':
        with connect() as db:
            if sess['role']=='technician':
                u=db.execute('SELECT technician_id FROM super_users WHERE username=?',(sess['username'],)).fetchone()
                rows=[dict(r) for r in db.execute("SELECT w.*,c.name customer_name,t.name technician_name FROM work_orders w LEFT JOIN customers c ON c.id=w.cid LEFT JOIN technicians t ON t.id=w.technician_id WHERE w.technician_id=? ORDER BY w.created_at DESC LIMIT 300",(u['technician_id'] if u else None,))]
            else:
                rows=[dict(r) for r in db.execute("SELECT w.*,c.name customer_name,t.name technician_name FROM work_orders w LEFT JOIN customers c ON c.id=w.cid LEFT JOIN technicians t ON t.id=w.technician_id ORDER BY w.created_at DESC LIMIT 300")]
        return self.send_data({'items':rows})
    if path == '/api/super/readings':
        with connect() as db:return self.send_data({'items':[dict(r) for r in db.execute('SELECT * FROM onu_readings ORDER BY created_at DESC LIMIT 100')]})
    if path == '/api/super/incidents':
        with connect() as db:return self.send_data({'items':[dict(r) for r in db.execute("SELECT * FROM incidents WHERE status<>'Selesai' ORDER BY created_at DESC LIMIT 100")]})
    if path == '/api/super/map':
        with connect() as db:
            cust=[{'lat':r['lat'],'lon':r['lon'],'label':'Pelanggan '+r['cid']} for r in db.execute('SELECT * FROM customer_locations')]
            odp=[{'lat':r['lat'],'lon':r['lon'],'label':'ODP '+r['id']} for r in db.execute('SELECT * FROM odps WHERE lat IS NOT NULL AND lon IS NOT NULL')]
        return self.send_data({'points':cust+odp})
    if path.startswith('/api/super/report.'):
        q=parse_qs(urlparse(self.path).query); start,end=super_date_filter(q); rows=super_report_rows(start,end)
        if path.endswith('.csv'):
            out=io.StringIO(); cols=list(rows[0]) if rows else ['id','cid','customer_name','type','priority','status','technician_name','description','created_at','started_at','finished_at'];w=csv.DictWriter(out,fieldnames=cols);w.writeheader();w.writerows(rows)
            return self.send_data(('\ufeff'+out.getvalue()).encode('utf-8'),content_type='text/csv; charset=utf-8')
        if path.endswith('.xlsx'):
            try: from openpyxl import Workbook
            except ImportError:return self.send_data({'error':'Modul Excel belum terpasang. Jalankan: pip install openpyxl'},500)
            wb=Workbook();ws=wb.active;ws.title='Laporan SPK';cols=list(rows[0]) if rows else ['id','cid','customer_name','type','priority','status','technician_name','description','created_at','started_at','finished_at'];ws.append(cols)
            for r in rows:ws.append([r.get(c) for c in cols])
            for col in ws.columns:
                letter=col[0].column_letter;ws.column_dimensions[letter].width=min(36,max(12,max(len(str(c.value or '')) for c in col)+2))
            b=io.BytesIO();wb.save(b);return self.send_data(b.getvalue(),content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        if path.endswith('.pdf'):
            try: from reportlab.lib.pagesizes import A4,landscape
            except ImportError:return self.send_data({'error':'Modul PDF belum terpasang. Jalankan: pip install reportlab'},500)
            from reportlab.platypus import SimpleDocTemplate,Table,TableStyle,Paragraph,Spacer
            from reportlab.lib import colors
            from reportlab.lib.styles import getSampleStyleSheet
            b=io.BytesIO();doc=SimpleDocTemplate(b,pagesize=landscape(A4));styles=getSampleStyleSheet();data=[['ID SPK','ID Pelanggan','Nama','Jenis','Prioritas','Status','Teknisi','Dibuat']]
            data += [[str(r.get(k,'') or '')[:45] for k in ('id','cid','customer_name','type','priority','status','technician_name','created_at')] for r in rows]
            story=[Paragraph('RouterManager Super - Laporan SPK',styles['Title']),Spacer(1,10),Table(data,repeatRows=1)]
            story[2].setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#20385c')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.35,colors.grey),('FONTSIZE',(0,0),(-1,-1),7),('VALIGN',(0,0),(-1,-1),'TOP')]))
            doc.build(story);return self.send_data(b.getvalue(),content_type='application/pdf')
    return None

def super_route_post(self,path):
    if path == '/api/super/customer_master':
        # Inisialisasi sesi dan payload sebelum dipakai oleh handler data utama.
        # Tanpa ini, NameError memutus koneksi dan browser hanya menampilkan "Failed to fetch".
        sess=super_user(self)
        if not sess:return self.send_data({'error':'Login Super diperlukan'},401)
        role=sess['role']; username=sess['username']
        x=super_json(self)
        if role not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat mengubah data utama'},403)
        cid=str(x.get('id') or '').strip().upper();name=str(x.get('name') or '').strip()
        if not cid or not name:raise ValueError('ID dan nama pelanggan wajib diisi')
        phone=str(x.get('phone') or '').strip();address=str(x.get('address') or '').strip();area=str(x.get('area') or '').strip()
        status=clean_status(x.get('status') or 'UNKNOWN');now=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        odc=str(x.get('odc') or '').strip().upper();odp=str(x.get('odp') or '').strip().upper();sn=str(x.get('sn') or '').strip()
        lat=num(x['lat'],'Latitude') if str(x.get('lat') or '').strip() else None
        lon=num(x['lon'],'Longitude') if str(x.get('lon') or '').strip() else None
        if (lat is None)!=(lon is None) or (lat is not None and not(-90<=lat<=90 and -180<=lon<=180)):raise ValueError('Latitude/longitude tidak valid atau belum lengkap')
        rx=num(x['rx_power'],'RX dBm') if str(x.get('rx_power') or '').strip() else None
        with connect() as db:
            db.execute("""INSERT INTO customers(id,name,phone,address,area,status,updated_at) VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name,phone=CASE WHEN excluded.phone<>'' THEN excluded.phone ELSE customers.phone END,address=CASE WHEN excluded.address<>'' THEN excluded.address ELSE customers.address END,area=CASE WHEN excluded.area<>'' THEN excluded.area ELSE customers.area END,status=excluded.status,updated_at=excluded.updated_at""",(cid,name,phone,address,area,status,now))
            if odc:
                v=db.execute('SELECT router_name,vlan_id,area FROM router_vlans WHERE odc_id=?',(odc,)).fetchone()
                router=str(v['router_name']) if v else '';vlan=int(v['vlan_id']) if v else None
                db.execute("""INSERT INTO odcs(id,name,area,router_name,vlan_id,created_at) VALUES(?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET name=CASE WHEN excluded.name<>'' THEN excluded.name ELSE odcs.name END,area=CASE WHEN excluded.area<>'' THEN excluded.area ELSE odcs.area END,router_name=CASE WHEN excluded.router_name<>'' THEN excluded.router_name ELSE odcs.router_name END,vlan_id=COALESCE(excluded.vlan_id,odcs.vlan_id)""",(odc,area,area,router,vlan,datetime.now().isoformat(timespec='seconds')))
            else:router='';vlan=None
            if odp:
                db.execute("""INSERT INTO odps(id,name,area,capacity,odc_id,router_name,created_at) VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET name=CASE WHEN excluded.name<>'' THEN excluded.name ELSE odps.name END,area=CASE WHEN excluded.area<>'' THEN excluded.area ELSE odps.area END,odc_id=CASE WHEN excluded.odc_id<>'' THEN excluded.odc_id ELSE odps.odc_id END,router_name=CASE WHEN excluded.router_name<>'' THEN excluded.router_name ELSE odps.router_name END""",(odp,odp,area,8,odc,router,datetime.now().isoformat(timespec='seconds')))
            if sn or odp:
                db.execute("""INSERT INTO onu(cid,sn,odp,redaman) VALUES(?,?,?,'') ON CONFLICT(cid) DO UPDATE SET sn=CASE WHEN excluded.sn<>'' THEN excluded.sn ELSE onu.sn END,odp=CASE WHEN excluded.odp<>'' THEN excluded.odp ELSE onu.odp END""",(cid,sn,odp))
            if lat is not None:
                db.execute('INSERT INTO customer_locations(cid,lat,lon,updated_at) VALUES(?,?,?,?) ON CONFLICT(cid) DO UPDATE SET lat=excluded.lat,lon=excluded.lon,updated_at=excluded.updated_at',(cid,lat,lon,now))
            if rx is not None:
                db.execute('INSERT INTO onu_readings(cid,sn,odp,rx_power,source,created_at) VALUES(?,?,?,?,?,?)',(cid,sn,odp,rx,'master',now))
                db.execute("""INSERT INTO onu(cid,sn,odp,redaman) VALUES(?,?,?,?) ON CONFLICT(cid) DO UPDATE SET sn=CASE WHEN excluded.sn<>'' THEN excluded.sn ELSE onu.sn END,odp=CASE WHEN excluded.odp<>'' THEN excluded.odp ELSE onu.odp END,redaman=excluded.redaman""",(cid,sn,odp,str(rx)))
            super_audit(db,username,'UPSERT_CUSTOMER_MASTER',cid+' | '+odc+' | '+odp)
        return self.send_data({'ok':True,'id':cid,'router':router,'vlan_id':vlan,'synced':['customers','onu','odps','odcs','customer_locations','onu_readings']})
    if path == '/api/super/erpro_preview':
        sess=super_user(self)
        if not sess:return self.send_data({'error':'Login Super diperlukan'},401)
        if sess['role'] not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat mengimpor SPK'},403)
        x=super_json(self); raw=str(x.get('text') or '').strip()
        if not raw:raise ValueError('Teks clipboard kosong')
        if len(raw)>100000:raise ValueError('Teks SPK terlalu panjang')
        def pick(patterns):
            for pat in patterns:
                m=re.search(pat,raw,re.I|re.M)
                if m:return m.group(1).strip(' \t:;-')
            return ''
        rec={
          'spk_no':pick([r'(?:no\.?\s*spk|nomor\s*spk|spk)\s*[:#-]\s*([^\r\n]+)',r'\b((?:SPK|WO)[-/A-Z0-9]{4,})\b']),
          'customer_id':pick([r'(?:id\s*pelanggan|no\.?\s*pelanggan|customer\s*id|cid)\s*[:#-]\s*([^\r\n]+)',r'\b(BM\s?\d{4,})\b']),
          'customer_name':pick([r'(?:nama\s*pelanggan|nama|customer)\s*[:#-]\s*([^\r\n]+)']),
          'phone':pick([r'(?:no\.?\s*(?:hp|telp|telepon)|whatsapp)\s*[:#-]\s*([^\r\n]+)']),
          'address':pick([r'(?:alamat|address|lokasi)\s*[:#-]\s*([^\r\n]+)']),
          'odc':pick([r'odc\s*[:#-]\s*([^\r\n]+)']), 'odc_port':pick([r'(?:port\s*odc|odc\s*port)\s*[:#-]\s*([^\r\n]+)']),
          'odp':pick([r'odp\s*[:#-]\s*([^\r\n]+)']), 'odp_port':pick([r'(?:port\s*odp|odp\s*port)\s*[:#-]\s*([^\r\n]+)']),
          'onu_model':pick([r'(?:model\s*onu|onu)\s*[:#-]\s*([^\r\n]+)']), 'onu_sn':pick([r'(?:serial(?:\s*number)?|sn\s*onu|sn)\s*[:#-]\s*([^\r\n]+)']),
          'onu_mac':pick([r'(?:mac(?:\s*address)?)\s*[:#-]\s*([^\r\n]+)']),
          'pppoe_username':pick([r'(?:username\s*pppoe|pppoe\s*username|user\s*pppoe|username)\s*[:#-]\s*([^\r\n]+)']),
          'pppoe_password':pick([r'(?:password\s*pppoe|pppoe\s*password|pass\s*pppoe)\s*[:#-]\s*([^\r\n]+)']),
          'technician':pick([r'(?:teknisi|petugas|assigned\s*to)\s*[:#-]\s*([^\r\n]+)']),
          'status':pick([r'(?:status\s*spk|status\s*pengerjaan|status)\s*[:#-]\s*([^\r\n]+)']), 'raw_text':raw}
        auto_odc,auto_odp=infer_network_codes(raw)
        rec['odc']=rec['odc'] or auto_odc; rec['odp']=rec['odp'] or auto_odp
        rec['pppoe_password']=pick([r'(?:password\s*pppoe|pppoe\s*password|password)\s*[:#-]\s*([^\r\n]+)'])
        if rec['pppoe_password'].upper() in ('-','NULL','N/A'):rec['pppoe_password']=''
        if not rec['spk_no'] and not rec['customer_id'] and not rec['customer_name']:
            raise ValueError('Nomor SPK, ID pelanggan, dan nama belum terbaca. Format teks ERPRO belum dikenali; kirim contoh teks tanpa data rahasia untuk penyesuaian parser.')
        return self.send_data({'record':rec})
    if path == '/api/super/erpro_save':
        sess=super_user(self)
        if not sess:return self.send_data({'error':'Login Super diperlukan'},401)
        if sess['role'] not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat menyimpan SPK'},403)
        x=super_json(self);r=x.get('record') or {};spk=str(r.get('spk_no') or '').strip();cid=str(r.get('customer_id') or '').strip().replace(' ','').upper()
        if not cid:raise ValueError('ID pelanggan wajib ada agar semua modul dapat dihubungkan')
        if not spk:spk='ERPRO-'+cid+'-'+datetime.now().strftime('%Y%m%d%H%M%S')
        now=datetime.now().isoformat(timespec='seconds');raw=str(r.get('raw_text') or '')
        odc=str(r.get('odc') or '').strip().upper();odp=str(r.get('odp') or '').strip().upper()
        if not odc or not odp:
            io,ip=infer_network_codes(raw);odc=odc or io;odp=odp or ip
        with connect() as db:
            mapping=db.execute('SELECT router_name,vlan_id,area FROM router_vlans WHERE odc_id=?',(odc,)).fetchone() if odc else None
            router=mapping['router_name'] if mapping else '';vlan=int(mapping['vlan_id']) if mapping else None
            secret=credential_encrypt(r.get('pppoe_password') or '')
            cols=('customer_id','customer_name','phone','address','odc','odc_port','odp','odp_port','onu_model','onu_sn','onu_mac','pppoe_username','pppoe_password','technician','status','raw_text','vlan_id','router_name')
            vals=[cid,str(r.get('customer_name') or '').strip(),str(r.get('phone') or '').strip(),str(r.get('address') or '').strip(),odc,str(r.get('odc_port') or '').strip(),odp,str(r.get('odp_port') or '').strip(),str(r.get('onu_model') or '').strip(),str(r.get('onu_sn') or '').strip(),str(r.get('onu_mac') or '').strip(),str(r.get('pppoe_username') or '').strip(),secret,str(r.get('technician') or '').strip(),str(r.get('status') or '').strip(),re.sub(r'(?im)^\s*(?:password\s*pppoe|pppoe\s*password|password)\s*[:#-].*$', 'Password: [TERSIMPAN TERENKRIPSI]', raw),vlan,router]
            old=db.execute('SELECT id FROM erpro_spk WHERE spk_no=?',(spk,)).fetchone()
            if old:db.execute('UPDATE erpro_spk SET '+','.join(k+'=?' for k in cols)+',updated_at=? WHERE id=?',(*vals,now,old['id']));rid=old['id'];dup=True
            else:db.execute('INSERT INTO erpro_spk(spk_no,'+','.join(cols)+',created_at,updated_at) VALUES('+','.join('?' for _ in range(len(cols)+3))+')',(spk,*vals,now,now));rid=db.execute('SELECT last_insert_rowid()').fetchone()[0];dup=False
            detail='\n'.join(['Nomor SPK: '+spk,'ODC: '+odc,'ODP: '+odp,'VLAN: '+str(vlan or 'Belum dipetakan'),'Router: '+str(router or 'Belum dipetakan'),'Teknisi: '+str(r.get('technician') or '-'),'Status: '+str(r.get('status') or '-')])
            db.execute("INSERT INTO customers(id,name,phone,address,area,status,note,updated_at,detail) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN excluded.name<>'' THEN excluded.name ELSE customers.name END,phone=CASE WHEN excluded.phone<>'' THEN excluded.phone ELSE customers.phone END,address=CASE WHEN excluded.address<>'' THEN excluded.address ELSE customers.address END,note=excluded.note,updated_at=excluded.updated_at,detail=excluded.detail",(cid,str(r.get('customer_name') or ''),str(r.get('phone') or ''),str(r.get('address') or ''),str(mapping['area'] if mapping else ''),'UNKNOWN','SPK '+spk,now,detail))
            if odc:db.execute("INSERT INTO odcs(id,name,area,router_name,vlan_id,created_at) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET router_name=CASE WHEN excluded.router_name<>'' THEN excluded.router_name ELSE odcs.router_name END,vlan_id=COALESCE(odcs.vlan_id,excluded.vlan_id)",(odc,str(mapping['area'] if mapping else ''),str(mapping['area'] if mapping else ''),router,vlan,now))
            if odp:
                db.execute("INSERT INTO odps(id,name,area,capacity,odc_id,router_name,created_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET odc_id=CASE WHEN excluded.odc_id<>'' THEN excluded.odc_id ELSE odps.odc_id END,router_name=CASE WHEN excluded.router_name<>'' THEN excluded.router_name ELSE odps.router_name END",(odp,odp,str(mapping['area'] if mapping else ''),8,odc,router,now))
                db.execute("INSERT INTO onu(cid,sn,odp,redaman) VALUES(?,?,?,?) ON CONFLICT(cid) DO UPDATE SET sn=CASE WHEN excluded.sn<>'' THEN excluded.sn ELSE onu.sn END,odp=CASE WHEN excluded.odp<>'' THEN excluded.odp ELSE onu.odp END",(cid,str(r.get('onu_sn') or ''),odp,''))
            tech_name=str(r.get('technician') or '').strip();tech=db.execute('SELECT id FROM technicians WHERE lower(name)=lower(?) AND active=1 LIMIT 1',(tech_name,)).fetchone() if tech_name else None
            tech_id=tech['id'] if tech else None
            db.execute("INSERT INTO work_orders(id,cid,type,priority,status,technician_id,description,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET cid=excluded.cid,technician_id=COALESCE(excluded.technician_id,work_orders.technician_id),description=excluded.description,updated_at=excluded.updated_at",(spk,cid,'Gangguan','Normal','Menunggu',tech_id,detail,now,now))
            super_audit(db,sess['username'],'ERPRO_IMPORT_SYNC',spk+' | '+cid+' | '+odc+' | '+odp+' | VLAN '+str(vlan or '-'))
        return self.send_data({'ok':True,'id':rid,'spk_no':spk,'customer_id':cid,'odc':odc,'odp':odp,'router':router,'vlan_id':vlan,'duplicate':dup,'synced':True})
    if path == '/api/super/ocr_preview':
        sess=super_user(self)
        if not sess:return self.send_data({'error':'Login Super diperlukan'},401)
        length = self.headers.get('Content-Length')
        if not length:
            raise ValueError('Ukuran upload gambar tidak diterima oleh server')
        try:
            size = int(length)
        except (TypeError, ValueError):
            raise ValueError('Ukuran upload gambar tidak valid')
        if size <= 0:
            raise ValueError('File gambar kosong')
        if size > 5_000_000:
            raise ValueError('Gambar melebihi batas 5 MB')
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError('Upload gambar tidak lengkap')
        width,words=ocr_lines(raw)
        full=to_rows(width,words)
        raw_text='\n'.join(join(ws) for _,ws in full)
        records=[]
        warning=''
        try:
            if any('Data Pelanggan' in join(ws) for _,ws in full):
                records=[parse_detail(width,full)]
            else:
                rows=to_rows(width,[w for w in words if w[1]>width*0.12])
                records=parse_spk(width,[(y,' '.join(t for _,t in ws)) for y,ws in rows])
        except ValueError as e:
            warning=str(e)
        if not records and not warning:
            warning='Data SPK belum terbaca. Periksa teks mentah lalu isi data secara manual.'
        return self.send_data({'records':records,'count':len(records),'raw_text':raw_text[:20000],'warning':warning,'word_count':len(words)})
    if path == '/api/super/setup':
        return super_create_first_admin(self)
    x=super_json(self)
    if path == '/api/super/login':
        username=str(x.get('username','')).strip();password=str(x.get('password',''))
        with connect() as db: row=db.execute('SELECT * FROM super_users WHERE username=? AND active=1',(username,)).fetchone()
        if not row or not hmac.compare_digest(super_hash(password,bytes.fromhex(row['salt'])),row['password_hash']):return self.send_data({'error':'Username atau password salah'},401)
        token=secrets.token_urlsafe(32)
        with SUPER_LOCK:SUPER_SESSIONS[token]={'username':username,'role':row['role'],'expires':time.time()+12*3600}
        with connect() as db:super_audit(db,username,'LOGIN','Login berhasil')
        return self.send_data({'token':token,'role':row['role'],'expires_in':43200})
    sess=super_user(self)
    if not sess:return self.send_data({'error':'Login Super diperlukan'},401)
    role=sess['role']; username=sess['username']
    if path == '/api/super/ocr_save':
        if role not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat menyimpan hasil OCR'},403)
        records=x.get('records')
        if not isinstance(records,list) or not records:raise ValueError('Tidak ada hasil OCR untuk disimpan')
        if len(records)>50:raise ValueError('Maksimal 50 data SPK dalam satu penyimpanan')
        saved=0
        skipped=[]
        results=[]
        seen=set()
        for no,rec in enumerate(records,1):
            if not isinstance(rec,dict):
                skipped.append({'no':no,'reason':'format data tidak valid'})
                continue
            clean={'id':'','name':'','phone':'','address':'','area':'','note':'','detail':'','status':None,'odc':'','odp':'','onu_raw':'','updated_at':''}
            for k in ('id','name','phone','address','area','note','detail','odc','odp','onu_raw','updated_at'):
                clean[k]=str(rec.get(k) or '').strip()
            clean['status']=str(rec.get('status') or '').strip() or None
            cid=clean['id']
            name=clean['name']
            if not cid or not name:
                skipped.append({'no':no,'reason':'ID pelanggan/SPK atau nama kosong'})
                continue
            key=(cid,name.upper())
            if key in seen:
                skipped.append({'no':no,'reason':'duplikat dalam daftar ini'})
                continue
            seen.add(key)
            is_detail='detail' in rec
            try:
                with connect() as db:
                    existed=db.execute('SELECT 1 FROM customers WHERE id=?',(cid,)).fetchone() is not None
                if is_detail:
                    with connect() as db:
                        existed=db.execute(
                            'SELECT 1 FROM customers WHERE id=?',
                            (cid,)).fetchone() is not None
                    save_detail(clean)
                    action='diperbarui' if existed else 'baru'
                else:
                    action=save_spk_to_erpro(clean)
                saved+=1
                results.append({'no':no,
                    'id':clean.get('spk_no') or clean['id'],
                    'name':clean['name'],'action':action})
            except Exception as e:
                skipped.append({'no':no,'reason':'gagal disimpan: '+str(e)[:160]})
        with connect() as db:
            super_audit(db,username,'OCR_SAVE',str(saved)+' record')
        return self.send_data({'ok':saved>0,'saved':saved,'results':results,'skipped':skipped})
    if path == '/api/super/technicians':
        if role!='admin':return self.send_data({'error':'Hanya admin yang dapat menambah teknisi'},403)
        name=str(x.get('name','')).strip()
        if not name:raise ValueError('Nama teknisi wajib diisi')
        with connect() as db:
            cur=db.execute('INSERT INTO technicians(name,phone,created_at) VALUES(?,?,?)',(name,str(x.get('phone','')).strip(),datetime.now().isoformat(timespec='seconds')));super_audit(db,username,'ADD_TECHNICIAN',name)
        return self.send_data({'ok':True,'id':cur.lastrowid})
    if path == '/api/super/users':
        if role!='admin':return self.send_data({'error':'Hanya admin yang dapat membuat akun'},403)
        un=str(x.get('username','')).strip();pw=str(x.get('password',''));r=str(x.get('role','technician'))
        if not re.fullmatch(r'[A-Za-z0-9_.-]{3,32}',un):raise ValueError('Username 3-32 karakter: huruf, angka, titik, _ atau -')
        if len(pw)<8:raise ValueError('Password minimal 8 karakter')
        if r not in ('admin','supervisor','technician'):raise ValueError('Role tidak valid')
        salt=os.urandom(16)
        with connect() as db:db.execute('INSERT INTO super_users(username,salt,password_hash,role,technician_id,created_at) VALUES(?,?,?,?,?,?)',(un,salt.hex(),super_hash(pw,salt),r,x.get('technician_id'),datetime.now().isoformat(timespec='seconds')));super_audit(db,username,'CREATE_USER',un)
        return self.send_data({'ok':True})
    if path == '/api/super/vlans':
        if role not in ('admin','supervisor'):return self.send_data({'error':'Akses ditolak'},403)
        oid=str(x.get('odc_id','')).strip().upper();router=str(x.get('router_name','')).strip();vlan=num(x.get('vlan_id') or 0,'VLAN',int);area=str(x.get('area','')).strip()
        if not re.fullmatch(r'BTM\d{3}',oid):raise ValueError('Kode ODC harus format BTM###')
        if not router or not 1<=vlan<=4094:raise ValueError('Router dan VLAN 1-4094 wajib diisi')
        with connect() as db:
            db.execute('INSERT INTO router_vlans(odc_id,router_name,vlan_id,area,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(odc_id) DO UPDATE SET router_name=excluded.router_name,vlan_id=excluded.vlan_id,area=excluded.area,updated_at=excluded.updated_at',(oid,router,vlan,area,datetime.now().isoformat(timespec='seconds')))
            db.execute('INSERT INTO odcs(id,name,area,router_name,vlan_id,created_at) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,area=excluded.area,router_name=excluded.router_name,vlan_id=excluded.vlan_id',(oid,area,area,router,vlan,datetime.now().isoformat(timespec='seconds')))
            super_audit(db,username,'UPSERT_VLAN',oid+' VLAN '+str(vlan))
        return self.send_data({'ok':True})
    if path == '/api/super/odcs':
        if role not in ('admin','supervisor'):return self.send_data({'error':'Akses ditolak'},403)
        oid=str(x.get('id','')).strip().upper();name=str(x.get('name','')).strip();area=str(x.get('area','')).strip()
        if not oid:raise ValueError('Kode ODC wajib diisi')
        lat=num(x['lat'],'Latitude') if str(x.get('lat','')).strip() else None;lon=num(x['lon'],'Longitude') if str(x.get('lon','')).strip() else None
        if (lat is None)!=(lon is None) or (lat is not None and not(-90<=lat<=90 and -180<=lon<=180)):raise ValueError('Koordinat tidak valid')
        with connect() as db:db.execute('INSERT INTO odcs(id,name,area,lat,lon,created_at) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,area=excluded.area,lat=excluded.lat,lon=excluded.lon',(oid,name,area,lat,lon,datetime.now().isoformat(timespec='seconds')));super_audit(db,username,'UPSERT_ODC',oid)
        return self.send_data({'ok':True})
    if path == '/api/super/odps':
        if role not in ('admin','supervisor'):return self.send_data({'error':'Akses ditolak'},403)
        oid=str(x.get('id','')).strip().upper();name=str(x.get('name','')).strip();area=str(x.get('area','')).strip();cap=num(x.get('capacity') or 8,'Kapasitas',int)
        if not oid:raise ValueError('Kode ODP wajib diisi')
        if not 1<=cap<=512:raise ValueError('Kapasitas ODP harus 1-512')
        lat=num(x['lat'],'Latitude') if str(x.get('lat','')).strip() else None;lon=num(x['lon'],'Longitude') if str(x.get('lon','')).strip() else None
        if (lat is None)!=(lon is None) or (lat is not None and not(-90<=lat<=90 and -180<=lon<=180)):raise ValueError('Koordinat tidak valid')
        with connect() as db:db.execute('INSERT INTO odps(id,name,area,capacity,lat,lon,created_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,area=excluded.area,capacity=excluded.capacity,lat=excluded.lat,lon=excluded.lon',(oid,name,area,cap,lat,lon,datetime.now().isoformat(timespec='seconds')));super_audit(db,username,'UPSERT_ODP',oid)
        return self.send_data({'ok':True})
    if path == '/api/super/location':
        cid=str(x.get('cid','')).strip();lat=num(x.get('lat'),'Latitude');lon=num(x.get('lon'),'Longitude')
        if not(-90<=lat<=90 and -180<=lon<=180):raise ValueError('Koordinat tidak valid')
        with connect() as db:
            if not db.execute('SELECT 1 FROM customers WHERE id=?',(cid,)).fetchone():raise ValueError('ID pelanggan tidak ditemukan')
            db.execute('INSERT INTO customer_locations(cid,lat,lon,updated_at) VALUES(?,?,?,?) ON CONFLICT(cid) DO UPDATE SET lat=excluded.lat,lon=excluded.lon,updated_at=excluded.updated_at',(cid,lat,lon,datetime.now().isoformat(timespec='seconds')));super_audit(db,username,'SET_LOCATION',cid)
        return self.send_data({'ok':True})
    if path == '/api/super/readings':
        cid=str(x.get('cid','')).strip();rx=num(x.get('rx_power'),'RX dBm');tx=num(x['tx_power'],'TX dBm') if str(x.get('tx_power','')).strip() else None
        if not cid:raise ValueError('ID pelanggan wajib diisi')
        with connect() as db:
            if not db.execute('SELECT 1 FROM customers WHERE id=?',(cid,)).fetchone():raise ValueError('Pelanggan tidak ditemukan')
            db.execute('INSERT INTO onu_readings(cid,sn,odp,rx_power,tx_power,source,created_at) VALUES(?,?,?,?,?,?,?)',(cid,str(x.get('sn','')),str(x.get('odp','')),rx,tx,str(x.get('source','manual')),datetime.now().isoformat(timespec='seconds')))
            db.execute('INSERT INTO onu(cid,sn,odp,redaman) VALUES(?,?,?,?) ON CONFLICT(cid) DO UPDATE SET sn=COALESCE(NULLIF(excluded.sn,''),onu.sn),odp=COALESCE(NULLIF(excluded.odp,''),onu.odp),redaman=excluded.redaman',(cid,str(x.get('sn','')),str(x.get('odp','')),str(rx)));super_audit(db,username,'ADD_READING',cid+' RX='+str(rx))
        return self.send_data({'ok':True})
    if path == '/api/super/workorders':
        if role not in ('admin','supervisor'):return self.send_data({'error':'Hanya admin/supervisor yang dapat membuat SPK'},403)
        cid=str(x.get('cid','')).strip()
        if not cid:raise ValueError('ID pelanggan wajib diisi')
        with connect() as db:
            if not db.execute('SELECT 1 FROM customers WHERE id=?',(cid,)).fetchone():raise ValueError('Pelanggan tidak ditemukan')
            wid='RM-'+datetime.now().strftime('%y%m%d')+'-'+secrets.token_hex(3).upper();now=datetime.now().isoformat(timespec='seconds')
            db.execute('INSERT INTO work_orders(id,cid,type,priority,status,technician_id,description,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(wid,cid,str(x.get('type','Gangguan')),str(x.get('priority','Normal')), 'Menunggu',x.get('technician_id'),str(x.get('description','')),now,now));super_audit(db,username,'CREATE_WORKORDER',wid)
        return self.send_data({'ok':True,'id':wid})
    if path == '/api/super/workorder_done':
        wid=str(x.get('id',''));now=datetime.now().isoformat(timespec='seconds')
        with connect() as db:
            row=db.execute('SELECT * FROM work_orders WHERE id=?',(wid,)).fetchone()
            if not row:raise ValueError('SPK tidak ditemukan')
            if role=='technician':
                user=db.execute('SELECT technician_id FROM super_users WHERE username=?',(username,)).fetchone()
                if not user or user['technician_id']!=row['technician_id']:return self.send_data({'error':'Bukan tugas akun ini'},403)
            db.execute("UPDATE work_orders SET status='Selesai',finished_at=?,updated_at=? WHERE id=?",(now,now,wid));super_audit(db,username,'CLOSE_WORKORDER',wid)
        return self.send_data({'ok':True})
    if path == '/api/super/incident_scan':
        if role not in ('admin','supervisor'):return self.send_data({'error':'Akses ditolak'},403)
        with connect() as db:
            # Cari pelanggan LOS/OFFLINE per ODP yang berubah dalam 60 menit terakhir.
            groups=db.execute("""SELECT o.odp,COUNT(DISTINCT c.id) n,GROUP_CONCAT(DISTINCT c.id) ids FROM customers c JOIN onu o ON o.cid=c.id WHERE c.status IN ('LOS MERAH','OFFLINE') AND c.updated_at>=datetime('now','localtime','-60 minutes') AND o.odp<>'' GROUP BY o.odp HAVING COUNT(DISTINCT c.id)>=3""").fetchall()
            for g in groups:
                active=db.execute("SELECT id FROM incidents WHERE odp_id=? AND status<>'Selesai'",(g['odp'],)).fetchone()
                if not active:
                    iid='INC-'+datetime.now().strftime('%y%m%d%H%M%S')+'-'+secrets.token_hex(2).upper();now=datetime.now().isoformat(timespec='seconds')
                    db.execute('INSERT INTO incidents(id,odp_id,status,summary,affected_count,created_at) VALUES(?,?,?,?,?,?)',(iid,g['odp'],'Terindikasi','≥3 pelanggan LOS/OFFLINE dalam 60 menit',g['n'],now))
                    for cid in (g['ids'] or '').split(','):db.execute('INSERT OR IGNORE INTO incident_customers VALUES(?,?)',(iid,cid))
                    super_audit(db,username,'DETECT_INCIDENT',iid)
            items=[dict(r) for r in db.execute("SELECT * FROM incidents WHERE status<>'Selesai' ORDER BY created_at DESC")]
        return self.send_data({'items':items})
    return None

def super_handler_get(self):
    path=urlparse(self.path).path
    if path.startswith('/api/super/'):
        try:
            result=super_route_get(self,path)
            if result is not None:return result
        except (ValueError,sqlite3.Error) as e:return self.send_data({'error':str(e)},400)
    return ORIGINAL_GET(self)

def super_handler_post(self):
    path=urlparse(self.path).path
    if path.startswith('/api/super/'):
        try:
            result=super_route_post(self,path)
            if result is not None:return result
        except sqlite3.IntegrityError as e:return self.send_data({'error':'Data duplikat atau relasi tidak valid: '+str(e)},409)
        except (ValueError,TypeError,KeyError,sqlite3.Error) as e:return self.send_data({'error':str(e)},400)
        except Exception as e:
            import traceback
            traceback.print_exc()
            return self.send_data({'error':'Kesalahan internal server: '+type(e).__name__},500)
    return ORIGINAL_POST(self)

ORIGINAL_ALLOWED=Handler.allowed
def super_allowed(self,path):
    if path.startswith('/api/super/') and self.headers.get('Host') in ALLOWED_HOSTS and self.headers.get('X-RouterManager') == '1':
        if path == '/api/super/login' and self.command == 'POST':
            return True
        if path == '/api/super/setup_status' and self.command == 'GET':
            return True
        if path == '/api/super/setup' and self.command == 'POST':
            return True
        if super_user(self):
            return True
        self.send_data({'error':'Login Super diperlukan'},401)
        return False
    return ORIGINAL_ALLOWED(self,path)
Handler.allowed=super_allowed

ORIGINAL_GET=Handler.do_GET
ORIGINAL_POST=Handler.do_POST
Handler.do_GET=super_handler_get
Handler.do_POST=super_handler_post
ORIGINAL_MAIN=main

def cli_banner():
    print('\033[96m╔══════════════════════════════════════════════╗')
    print('║                 VRUZYPRO                      ║')
    print('║       FIELD OPS  •  ODP  •  ONU  •  SPK       ║')
    print('╚══════════════════════════════════════════════╝\033[0m')

def cli_stats():
    with connect() as db:
        for label, sql in [('Pelanggan','SELECT COUNT(*) FROM customers'),('Gangguan',"SELECT COUNT(*) FROM customers WHERE status IN ('LOS MERAH','OFFLINE','NO INTERNET')"),('Teknisi','SELECT COUNT(*) FROM technicians WHERE active=1'),('ODP','SELECT COUNT(*) FROM odps'),('SPK aktif',"SELECT COUNT(*) FROM work_orders WHERE status NOT IN ('Selesai','Dibatalkan')"),('Insiden aktif',"SELECT COUNT(*) FROM incidents WHERE status<>'Selesai'")]:
            print(f'  {label:<16} : {db.execute(sql).fetchone()[0]}')

def cli_backup():
    target=os.path.join(os.path.dirname(DB), 'router_manager_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.db')
    with connect() as src, sqlite3.connect(target) as dst: src.backup(dst)
    print('Backup tersimpan:',target)

def cli_menu():
    while True:
        cli_banner()
        print('  [1] Jalankan dashboard GUI')
        print('  [2] Ringkasan operasional')
        print('  [3] Backup database')
        print('  [4] Cek integritas database')
        print('  [5] Keluar')
        choice=input('\n  Pilih menu [1-5]: ').strip()
        if choice=='1': ORIGINAL_MAIN(); return
        if choice=='2': cli_stats()
        elif choice=='3': cli_backup()
        elif choice=='4':
            with connect() as db: print('  SQLite integrity:',db.execute('PRAGMA integrity_check').fetchone()[0])
        elif choice=='5': return
        else: print('Pilihan tidak dikenal.')
        input('\n  Tekan Enter untuk kembali...')

def check_termux_deps():
    if os.environ.get('VRUZY_ANDROID') == '1':
        return
    """Cek dependensi yang sering hilang di Termux dan tampilkan saran singkat."""
    tips = []
    if not shutil.which('ping'):
        tips.append('ping tidak ditemukan → pkg install iputils')
    if not shutil.which('tesseract'):
        tips.append('OCR SPK butuh tesseract → pkg install tesseract')
    speed_ok = False
    try:
        import importlib.util
        speed_ok = bool(importlib.util.find_spec('speedtest'))
    except Exception:
        pass
    if not speed_ok and not shutil.which('speedtest-cli') and not shutil.which('speedtest'):
        tips.append('Speedtest belum terpasang → pip install speedtest-cli')
    try:
        import cryptography  # noqa: F401
    except ImportError:
        tips.append('Enkripsi PPPoE butuh cryptography → pip install cryptography')
    if not shutil.which('termux-wifi-connectioninfo') or not shutil.which('termux-wifi-scaninfo'):
        tips.append('Info/pindai Wi-Fi butuh Termux:API → pkg install termux-api + pasang aplikasi Termux:API dari sumber yang sama dengan Termux')
    if not shutil.which('termux-clipboard-get'):
        tips.append('Ambil clipboard ERPRO butuh Termux:API → pastikan aplikasi Termux:API terpasang dan izinnya aktif')
    try:
        import xlsxwriter  # noqa: F401
    except ImportError:
        tips.append('Ekspor Excel opsional → pip install XlsxWriter')
    try:
        import reportlab  # noqa: F401
    except ImportError:
        tips.append('Ekspor PDF opsional → pip install reportlab')
    if tips:
        print('\n[Perhatian Termux]')
        for t in tips:
            print('  •', t)
        print()


def main():
    super_init()
    check_termux_deps()
    if '--cli' in sys.argv or '-c' in sys.argv:
        cli_menu()
    else:
        print('VruzyPro | Database migration v2 | PIN: NONAKTIF')
        print('CLI: python RouterManager_Ultimate_NETWORK_ANALYZER.py --cli')
        ORIGINAL_MAIN()

if __name__ == '__main__':
    main()
