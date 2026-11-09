
package com.example.multi_platform_ui

import android.content.ComponentName
import android.content.Intent
import android.os.Build
import android.provider.Settings
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService

class MedifoTileService : TileService() {

    override fun onStartListening() {
        super.onStartListening()
        updateTile()
    }

    override fun onClick() {
        super.onClick()

        if (MedifoOverlayService.isRunning) {
            // Turn overlay OFF
            stopService(
                Intent(this, MedifoOverlayService::class.java)
            )

            updateTileState(false)

        } else {
            // Check overlay permission
            if (!Settings.canDrawOverlays(this)) {
                val intent = Intent(
                    Settings.ACTION_MANAGE_OVERLAY_PERMISSION
                ).apply {
                    data = android.net.Uri.parse(
                        "package:$packageName"
                    )
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }

                @Suppress("DEPRECATION")
                startActivityAndCollapse(intent)
                return
            }

            // Turn overlay ON
            startService(
                Intent(this, MedifoOverlayService::class.java)
            )

            updateTileState(true)
        }
    }

    private fun updateTile() {
        updateTileState(MedifoOverlayService.isRunning)
    }

    private fun updateTileState(enabled: Boolean) {
        val tile = qsTile ?: return

        tile.state = if (enabled) {
            Tile.STATE_ACTIVE
        } else {
            Tile.STATE_INACTIVE
        }

        tile.label = "Medifo"

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            tile.subtitle = if (enabled) "On" else "Off"
        }

        tile.updateTile()
    }
}
