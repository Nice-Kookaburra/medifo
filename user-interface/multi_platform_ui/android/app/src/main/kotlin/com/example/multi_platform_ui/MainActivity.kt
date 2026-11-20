package com.example.multi_platform_ui // Use your existing package

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {

    private val channel = "supplifo/overlay"

    private val SHARE_CHANNEL = "supplifo/share"

    private var pendingSharedText: String? = null

    private var shareChannel: MethodChannel? = null

    private fun handleSharedIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return

        if (intent.type != "text/plain") return

        val sharedText = intent.getStringExtra(
            Intent.EXTRA_TEXT
        ) ?: return

        pendingSharedText = sharedText

        shareChannel?.invokeMethod(
            "onSharedText",
            sharedText
        )
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleSharedIntent(intent)
    }


    override fun configureFlutterEngine(
        flutterEngine: FlutterEngine
    ) {

        shareChannel = MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            SHARE_CHANNEL
        )

        shareChannel?.setMethodCallHandler { call, result ->
            when (call.method) {
                "getInitialSharedText" -> {
                    result.success(pendingSharedText)
                    pendingSharedText = null
                }

                else -> result.notImplemented()
            }
        }

        handleSharedIntent(intent)

        super.configureFlutterEngine(flutterEngine)

        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            channel
        ).setMethodCallHandler { call, result ->

            when (call.method) {
                "startOverlay" -> {
                    if (Settings.canDrawOverlays(this)) {
                        startService(
                            Intent(this, SupplifoOverlayService::class.java)
                        )
                        result.success(true)
                    } else {
                        val intent = Intent(
                            Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                            Uri.parse("package:$packageName")
                        )
                        startActivity(intent)
                        result.success(false)
                    }
                }

                "stopOverlay" -> {
                    stopService(
                        Intent(this, SupplifoOverlayService::class.java)
                    )
                    result.success(true)
                }

                else -> result.notImplemented()
            }
        }
    }
}
