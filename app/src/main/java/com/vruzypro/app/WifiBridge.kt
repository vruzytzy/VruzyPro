package com.vruzypro.app

import android.content.Context
import android.net.wifi.WifiManager
import org.json.JSONArray
import org.json.JSONObject

object WifiBridge {
    @JvmStatic
    fun connectionInfo(context: Context): String {
        val wm = context.applicationContext
            .getSystemService(Context.WIFI_SERVICE) as WifiManager
        val info = wm.connectionInfo
        val ip = info.ipAddress
        val ipText = if (ip == 0) "" else
            "${ip and 255}.${(ip shr 8) and 255}.${(ip shr 16) and 255}.${(ip shr 24) and 255}"

        return JSONObject()
            .put("ssid", info.ssid?.removeSurrounding("\"") ?: "")
            .put("bssid", info.bssid ?: "")
            .put("rssi", info.rssi)
            .put("link_speed", info.linkSpeed)
            .put("frequency_mhz", info.frequency)
            .put("ip", ipText)
            .toString()
    }

    @JvmStatic
    fun scanResults(context: Context): String {
        val wm = context.applicationContext
            .getSystemService(Context.WIFI_SERVICE) as WifiManager
        wm.startScan()
        val result = JSONArray()
        for (item in wm.scanResults) {
            result.put(
                JSONObject()
                    .put("ssid", item.SSID ?: "")
                    .put("bssid", item.BSSID ?: "")
                    .put("rssi", item.level)
                    .put("frequency_mhz", item.frequency)
            )
        }
        return result.toString()
    }
}
