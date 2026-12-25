package com.vruzypro.app

import android.annotation.SuppressLint
import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.wifi.WifiManager
import android.net.wifi.WifiInfo
import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.net.Inet4Address

object WifiBridge {
    @SuppressLint("StaticFieldLeak")
    private var appContext: Context? = null

    @JvmStatic
    fun init(context: Context) {
        appContext = context.applicationContext
    }

    private fun failure(message: String): String {
        return JSONObject()
            .put("ssid", "")
            .put("bssid", "")
            .put("rssi", 0)
            .put("link_speed", 0)
            .put("frequency_mhz", 0)
            .put("ip", "")
            .put("gateway", "")
            .put("connected", false)
            .put("error", message)
            .toString()
    }

    @JvmStatic
    @SuppressLint("MissingPermission")
    fun connectionInfo(): String {
        val ctx = appContext ?: return failure("Android belum siap")

        return try {
            val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE)
                as? ConnectivityManager
            val wm = ctx.getSystemService(Context.WIFI_SERVICE)
                as? WifiManager
            val network = cm?.activeNetwork
            val caps = if (cm != null && network != null) {
                cm.getNetworkCapabilities(network)
            } else null
            val links = if (cm != null && network != null) {
                cm.getLinkProperties(network)
            } else null

            @Suppress("DEPRECATION")
            val legacyInfo = wm?.connectionInfo
            val info = if (Build.VERSION.SDK_INT >= 31) {
                caps?.transportInfo as? WifiInfo
            } else {
                legacyInfo
            }

            val wifiActive = caps?.hasTransport(
                NetworkCapabilities.TRANSPORT_WIFI
            ) == true
            val activeInfo = if (wifiActive) info else null

            val rawSsid = activeInfo?.ssid?.removeSurrounding("\"").orEmpty()
            val ssid = if (rawSsid == "<unknown ssid>") "" else rawSsid
            val ip = links?.linkAddresses.orEmpty().firstOrNull {
                it.address is Inet4Address && !it.address.isLoopbackAddress
            }?.address?.hostAddress.orEmpty()
            val gateway = links?.routes.orEmpty().firstOrNull {
                val address = it.gateway
                address is Inet4Address && !address.isAnyLocalAddress
            }?.gateway?.hostAddress.orEmpty()

            val transport = when {
                wifiActive -> "wifi"
                caps?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true ->
                    "cellular"
                caps?.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) == true ->
                    "ethernet"
                else -> "unknown"
            }

            JSONObject()
                .put("ssid", ssid)
                .put("bssid", activeInfo?.bssid ?: "")
                .put("rssi", activeInfo?.rssi ?: 0)
                .put("link_speed", activeInfo?.linkSpeed ?: 0)
                .put("frequency_mhz", activeInfo?.frequency ?: 0)
                .put("ip", ip)
                .put("gateway", gateway)
                .put("connected", network != null && caps != null)
                .put("transport", transport)
                .put("error", "")
                .toString()
        } catch (_: SecurityException) {
            failure("Aktifkan izin Lokasi dan Layanan Lokasi Android")
        } catch (e: Exception) {
            failure("Status jaringan Android tidak tersedia: ${e.message}")
        }
    }

    @JvmStatic
    @SuppressLint("MissingPermission")
    fun scanResults(): String {
        val ctx = appContext ?: return "[]"
        val result = JSONArray()

        return try {
            val wm = ctx.getSystemService(Context.WIFI_SERVICE)
                as? WifiManager ?: return "[]"

            @Suppress("DEPRECATION")
            wm.startScan()

            @Suppress("DEPRECATION")
            val scans = wm.scanResults.orEmpty()
            for (item in scans) {
                result.put(
                    JSONObject()
                        .put("ssid", item.SSID ?: "")
                        .put("bssid", item.BSSID ?: "")
                        .put("rssi", item.level)
                        .put("frequency_mhz", item.frequency)
                )
            }
            result.toString()
        } catch (_: SecurityException) {
            "[]"
        } catch (_: Exception) {
            "[]"
        }
    }
}
