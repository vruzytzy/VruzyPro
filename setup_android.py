import os, shutil

def w(path, text):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)

w('settings.gradle.kts', '''
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "VruzyPro"
include(":app")
''')
w('build.gradle.kts', '''
plugins {
    id("com.android.application") version "8.2.2" apply false
    id("com.chaquo.python") version "15.0.1" apply false
}
''')
w('gradle.properties', 'org.gradle.jvmargs=-Xmx3g\n')
w('app/build.gradle.kts', '''
plugins { id("com.android.application"); id("com.chaquo.python") }
android {
    namespace = "com.vruzy.pro"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.vruzy.pro"
        minSdk = 29
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }
}
chaquopy {
    defaultConfig {
        version = "3.11"
        pip { install("-r", "../requirements.txt") }
    }
}
''')
w('app/src/main/AndroidManifest.xml', '''<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <uses-permission android:name="android.permission.INTERNET"/>
  <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE"/>
  <application android:label="VruzyPro" android:usesCleartextTraffic="true" android:allowBackup="false"
      android:theme="@android:style/Theme.DeviceDefault.Light.NoActionBar">
    <activity android:name=".MainActivity" android:exported="true"
        android:configChanges="orientation|screenSize|keyboardHidden">
      <intent-filter>
        <action android:name="android.intent.action.MAIN"/>
        <category android:name="android.intent.category.LAUNCHER"/>
      </intent-filter>
    </activity>
  </application>
</manifest>
''')
w('app/src/main/python/launcher.py', '''
import builtins, getpass, os, sqlite3, threading
import VruzyPro as V
url = None

def setup(folder):
    V.DB = os.path.join(folder, 'router_manager.db')
    V.PHOTO_DIR = os.path.join(folder, 'foto')
    V.NOTIF_SEEN = V.DB + '.notif'
    V.NOTIF_LOG = os.path.join(folder, 'spk_notif.log')
    V.Handler.open_url = staticmethod(lambda u: None)

def needs_admin():
    try:
        with V.connect() as db:
            return db.execute('SELECT COUNT(*) FROM super_users').fetchone()[0] == 0
    except sqlite3.OperationalError:
        return True

def start(password):
    global url
    if url:
        return url
    builtins.input = lambda *a: 'admin'
    getpass.getpass = lambda *a: password
    V.super_init()
    server = V.ThreadingHTTPServer((V.HOST, V.PORT), V.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = 'http://%s:%d' % (V.HOST, V.PORT)
    return url
''')
w('app/src/main/java/com/vruzy/pro/MainActivity.java', '''
package com.vruzy.pro;
import android.app.*; import android.content.*; import android.net.Uri; import android.os.*;
import android.provider.MediaStore; import android.util.Base64; import android.webkit.*;
import android.widget.*; import java.io.OutputStream;
import com.chaquo.python.*; import com.chaquo.python.android.AndroidPlatform;

public class MainActivity extends Activity {
  WebView web; PyObject py; ValueCallback<Uri[]> picker;

  protected void onCreate(Bundle b) {
    super.onCreate(b);
    web = new WebView(this);
    web.setFitsSystemWindows(true);
    setContentView(web);
    WebSettings s = web.getSettings();
    s.setJavaScriptEnabled(true);
    s.setDomStorageEnabled(true);
    web.addJavascriptInterface(this, "Android");
    web.setWebViewClient(new WebViewClient() {
      public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
        if ("127.0.0.1".equals(r.getUrl().getHost())) return false;
        try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); } catch (Exception e) { toast("Aplikasi tidak ditemukan"); }
        return true;
      }
      public void onPageFinished(WebView v, String u) {
        v.evaluateJavascript("HTMLAnchorElement.prototype._c=HTMLAnchorElement.prototype._c||HTMLAnchorElement.prototype.click;"
          + "HTMLAnchorElement.prototype.click=function(){if(!this.download)return this._c();var n=this.download;"
          + "fetch(this.href).then(r=>r.blob()).then(b=>{var f=new FileReader();f.onload=()=>Android.save(n,f.result.split(',')[1]);f.readAsDataURL(b)})}", null);
      }
    });
    web.setWebChromeClient(new WebChromeClient() {
      public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
        if (picker != null) picker.onReceiveValue(null);
        picker = cb;
        Intent i = new Intent(Intent.ACTION_GET_CONTENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
        i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
        startActivityForResult(i, 1);
        return true;
      }
    });
    if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
    py = Python.getInstance().getModule("launcher");
    py.callAttr("setup", getFilesDir().getAbsolutePath());
    if (py.callAttr("needs_admin").toBoolean()) askPassword(); else start("");
  }

  void askPassword() {
    EditText e = new EditText(this);
    e.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
    new AlertDialog.Builder(this).setTitle("Password admin (min. 8 karakter)")
      .setMessage("Username: admin").setView(e).setCancelable(false)
      .setPositiveButton("Simpan", (d, x) -> {
        String p = e.getText().toString();
        if (p.length() < 8) { toast("Minimal 8 karakter"); askPassword(); } else start(p);
      }).show();
  }

  void start(String password) {
    try { web.loadUrl(py.callAttr("start", password).toString()); }
    catch (Exception e) { new AlertDialog.Builder(this).setMessage(e.toString()).show(); }
  }

  void toast(String m) { Toast.makeText(this, m, Toast.LENGTH_LONG).show(); }

  @JavascriptInterface
  public void save(String name, String data) {
    try {
      ContentValues v = new ContentValues();
      v.put(MediaStore.Downloads.DISPLAY_NAME, name);
      Uri u = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
      try (OutputStream o = getContentResolver().openOutputStream(u)) { o.write(Base64.decode(data, Base64.DEFAULT)); }
      runOnUiThread(() -> toast("Tersimpan di Download: " + name));
    } catch (Exception e) { runOnUiThread(() -> toast("Gagal menyimpan: " + e.getMessage())); }
  }

  protected void onActivityResult(int q, int r, Intent d) {
    if (q != 1 || picker == null) return;
    Uri[] out = null;
    if (r == RESULT_OK && d != null) {
      ClipData c = d.getClipData();
      if (c != null) { out = new Uri[c.getItemCount()]; for (int i = 0; i < out.length; i++) out[i] = c.getItemAt(i).getUri(); }
      else if (d.getData() != null) out = new Uri[]{d.getData()};
    }
    picker.onReceiveValue(out);
    picker = null;
  }
}
''')
shutil.copy('VruzyPro.py', 'app/src/main/python/VruzyPro.py')
