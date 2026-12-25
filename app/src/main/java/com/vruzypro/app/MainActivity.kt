package com.vruzypro.app

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.LinearLayout
import android.widget.TextView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.net.Socket

class MainActivity : Activity() {

    private lateinit var webView: WebView
    private lateinit var status: TextView

    private var fileUploadCallback: ValueCallback<Array<Uri>>? = null

    private val FILE_PICKER_REQUEST_CODE = 7201
    private val PERMISSION_REQUEST_CODE = 1001

    private fun requestAppPermissions() {
        if (Build.VERSION.SDK_INT < 23) return

        val permissions = mutableListOf(
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION
        )

        if (Build.VERSION.SDK_INT >= 33) {
            permissions.add("android.permission.NEARBY_WIFI_DEVICES")
            permissions.add("android.permission.POST_NOTIFICATIONS")
        }

        val missing = permissions.filter {
            checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED
        }

        if (missing.isNotEmpty()) {
            requestPermissions(
                missing.toTypedArray(),
                PERMISSION_REQUEST_CODE
            )
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
        }

        status = TextView(this).apply {
            text = "Menyiapkan VruzyPro..."
            textSize = 18f
            setTextColor(Color.BLACK)
            gravity = Gravity.CENTER
        }

        webView = WebView(this)
        webView.visibility = View.GONE
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.settings.allowFileAccess = true
        webView.settings.allowContentAccess = true
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: android.webkit.WebResourceRequest?): Boolean {
                val url = request?.url?.toString() ?: return false
                val external = listOf("https://wa.me", "http://wa.me",
                    "whatsapp://", "tel:", "mailto:", "https://maps.",
                    "https://www.google.com/maps", "market://", "intent://")
                if (external.any { url.startsWith(it) }) {
                    try {
                        val i = Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url))
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        startActivity(i)
                    } catch (_: Exception) {}
                    return true
                }
                if (url.startsWith("http://127.0.0.1")) return false
                return true
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                view: WebView?,
                callback: ValueCallback<Array<Uri>>?,
                params: WebChromeClient.FileChooserParams?
            ): Boolean {
                this@MainActivity.fileUploadCallback?.onReceiveValue(null)
                this@MainActivity.fileUploadCallback = callback

                if (callback == null) {
                    return false
                }

                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "image/*"
                    putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }

                return try {
                    this@MainActivity.startActivityForResult(
                        intent,
                        FILE_PICKER_REQUEST_CODE
                    )
                    true
                } catch (_: ActivityNotFoundException) {
                    this@MainActivity.fileUploadCallback?.onReceiveValue(null)
                    this@MainActivity.fileUploadCallback = null
                    false
                }
            }
        }

        layout.addView(
            status,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT
            )
        )

        layout.addView(
            webView,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT
            )
        )

        WifiBridge.init(this)
        setContentView(layout)
        requestAppPermissions()

        Thread {
            try {
                if (!Python.isStarted()) {
                    Python.start(AndroidPlatform(this@MainActivity))
                }

                Python.getInstance()
                    .getModule("android_app")
                    .callAttr(
                        "start",
                        filesDir.absolutePath,
                        applicationContext
                    )

                var ready = false
                var attempts = 0

                while (!ready && attempts < 40) {
                    attempts++

                    try {
                        Socket("127.0.0.1", 8765).use {
                            // Berhasil tersambung ke server lokal.
                        }
                        ready = true
                    } catch (_: Exception) {
                        Thread.sleep(500)
                    }
                }

                runOnUiThread {
                    if (ready) {
                        status.visibility = View.GONE
                        webView.visibility = View.VISIBLE
                        webView.loadUrl("http://127.0.0.1:8765")
                    } else {
                        status.text =
                            "Server VruzyPro belum siap. Silakan tutup dan buka ulang aplikasi."
                    }
                }
            } catch (e: Exception) {
                runOnUiThread {
                    status.text = "Gagal menjalankan VruzyPro:\n${e.message}"
                }
            }
        }.start()
    }

    @Suppress("DEPRECATION")
    override fun onActivityResult(
        requestCode: Int,
        resultCode: Int,
        data: Intent?
    ) {
        super.onActivityResult(requestCode, resultCode, data)

        if (requestCode != FILE_PICKER_REQUEST_CODE) return

        val callback = fileUploadCallback
        fileUploadCallback = null

        val uris: Array<Uri>? = if (resultCode == Activity.RESULT_OK) {
            val clip = data?.clipData
            when {
                clip != null -> Array(clip.itemCount) { i ->
                    clip.getItemAt(i).uri
                }
                data?.data != null -> arrayOf(data.data!!)
                else -> null
            }
        } else {
            null
        }

        callback?.onReceiveValue(uris)
    }

    override fun onDestroy() {
        fileUploadCallback?.onReceiveValue(null)
        fileUploadCallback = null
        super.onDestroy()
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }
}
