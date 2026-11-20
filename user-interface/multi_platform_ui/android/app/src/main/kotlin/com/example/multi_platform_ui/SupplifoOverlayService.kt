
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
import android.content.ComponentName
import android.os.Build
import android.service.quicksettings.TileService
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.cancel
import kotlinx.coroutines.Job
import kotlinx.coroutines.CancellationException



class SupplifoOverlayService : Service() {

    private lateinit var windowManager: WindowManager
    private var overlay: View? = null
    private var params: WindowManager.LayoutParams? = null

    private val teal = Color.rgb(8, 127, 140)

    private var bubbleX = 0
    private var bubbleY = 0

    private var dimOverlay: View? = null

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var requestJob: Job? = null

    companion object {
        @Volatile
        var isRunning = false
            private set
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        loadBubblePosition()
        showBubble()

        isRunning = true
        refreshQuickSettingsTile()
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
        focusable: Boolean = false,
        centered: Boolean = false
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
        gravity = if (centered) {
            Gravity.CENTER
        } else {
            Gravity.TOP or Gravity.START
        }
        

        x = if (centered) 0 else bubbleX
        y = if (centered) 0 else bubbleY

        softInputMode =
            WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
    }


        
    private fun display(
        view: View,
        width: Int,
        height: Int,
        focusable: Boolean = false,
        dimBackground: Boolean = false,
        centered: Boolean = false
    ) {
        removeOverlay()

        if (dimBackground) {
            showDimBackground()
        } else {
            removeDimBackground()
        }

        val lp = layoutParams(width, height, focusable, centered)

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

            addView(TextView(this@SupplifoOverlayService).apply {
                text = title
                textSize = 21f
                setTextColor(Color.BLACK)
                setTypeface(null, Typeface.BOLD)
            })
        }
    }

    private fun showBubble() {
        requestJob?.cancel()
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


                    val screenWidth = resources.displayMetrics.widthPixels
                    val screenHeight = resources.displayMetrics.heightPixels

                    lp.x = (startX + dx).toInt().coerceIn(
                        0,
                        (screenWidth - dp(60)).coerceAtLeast(0)
                    )

                    lp.y = (startY + dy).toInt().coerceIn(
                        0,
                        (screenHeight - dp(60)).coerceAtLeast(0)
                    )

                    windowManager.updateViewLayout(bubble, lp)
                    true
                }

                MotionEvent.ACTION_UP -> {
                    if (!moved) {
                        showMenu()
                    } else {
                        saveBubblePosition(lp.x, lp.y)
                    }
                    true
                }

                else -> false
            }
        }
    }

    
    private fun showMenu() {
        requestJob?.cancel()
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(18), dp(14), dp(18), dp(18))
            background = background(Color.WHITE, 22)
            elevation = dp(16).toFloat()
        }

        content.addView(menuHeader())

        content.addView(
            Space(this).apply {
                minimumHeight = dp(12)
            }
        )

        content.addView(
            menuOption("⌨", "Type a claim") {
                showTyping()
            }
        )

        content.addView(
            Space(this).apply {
                minimumHeight = dp(10)
            }
        )

        content.addView(
            menuOption(
                "◌",
                "Circle a claim",
                enabled = false
            ) {
                // Coming later
            }
        )

        display(
            content,
            dp(330),
            WindowManager.LayoutParams.WRAP_CONTENT,
            dimBackground = true,
            centered = true
        )
    }


        
    private fun showTyping() {
        requestJob?.cancel()
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(16), dp(20), dp(20))
            background = background(Color.WHITE, 22)
            elevation = dp(12).toFloat()
        }

        // Header: title and close button
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        val title = TextView(this).apply {
            text = "Check a health claim"
            textSize = 21f
            setTextColor(Color.BLACK)
            setTypeface(null, Typeface.BOLD)
        }

        header.addView(
            title,
            LinearLayout.LayoutParams(
                0,
                LinearLayout.LayoutParams.WRAP_CONTENT,
                1f
            )
        )

        val closeButton = TextView(this).apply {
            text = "×"
            textSize = 30f
            gravity = Gravity.CENTER
            setTextColor(Color.DKGRAY)
            contentDescription = "Close typing panel"
            setOnClickListener {
                showBubble()
            }
        }

        header.addView(
            closeButton,
            LinearLayout.LayoutParams(dp(40), dp(40))
        )

        content.addView(header)

        // Claim input
        val input = EditText(this).apply {
            hint = "Enter a supplement claim..."
            minLines = 2
            maxLines = 5
            inputType =
                android.text.InputType.TYPE_CLASS_TEXT or
                android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE
        }

        content.addView(
            input,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                topMargin = dp(16)
                bottomMargin = dp(16)
            }
        )

        // Check claim button
        content.addView(
            button("Check claim") {
                val claim = input.text.toString().trim()

                if (claim.isEmpty()) {
                    input.error = "Please enter a claim"
                } else {
                    val keyboard = getSystemService(
                        Context.INPUT_METHOD_SERVICE
                    ) as InputMethodManager

                    keyboard.hideSoftInputFromWindow(
                        input.windowToken,
                        0
                    )

                    checkClaim(claim)
                }
            },
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                dp(52)
            )
        )

        // Back button, separated by 12dp
        content.addView(
            Button(this).apply {
                text = "Back"
                isAllCaps = false
                setTextColor(teal)

                background = GradientDrawable().apply {
                    setColor(Color.WHITE)
                    cornerRadius = dp(14).toFloat()
                    setStroke(dp(1), teal)
                }

                setOnClickListener {
                    showMenu()
                }
            },
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                dp(52)
            ).apply {
                topMargin = dp(12)
            }
        )

        display(
            content,
            dp(330),
            WindowManager.LayoutParams.WRAP_CONTENT,
            focusable = true,
            dimBackground = true,
            centered = true
        )
    }



    private fun checkClaim(claim: String) {
        requestJob?.cancel()
        val resultText = showResult(claim)
        resultText.text = "Checking evidence..."

        requestJob = serviceScope.launch {
            try {
                val answer = SupplifoApiClient.checkClaim(claim)
                resultText.text = answer
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {

                android.util.Log.e(
                    "SupplifoOverlay",
                    "Failed to check claim",
                    e
                )
                resultText.text =
                    "Could not check this claim. Please try again."
            }
        }
    }

    private fun showResult(claim: String): TextView {

        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(16), dp(20), dp(20))
            background = background(Color.WHITE, 22)
            elevation = dp(12).toFloat()
        }

        // FIXED HEADER
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        val title = TextView(this).apply {
            text = "Supplifo Evidence Results"
            textSize = 20f
            setTextColor(Color.BLACK)
            setTypeface(null, Typeface.BOLD)
        }

        header.addView(
            title,
            LinearLayout.LayoutParams(
                0,
                LinearLayout.LayoutParams.WRAP_CONTENT,
                1f
            )
        )

        val closeButton = TextView(this).apply {
            text = "×"
            textSize = 30f
            gravity = Gravity.CENTER
            setTextColor(Color.DKGRAY)
            contentDescription = "Minimise results"
            setOnClickListener {
                showBubble()
            }
        }

        header.addView(
            closeButton,
            LinearLayout.LayoutParams(dp(40), dp(40))
        )

        content.addView(header)

        // SCROLLABLE RESULTS
        // Maximum height for the scrollable area
        val maxScrollHeight = (
            resources.displayMetrics.heightPixels * 0.50f
        ).toInt()

        // Custom ScrollView that cannot grow beyond maxScrollHeight
        val scrollView = object : ScrollView(this) {

            override fun onMeasure(
                widthMeasureSpec: Int,
                heightMeasureSpec: Int
            ) {
                val limitedHeightSpec =
                    View.MeasureSpec.makeMeasureSpec(
                        maxScrollHeight,
                        View.MeasureSpec.AT_MOST
                    )

                super.onMeasure(
                    widthMeasureSpec,
                    limitedHeightSpec
                )
            }

        }.apply {
            isFillViewport = false
            isVerticalScrollBarEnabled = true
            overScrollMode = View.OVER_SCROLL_IF_CONTENT_SCROLLS
        }

        val resultsBody = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(12), 0, dp(12))
        }

        resultsBody.addView(TextView(this).apply {
            text = "Claim:\n$claim"
            textSize = 16f
            setTextColor(Color.DKGRAY)
            setLineSpacing(dp(3).toFloat(), 1f)
        })

        val answerText = TextView(this).apply {
            text = "Checking evidence..."
            textSize = 15f
            setTextColor(Color.DKGRAY)
            setLineSpacing(dp(3).toFloat(), 1f)
        }
        resultsBody.addView(answerText)

        scrollView.addView(resultsBody)

        // Maximum scrollable area height
        content.addView(
            scrollView,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                topMargin = dp(12)
                bottomMargin = dp(12)
            }
        )


        // FIXED FOOTER
        content.addView(
            button("Check another claim") {
                showTyping()
            },
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                dp(52)
            )
        )

        // DISPLAY PANEL
        display(
            content,
            dp(330),
            WindowManager.LayoutParams.WRAP_CONTENT,
            dimBackground = true,
            centered = true
        )
        return answerText
    }


    override fun onDestroy() {
        requestJob?.cancel()
        serviceScope.cancel()
        isRunning = false
        removeOverlay()
        removeDimBackground()
        refreshQuickSettingsTile()
        super.onDestroy()
    }

        
    private fun saveBubblePosition(x: Int, y: Int) {
        bubbleX = x
        bubbleY = y

        getSharedPreferences("supplifo_overlay", MODE_PRIVATE)
            .edit()
            .putInt("bubble_x", x)
            .putInt("bubble_y", y)
            .apply()
    }

    private fun loadBubblePosition() {
        val prefs = getSharedPreferences(
            "supplifo_overlay",
            MODE_PRIVATE
        )

        bubbleX = prefs.getInt("bubble_x", dp(20))
        bubbleY = prefs.getInt("bubble_y", dp(180))
    }

        
    private fun showDimBackground() {
        if (dimOverlay != null) return

        val dimView = View(this).apply {
            setBackgroundColor(Color.argb(90, 0, 0, 0))
            setOnClickListener {
                showBubble()
            }
        }

        val dimParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        )

        dimParams.gravity = Gravity.TOP or Gravity.START

        windowManager.addView(dimView, dimParams)
        dimOverlay = dimView
    }       

    private fun removeDimBackground() {
        dimOverlay?.let {
            windowManager.removeView(it)
        }
        dimOverlay = null
    }

    
    private fun menuHeader(): LinearLayout {
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        val title = TextView(this).apply {
            text = "Supplifo Assistant"
            textSize = 21f
            setTextColor(Color.BLACK)
            setTypeface(null, Typeface.BOLD)
        }

        header.addView(
            title,
            LinearLayout.LayoutParams(
                0,
                WindowManager.LayoutParams.WRAP_CONTENT,
                1f
            )
        )

        val powerButton = ImageButton(this).apply {
            setImageResource(
                android.R.drawable.ic_lock_power_off
            )
            setBackgroundColor(Color.TRANSPARENT)
            contentDescription = "Turn off assistant"
            setOnClickListener {
                stopSelf()
            }
        }

        header.addView(
            powerButton,
            LinearLayout.LayoutParams(dp(40), dp(40))
        )

        val closeButton = TextView(this).apply {
            text = "×"
            textSize = 30f
            gravity = Gravity.CENTER
            setTextColor(Color.DKGRAY)
            contentDescription = "Close menu"
            setOnClickListener {
                showBubble()
            }
        }

        header.addView(
            closeButton,
            LinearLayout.LayoutParams(dp(40), dp(40))
        )

        return header
    }

        
    private fun menuOption(
        symbol: String,
        label: String,
        enabled: Boolean = true,
        action: () -> Unit
    ): LinearLayout {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), dp(12), dp(16), dp(12))
            background = background(
                if (enabled) teal else Color.rgb(170, 190, 193),
                14
            )
            isClickable = enabled
            isFocusable = enabled
            setOnClickListener {
                if (enabled) action()
            }
        }

        val icon = TextView(this).apply {
            text = symbol
            textSize = 24f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
        }

        row.addView(
            icon,
            LinearLayout.LayoutParams(dp(36), dp(36))
        )

        val textView = TextView(this).apply {
            text = label
            textSize = 16f
            setTextColor(Color.WHITE)
        }

        row.addView(textView)

        return row
    }

    private fun refreshQuickSettingsTile() {
        if (android.os.Build.VERSION.SDK_INT >=
            android.os.Build.VERSION_CODES.N) {

            android.service.quicksettings.TileService
                .requestListeningState(
                    this,
                    android.content.ComponentName(
                        this,
                        SupplifoTileService::class.java
                    )
                )
        }
    }
}
