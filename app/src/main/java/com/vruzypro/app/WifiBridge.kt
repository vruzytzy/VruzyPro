package com.vruzypro.app

import android.annotation.SuppressLint
import android.content.Context
import android.net.wifi.WifiManager
import org.json.JSONArray
import org.json.JSONObject

object WifiBridge {
    @SuppressLint("StaticFieldLeak")
    private var appContext: Context? = null

    @JvmStatic
    fun init(context: Context) {
        appContext = context.applicationContext
    }

    private fun wifi(): WifiManager? {
        val ctx = appContext ?: return null
        return ctx.getSystemService(Context.WIFI_SERVICE) as? WifiManager
    }

    @JvmStatic
    fun connectionInfo(): String {
        val wm = wifi() ?: return "{}"
        return try {
            val info = wm.connectionInfo
            val ip = info.ipAddress
            val ipText = if (ip == 0) "" else
                "${ip and 255}.${(ip shr 8) and 255}.${(ip shr 16) and 255}.${(ip shr 24) and 255}"
            val ssid = info.ssid?.removeSurrounding("\"") ?: ""
            JSONObject()
                .put("ssid", if (ssid == "<unknown ssid>") "" else ssid)
                .put("bssid", info.bssid ?: "")
                .put("rssi", info.rssi)
                .put("link_speed", info.linkSpeed)
                .put("frequency_mhz", info.frequency)
                .put("ip", ipText)
                .toString()
        } catch (e: SecurityException) {
            "{}"
        }
    }

    @JvmStatic
    fun scanResults(): String {
        val wm = wifi() ?: return "[]"
        val result = JSONArray()
        try {
            @Suppress("DEPRECATION")
            wm.startScan()
            val results = wm.scanResults ?: emptyList()
            for (item in results) {
                result.put(
                    JSONObject()
                        .put("ssid", item.SSID ?: "")
                        .put("bssid", item.BSSID ?: "")
                        .put("rssi", item.level)
                        .put("frequency_mhz", item.frequency)
                )
            }
        } catch (e: SecurityException) {
            return "[]"
        }
        return result.toString()
    }
}
