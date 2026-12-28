package org.androidruntime.probe

import android.app.*
import android.content.Intent
import android.content.pm.PackageManager
import android.location.*
import android.os.*
import org.json.JSONObject

class ProbeService : Service(), LocationListener {
    private lateinit var manager: LocationManager
    private var sequence = 0L
    private val handler = Handler(Looper.getMainLooper())
    private val heartbeat = object : Runnable {
        override fun run() {
            emit("heartbeat", JSONObject().put("alive", true))
            handler.postDelayed(this, 5000)
        }
    }
    private fun emit(probe: String, payload: JSONObject) {
        val record = JSONObject().put("version", 1).put("probe", probe)
            .put("sequence", ++sequence).put("observed_elapsed_ns", SystemClock.elapsedRealtimeNanos())
            .put("payload", payload)
        android.util.Log.i("RuntimeProbe", record.toString())
    }
    override fun onCreate() {
        super.onCreate()
        manager = requireNotNull(getSystemService(LocationManager::class.java))
        val notifications = requireNotNull(getSystemService(NotificationManager::class.java))
        notifications.createNotificationChannel(NotificationChannel("diagnostics", "Runtime diagnostics", NotificationManager.IMPORTANCE_LOW))
        startForeground(1, Notification.Builder(this, "diagnostics")
            .setContentTitle("Runtime diagnostics").setSmallIcon(android.R.drawable.ic_menu_info_details).build())
        handler.post(heartbeat)
        if (checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            emit("gps", JSONObject().put("state", "permission_denied"))
            stopSelf()
            return
        }
        try {
            manager.requestLocationUpdates(LocationManager.GPS_PROVIDER, 500L, 0f, this, Looper.getMainLooper())
        } catch (e: Exception) {
            emit("gps", JSONObject().put("state", "unavailable").put("error", e.javaClass.simpleName))
        }
    }
    override fun onLocationChanged(location: Location) {
        emit("gps", JSONObject().put("state", "fix").put("latitude", location.latitude)
            .put("longitude", location.longitude).put("accuracy_m", location.accuracy.toDouble())
            .put("provider", location.provider).put("fix_elapsed_ns", location.elapsedRealtimeNanos))
    }
    override fun onProviderDisabled(provider: String) {
        emit("gps", JSONObject().put("state", "disabled"))
    }
    override fun onProviderEnabled(provider: String) {}
    override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onDestroy() {
        handler.removeCallbacks(heartbeat)
        manager.removeUpdates(this)
        super.onDestroy()
    }
}
