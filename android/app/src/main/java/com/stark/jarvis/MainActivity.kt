package com.stark.jarvis

import android.Manifest
import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.webkit.*
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private val RECORD_AUDIO_REQUEST_CODE = 101

    // Default target: Deployed Cloud Assistant URL (or change to your local Wi-Fi IP)
    private val JARVIS_URL = "https://jarvis-ai-assistant-smoky-beta.vercel.app"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Request runtime permissions
        checkAndRequestPermissions()

        webView = WebView(this).apply {
            settings.apply {
                javaScriptEnabled = true
                domStorageEnabled = true
                databaseEnabled = true
                mediaPlaybackRequiresUserGesture = false
                allowFileAccess = true
                allowContentAccess = true
                useWideViewPort = true
                loadWithOverviewMode = true
                cacheMode = WebSettings.LOAD_DEFAULT
            }

            // Expose native Android bridge to JavaScript in webView
            addJavascriptInterface(AndroidBridge(this@MainActivity), "AndroidBridge")

            webChromeClient = object : WebChromeClient() {
                // Auto-grant microphone audio capture permissions to the Stark HUD
                override fun onPermissionRequest(request: PermissionRequest?) {
                    runOnUiThread {
                        request?.grant(request.resources)
                    }
                }
            }

            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                    val url = request?.url?.toString() ?: return false
                    
                    // Handle market:// and intent:// URI schemes
                    if (url.startsWith("market://") || url.startsWith("intent://") || url.startsWith("vnd.youtube://")) {
                        try {
                            val intent = Intent.parseUri(url, Intent.URI_INTENT_SCHEME)
                            startActivity(intent)
                            return true
                        } catch (e: Exception) {
                            // If intent can't be resolved, try fallback URL
                            return false
                        }
                    }
                    return false
                }
            }
        }

        setContentView(webView)
        webView.loadUrl(JARVIS_URL)
    }

    private fun checkAndRequestPermissions() {
        val permissions = mutableListOf(
            Manifest.permission.RECORD_AUDIO,
            Manifest.permission.MODIFY_AUDIO_SETTINGS
        )
        if (Build.VERSION.SDK_INT <= Build.VERSION_CODES.P) {
            permissions.add(Manifest.permission.WRITE_EXTERNAL_STORAGE)
        }

        val needed = permissions.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }

        if (needed.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, needed.toTypedArray(), RECORD_AUDIO_REQUEST_CODE)
        }
    }

    override fun onBackPressed() {
        if (webView.canGoBack()) {
            webView.goBack()
        } else {
            super.onBackPressed()
        }
    }

    /**
     * Native JavaScript Interface allowing the Web HUD to execute direct Android phone commands
     */
    inner class AndroidBridge(private val context: Context) {

        @JavascriptInterface
        fun launchApp(packageName: String, appName: String): Boolean {
            return try {
                val launchIntent = context.packageManager.getLaunchIntentForPackage(packageName)
                if (launchIntent != null) {
                    launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    context.startActivity(launchIntent)
                    vibrate(40)
                    showToast("Opening $appName")
                    true
                } else {
                    // App not installed -> redirect to Play Store
                    openPlayStore(packageName)
                    false
                }
            } catch (e: Exception) {
                showToast("Could not open $appName: ${e.message}")
                false
            }
        }

        @JavascriptInterface
        fun openPlayStore(appQueryOrPackage: String): Boolean {
            return try {
                val uri = if (appQueryOrPackage.contains(".")) {
                    Uri.parse("market://details?id=$appQueryOrPackage")
                } else {
                    Uri.parse("market://search?q=$appQueryOrPackage&c=apps")
                }
                val intent = Intent(Intent.ACTION_VIEW, uri).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                context.startActivity(intent)
                vibrate(30)
                true
            } catch (e: Exception) {
                // Fallback to web browser Play Store
                val webUri = Uri.parse("https://play.google.com/store/search?q=$appQueryOrPackage&c=apps")
                context.startActivity(Intent(Intent.ACTION_VIEW, webUri).apply { addFlags(Intent.FLAG_ACTIVITY_NEW_TASK) })
                false
            }
        }

        @JavascriptInterface
        fun openDownloads(): Boolean {
            return try {
                val intent = Intent(DownloadManager.ACTION_VIEW_DOWNLOADS).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                context.startActivity(intent)
                vibrate(30)
                true
            } catch (e: Exception) {
                showToast("Could not open downloads manager")
                false
            }
        }

        @JavascriptInterface
        fun downloadFile(fileUrl: String, fileName: String): Boolean {
            return try {
                val downloadManager = context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
                val uri = Uri.parse(fileUrl)
                val request = DownloadManager.Request(uri).apply {
                    setTitle("JARVIS Download: $fileName")
                    setDescription("Downloading permitted file...")
                    setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                    setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName)
                    setAllowedOverMetered(true)
                    setAllowedOverRoaming(true)
                }
                downloadManager.enqueue(request)
                vibrate(50)
                showToast("Downloading $fileName to device storage...")
                true
            } catch (e: Exception) {
                showToast("Download failed: ${e.message}")
                false
            }
        }

        @JavascriptInterface
        fun vibrate(durationMs: Long) {
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    val vibratorManager = context.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager
                    vibratorManager.defaultVibrator.vibrate(
                        VibrationEffect.createOneShot(durationMs, VibrationEffect.DEFAULT_AMPLITUDE)
                    )
                } else {
                    @Suppress("DEPRECATION")
                    val vibrator = context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
                    vibrator.vibrate(durationMs)
                }
            } catch (e: Exception) {
                // Ignore vibration failure
            }
        }

        @JavascriptInterface
        fun showToast(message: String) {
            runOnUiThread {
                Toast.makeText(context, "[JARVIS] $message", Toast.LENGTH_SHORT).show()
            }
        }
    }
}
