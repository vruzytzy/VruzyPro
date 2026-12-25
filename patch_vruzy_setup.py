from pathlib import Path
from datetime import datetime
import shutil

p = Path("app/src/main/python/VruzyPro.py")
s = p.read_text(encoding="utf-8")

changes = []

def replace_once(old, new, label):
    global s
    count = s.count(old)
    if count != 1:
        raise SystemExit(f"GAGAL: {label} ditemukan {count} kali. File tidak diubah.")
    s = s.replace(old, new, 1)
    changes.append(label)

replace_once(
    "    if count == 0:\n        print('\\n=== SETUP AKUN SUPER ADMIN ===')",
    "    if count == 0 and os.environ.get('VRUZY_ANDROID') != '1':\n        print('\\n=== SETUP AKUN SUPER ADMIN ===')",
    "Lewati input terminal pada Android"
)

replace_once(
    '<div id="suLogin" class="pane"><h3>Autentikasi operator</h3><input id="suUser" placeholder="Username" autocomplete="username"><input id="suPass" type="password" placeholder="Password" autocomplete="current-password"><button id="suLoginBtn">Login</button><p id="suLoginMsg" class="s"></p></div>',
    '<div id="suLogin" class="pane"><h3>Autentikasi operator</h3><input id="suUser" placeholder="Username" autocomplete="username"><input id="suPass" type="password" placeholder="Password" autocomplete="current-password"><button id="suLoginBtn">Login</button><p id="suLoginMsg" class="s"></p><hr><h3>Setup Super Admin pertama</h3><p class="s">Hanya bisa digunakan jika belum ada akun Super Admin.</p><input id="suSetupUser" placeholder="Username admin baru"><input id="suSetupPass" type="password" placeholder="Password minimal 8 karakter"><input id="suSetupConfirm" type="password" placeholder="Ulangi password"><button id="suSetupBtn">Buat akun Super Admin</button><p id="suSetupMsg" class="s"></p></div>',
    "Form setup admin"
)

login_js = "$('suLoginBtn').onclick=suRun(async()=>{let d=await suApi('login',{username:$('suUser').value,password:$('suPass').value});suToken=d.token;suRole=d.role;sessionStorage.setItem('suToken',suToken);sessionStorage.setItem('suRole',suRole);$('suLoginMsg').textContent='Login berhasil · '+d.role;suAuth();await suRefresh()});"

replace_once(
    login_js,
    login_js + """
$('suSetupBtn').onclick=suRun(async()=>{
let username=$('suSetupUser').value.trim();
let password=$('suSetupPass').value;
let confirmPassword=$('suSetupConfirm').value;
if(password!==confirmPassword)throw Error('Konfirmasi password tidak sama');
let r=await fetch('/api/super/setup',{method:'POST',headers:{'Content-Type':'application/json','X-RouterManager':'1'},body:JSON.stringify({username,password,confirm_password:confirmPassword})});
let d=await r.json();
if(!r.ok||d.error)throw Error(d.error||'Setup gagal');
$('suSetupMsg').textContent='Akun berhasil dibuat. Silakan login.';
$('suUser').value=username;
$('suPass').value='';
$('suSetupPass').value='';
$('suSetupConfirm').value='';
});
""",
    "Tombol setup admin"
)

replace_once(
    "    if path == '/api/super/login':\n",
    """    if path == '/api/super/setup':
        username=str(x.get('username','')).strip()
        password=str(x.get('password',''))
        confirm=str(x.get('confirm_password',''))
        if not re.fullmatch(r'[A-Za-z0-9_.-]{3,32}',username):
            raise ValueError('Username 3-32 karakter: huruf, angka, titik, _ atau -')
        if len(password)<8:
            raise ValueError('Password minimal 8 karakter')
        if password != confirm:
            raise ValueError('Konfirmasi password tidak sama')
        with connect() as db:
            count=db.execute('SELECT COUNT(*) FROM super_users').fetchone()[0]
            if count:
                return self.send_data({'error':'Setup ditutup karena akun Super Admin sudah ada'},409)
            salt=os.urandom(16)
            db.execute('INSERT INTO super_users(username,salt,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                       (username,salt.hex(),super_hash(password,salt),'admin',datetime.now().isoformat(timespec='seconds')))
            super_audit(db,username,'INITIAL_SETUP','Akun Super Admin pertama dibuat')
        return self.send_data({'ok':True,'message':'Akun Super Admin berhasil dibuat'})
    if path == '/api/super/login':
""",
    "API setup admin"
)

replace_once(
    "        if path == '/api/super/login' and self.command == 'POST':",
    "        if path in ('/api/super/login','/api/super/setup') and self.command == 'POST':",
    "Izin endpoint setup"
)

backup = p.with_name(p.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
shutil.copy2(p, backup)
p.write_text(s, encoding="utf-8")

# Sinkronkan salinan utama agar kedua file tetap sama.
root = Path("VruzyPro.py")
if root.exists():
    root_backup = root.with_name(root.name + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(root, root_backup)
    shutil.copy2(p, root)

print("PATCH BERHASIL")
print("Backup APK :", backup)
print("Perubahan  :")
for item in changes:
    print("-", item)
print("Salinan root VruzyPro.py ikut disinkronkan jika tersedia.")
