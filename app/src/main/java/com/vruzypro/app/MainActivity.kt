package com.vruzypro.app

import android.app.Activity
import android.os.Bundle
import android.view.View
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.TextView
import android.widget.LinearLayout
import android.graphics.Color
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.net.Socket

class MainActivity : Activity() {private fun requestAppPermissions() {
    val perms = mutableListOf(android.Manifest.permission.ACCESS_FINE_LOCATION)
    if (android.os.Build.VERSION.SDK_INT >= 33) {
        perms.add("android.permission.NEARBY_WIFI_DEVICES")
        perms.add(android.Manifest.permission.POST_NOTIFICATIONS)
    }
    val missing = perms.filter {
        checkSelfPermission(it) != android.content.pm.PackageManager.PERMISSION_GRANTED
    }
    if (missing.isNotEmpty()) requestPermissions(missing.toTypedArray(), 1001)
}

    private lateinit var webView: WebView
    private lateinit var status: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (android.os.Build.VERSION.SDK_INT >= 23) {
            val perms = mutableListOf(
                android.Manifest.permission.ACCESS_FINE_LOCATION
            )
            if (android.os.Build.VERSION.SDK_INT >= 33) {
                perms.add("android.permission.NEARBY_WIFI_DEVICES")
            }
            requestPermissions(perms.toTypedArray(), 1001)
        }


        val layout = LinearLayout(this)
        layout.orientation = LinearLayout.VERTICAL
        layout.setBackgroundColor(Color.WHITE)

        status = TextView(this)
        status.text = "Menyiapkan VruzyPro..."
        status.textSize = 18f
        status.setTextColor(Color.BLACK)
        status.gravity = android.view.Gravity.CENTER

        webView = WebView(this)
        webView.visibility = View.GONE
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.webViewClient = WebViewClient()

        layout.addView(
            status,
            LinearLayout.LayoutParams(-1, -1)
        )
        layout.addView(
            webView,
            LinearLayout.LayoutParams(-1, -1)
        )

WifiBridge.init(this)
requestAppPermissions()

        setContentView(layout)

        Thread {
            try {
                if (!Python.isStarted()) {
                    Python.start(AndroidPlatform(this))
                }

                val py = Python.getInstance()
                py.getModule("android_app")
                    .callAttr("start", filesDir.absolutePath, applicationContext)

                var ready = false
                repeat(40) {
                    try {
                        Socket("127.0.0.1", 8765).use {
                            ready = true
                        }
                    } catch (_: Exception) {
                        Thread.sleep(500)
                    }
                    if (ready) return@repeat
                }

                runOnUiThread {
                    if (ready) {
                        status.visibility = View.GONE
                        webView.visibility = View.VISIBLE
                        webView.loadUrl("http://127.0.0.1:8765")
                    } else {
                        status.text = "Server VruzyPro belum siap. Silakan tutup dan buka ulang aplikasi."
                    }
                }

            } catch (e: Exception) {
                runOnUiThread {
                    status.text = "Gagal menjalankan VruzyPro:\n${e.message}"
                }
            }
        }.start()
    }

    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }
}
