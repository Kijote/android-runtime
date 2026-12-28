package org.androidruntime.probe

import android.app.Activity
import android.net.Uri
import android.os.Bundle
import android.widget.TextView

class CoordinatesActivity : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val uri = intent.data
        val raw = uri?.encodedSchemeSpecificPart.orEmpty()
        val query = Uri.parse("https://local/?" + raw.substringAfter('?', "")).getQueryParameter("q")
        val pair = (query ?: raw.substringBefore('?').substringBefore(';'))
            .substringBefore('(').split(',')
        val lat = pair.getOrNull(0)?.trim()?.toDoubleOrNull()
        val lon = pair.getOrNull(1)?.trim()?.toDoubleOrNull()
        setContentView(TextView(this).apply {
            setPadding(32, 48, 32, 32)
            textSize = 22f
            setTextIsSelectable(true)
            text = if (uri?.scheme == "geo" && lat != null && lon != null &&
                lat in -90.0..90.0 && lon in -180.0..180.0) {
                "Punto del enlace\n\nLatitud: $lat\nLongitud: $lon"
            } else {
                "El enlace no contiene un punto numérico verificable.\n\n$uri"
            }
        })
    }
}
