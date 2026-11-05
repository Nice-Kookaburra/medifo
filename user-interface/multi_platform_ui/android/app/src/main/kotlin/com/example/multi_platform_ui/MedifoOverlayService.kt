
package com.example.multi_platform_ui // Replace with your MainActivity package

import android.app.Service
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.content.Context
import android.widget.*

class MedifoOverlayService : Service() {

    private lateinit var windowManager: WindowManager
    private var overlay: View? = null
    private var params: WindowManager.LayoutParams? = null

    private val teal = Color.rgb(8, 127, 140)

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        showBubble()
    }

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density).toInt()

    private fun background(
        color: Int = Color.WHITE,
        radius: Int = 20
    ) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(radius).toFloat()
    }

    private fun layoutParams(
        width: Int,
        height: Int,
        focusable: Boolean = false
    ) = WindowManager.LayoutParams(
        width,
        height,
        WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
        if (focusable) {
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL
        } else {
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
        },
        PixelFormat.TRANSLUCENT
    ).apply {
        gravity = Gravity.TOP or Gravity.START
        x = dp(20)
        y = dp(180)
        softInputMode =
            WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
    }

    private fun display(
        view: View,
        width: Int,
        height: Int,
        focusable: Boolean = false
    ) {
        removeOverlay()
        val lp = layoutParams(width, height, focusable)
        windowManager.addView(view, lp)
        overlay = view
        params = lp
    }

    private fun removeOverlay() {
        overlay?.let { windowManager.removeView(it) }
        overlay = null
        params = null
    }

    private fun button(
        text: String,
        action: () -> Unit
    ) = Button(this).apply {
        this.text = text
        isAllCaps = false
        setTextColor(Color.WHITE)
        background = background(teal, 14)
        setOnClickListener { action() }
    }

    private fun panel(title: String): LinearLayout {
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(16), dp(20), dp(20))
            background = background()
            elevation = dp(12).toFloat()

            addView(TextView(this@MedifoOverlayService).apply {
                text = title
                textSize = 21f
                setTextColor(Color.BLACK)
                setTypeface(null, Typeface.BOLD)
            })
        }
    }

    private fun showBubble() {
        val bubble = TextView(this).apply {
            text = "✚"
            textSize = 30f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            background = background(teal, 50)
            elevation = dp(10).toFloat()
        }

        display(bubble, dp(60), dp(60))

        val lp = params ?: return
        var startX = 0
        var startY = 0
        var touchX = 0f
        var touchY = 0f
        var moved = false

        bubble.setOnTouchListener { _, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    startX = lp.x
                    startY = lp.y
                    touchX = event.rawX
                    touchY = event.rawY
                    moved = false
                    true
                }

                MotionEvent.ACTION_MOVE -> {
                    val dx = event.rawX - touchX
                    val dy = event.rawY - touchY

                    if (kotlin.math.abs(dx) > dp(8) ||
                        kotlin.math.abs(dy) > dp(8)) {
                        moved = true
                    }

                    lp.x = (startX + dx).toInt()
                    lp.y = (startY + dy).toInt()
                    windowManager.updateViewLayout(bubble, lp)
                    true
                }

                MotionEvent.ACTION_UP -> {
                    if (!moved) showMenu()
                    true
                }

                else -> false
            }
        }
    }

    private fun showMenu() {
        val content = panel("Medifo Assistant")

        content.addView(button("⌨  Type a claim") {
            showTyping()
        })

        content.addView(button("◎  Circle a claim (Coming soon)") {
            Toast.makeText(
                this,
                "Circle-to-Search will be added later.",
                Toast.LENGTH_SHORT
            ).show()
        })

        content.addView(button("Close menu") {
            showBubble()
        })

        content.addView(button("Turn off assistant") {
            stopSelf()
        })

        display(
            content,
            dp(300),
            WindowManager.LayoutParams.WRAP_CONTENT
        )
    }

    private fun showTyping() {
        val content = panel("Check a health claim")

        val input = EditText(this).apply {
            hint = "Enter a supplement claim..."
            minLines = 2
            maxLines = 5
            inputType =
                android.text.InputType.TYPE_CLASS_TEXT or
                android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE
        }

        content.addView(input)

        content.addView(button("Check claim") {
            val claim = input.text.toString().trim()

            if (claim.isEmpty()) {
                input.error = "Please enter a claim"
            } else {
                val keyboard = getSystemService(
                    Context.INPUT_METHOD_SERVICE
                ) as InputMethodManager
                keyboard.hideSoftInputFromWindow(
                    input.windowToken, 0
                )
                showResult(claim)
            }
        })

        content.addView(button("Back") {
            showMenu()
        })

        display(
            content,
            dp(330),
            WindowManager.LayoutParams.WRAP_CONTENT,
            focusable = true
        )
    }

    private fun showResult(claim: String) {
        val content = panel("Medifo Evidence Results")

        content.addView(TextView(this).apply {
            text = "\nClaim:\n$claim"
            textSize = 16f
            setTextColor(Color.DKGRAY)
        })

        content.addView(TextView(this).apply {
            text = "\nDemo result\n\n" +
                "Your claim has been received. " +
                "Scientific evidence and citations will appear " +
                "here once the RAG backend is connected."
            textSize = 15f
            setTextColor(Color.DKGRAY)
        })

        content.addView(button("Check another claim") {
            showTyping()
        })

        content.addView(button("Minimise") {
            showBubble()
        })

        display(
            content,
            dp(330),
            WindowManager.LayoutParams.WRAP_CONTENT
        )
    }

    override fun onDestroy() {
        removeOverlay()
        super.onDestroy()
    }
}
