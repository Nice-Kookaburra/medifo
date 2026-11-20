
package com.example.multi_platform_ui

import android.app.PendingIntent
import android.content.Intent
import android.os.Build
import android.provider.Settings
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.net.Uri

class SupplifoTileService : TileService() {

    override fun onStartListening() {
        super.onStartListening()
        updateTile()
    }

    override fun onClick() {
        super.onClick()

        if (SupplifoOverlayService.isRunning) {
            // Turn overlay OFF
            stopService(
                Intent(this, SupplifoOverlayService::class.java)
            )

            updateTileState(false)

        } else {
            // Check overlay permission
            if (!Settings.canDrawOverlays(this)) {
                openOverlayPermissionSettings()
                return
            }

            // Turn overlay ON
            startService(
                Intent(this, SupplifoOverlayService::class.java)
            )

            updateTileState(true)
        }
    }

    private fun openOverlayPermissionSettings() {
        val intent = Intent(
            Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
            Uri.parse("package:$packageName")
        ).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            // Android 14+ requires a PendingIntent
            val pendingIntent = PendingIntent.getActivity(
                this,
                0,
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT or
                    PendingIntent.FLAG_IMMUTABLE
            )

            startActivityAndCollapse(pendingIntent)

        } else {
            // Android 13 and below
            @Suppress("DEPRECATION")
            startActivityAndCollapse(intent)
        }
    }

    private fun updateTile() {
        updateTileState(SupplifoOverlayService.isRunning)
    }

    private fun updateTileState(enabled: Boolean) {
        val tile = qsTile ?: return

        tile.state = if (enabled) {
            Tile.STATE_ACTIVE
        } else {
            Tile.STATE_INACTIVE
        }

        tile.label = "Supplifo"

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            tile.subtitle = if (enabled) "On" else "Off"
        }

        tile.updateTile()
    }
}
