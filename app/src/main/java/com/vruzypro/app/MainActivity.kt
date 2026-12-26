package com.vruzypro.app

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Build
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import org.json.JSONObject

class MainActivity : Activity() {
    private lateinit var webView: WebView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        webView = WebView(this)
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.settings.allowFileAccess = true
        webView.settings.allowContentAccess = false
        webView.webViewClient = WebViewClient()
        webView.webChromeClient = WebChromeClient()
        webView.addJavascriptInterface(AppBridge(this), "VruzyAndroid")
        setContentView(webView)
        if (savedInstanceState != null) webView.restoreState(savedInstanceState)
        else webView.loadUrl("file:///android_asset/index.html")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        webView.saveState(outState)
        super.onSaveInstanceState(outState)
    }

    @Deprecated("Deprecated in Android API")
    override fun onBackPressed() {
        webView.evaluateJavascript("window.vruzyBack && window.vruzyBack()") { handled ->
            if (handled != "true") super.onBackPressed()
        }
    }

    class AppBridge(private val activity: Activity) {
        @JavascriptInterface
        fun getDeviceInfo(): String {
            val json = JSONObject()
            json.put("brand", Build.BRAND ?: "Android")
            json.put("model", Build.MODEL ?: "Device")
            json.put("android", Build.VERSION.RELEASE ?: "Unknown")
            json.put("sdk", Build.VERSION.SDK_INT)
            return json.toString()
        }

        @JavascriptInterface
        fun getNetworkInfo(): String {
            val json = JSONObject()
            try {
                val cm = activity.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
                val network = cm.activeNetwork
                val caps = cm.getNetworkCapabilities(network)
                json.put("connected", caps != null)
                json.put("transport", when {
                    caps?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true -> "Wi-Fi"
                    caps?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true -> "Seluler"
                    caps?.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) == true -> "Ethernet"
                    else -> "Tidak diketahui"
                })
                json.put("internet", caps?.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) == true)
                json.put("validated", caps?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) == true)
            } catch (_: Exception) {
                json.put("connected", false)
                json.put("transport", "Tidak tersedia")
                json.put("internet", false)
                json.put("validated", false)
            }
            return json.toString()
        }

        @JavascriptInterface
        fun shareText(subject: String, content: String) {
            activity.runOnUiThread {
                val send = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_SUBJECT, subject.take(100))
                    putExtra(Intent.EXTRA_TEXT, content)
                }
                activity.startActivity(Intent.createChooser(send, "Bagikan dari VruzyPro"))
            }
        }

        @JavascriptInterface
        fun copyText(content: String) {
            activity.runOnUiThread {
                val clipboard = activity.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                clipboard.setPrimaryClip(ClipData.newPlainText("VruzyPro", content))
                Toast.makeText(activity, "Disalin", Toast.LENGTH_SHORT).show()
            }
        }
    }
}
