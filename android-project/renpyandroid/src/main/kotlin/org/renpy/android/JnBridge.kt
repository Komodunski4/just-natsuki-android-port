package org.renpy.android

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.Settings
import android.widget.Toast
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import org.libsdl.app.SDLActivity
import java.io.File
import java.util.concurrent.Executors

/**
 * Central Kotlin <-> Python (PyJNIus) helper exposing native Android capabilities
 * cleanly to Just Natsuki scripts:
 * - Game root/characters/custom_music/custom_outfits/custom_wearables/log/saves helpers
 * - Native Android IME keyboard trigger for full Cyrillic/English text input
 * - On-screen virtual keyboard toggle, PiP mode, window focus check, Toast messages
 * - Language preference sync with PythonSDLActivity / BaseActivity
 * - External Documents save backup & restore across uninstall/reinstall
 */
object JnBridge {

    const val JN_BASE_DIR_NAME = "justnatsuki-edition"
    private const val PAUSE_MARKER_NAME = ".android_clean_pause"
    private const val EXT_BACKUP_PREF_KEY = "ext_save_backup_enabled"
    private const val EXT_BACKUP_DIR_NAME = "JustNatsuki_RU"

    private val extBackupExecutor = Executors.newSingleThreadExecutor()
    private val extBackupLock = Any()

    @Volatile
    private var startupCleanPauseLatched = false

    @Volatile
    private var startupCleanPauseResult = false

    @JvmStatic
    fun getBaseDir(context: Context): File {
        return File(context.filesDir, JN_BASE_DIR_NAME)
    }

    @JvmStatic
    fun getGameDir(context: Context): File = File(getBaseDir(context), "game")

    @JvmStatic
    fun getCharactersDir(context: Context): File = File(getBaseDir(context), "characters")

    @JvmStatic
    fun getCustomMusicDir(context: Context): File = File(getBaseDir(context), "custom_music")

    @JvmStatic
    fun getCustomOutfitsDir(context: Context): File = File(getBaseDir(context), "custom_outfits")

    @JvmStatic
    fun getCustomWearablesDir(context: Context): File = File(getBaseDir(context), "custom_wearables")

    @JvmStatic
    fun getLogsDir(context: Context): File = File(getBaseDir(context), "log")

    @JvmStatic
    fun getSavesDir(context: Context): File = File(getBaseDir(context), "saves")

    @JvmStatic
    fun ensureStandardDirectories(context: Context) {
        listOf(
            getBaseDir(context),
            getGameDir(context),
            getCharactersDir(context),
            getCustomMusicDir(context),
            getCustomOutfitsDir(context),
            getCustomWearablesDir(context),
            getLogsDir(context),
            getSavesDir(context)
        ).forEach { dir ->
            if (!dir.exists()) dir.mkdirs()
        }
    }

    @JvmStatic
    fun setPreferredLanguage(lang: String) {
        val ctx = PythonSDLActivity.mActivity ?: return
        val normalized = if (lang.equals("ru", ignoreCase = true) ||
            lang.equals("russian", ignoreCase = true) ||
            lang == "Русский"
        ) {
            "Русский"
        } else {
            "English"
        }
        ctx.getSharedPreferences("app_prefs", Context.MODE_PRIVATE)
            .edit()
            .putString("language", normalized)
            .apply()
        BaseActivity.clearCache()
    }

    @JvmStatic
    fun enterPictureInPicture(): Boolean {
        val activity = PythonSDLActivity.mActivity ?: return false
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return false
        activity.runOnUiThread {
            activity.requestEnterPipFromBridge()
        }
        return true
    }

    @JvmStatic
    fun toggleSystemKeyboard() {
        val activity = PythonSDLActivity.mActivity ?: return
        activity.runOnUiThread {
            try {
                SDLActivity.showNativeTextInput(0, 0, 1280, 120)
            } catch (_: Exception) {
            }
        }
    }

    @JvmStatic
    fun toggleVirtualKeyboard() {
        val activity = PythonSDLActivity.mActivity ?: return
        activity.runOnUiThread {
            if (VirtualKeyboardManager.isKeyboardVisible()) {
                VirtualKeyboardManager.hideKeyboard(activity)
            } else {
                VirtualKeyboardManager.showKeyboard(activity)
            }
        }
    }

    @JvmStatic
    fun getLastTouchCoords(): IntArray {
        val activity = PythonSDLActivity.mActivity
        if (activity != null) {
            return intArrayOf(activity.lastTouchGameX, activity.lastTouchGameY)
        }
        return intArrayOf(640, 360)
    }

    @JvmStatic
    fun getWindowBounds(): IntArray {
        val activity = PythonSDLActivity.mActivity
        if (activity != null && activity.mFrameLayout != null) {
            val loc = IntArray(2)
            activity.mFrameLayout.getLocationOnScreen(loc)
            val w = activity.mFrameLayout.width.coerceAtLeast(1)
            val h = activity.mFrameLayout.height.coerceAtLeast(1)
            return intArrayOf(loc[0], loc[1], loc[0] + w, loc[1] + h)
        }
        return intArrayOf(0, 0, 1280, 720)
    }

    @JvmStatic
    fun isJnWindowFocused(): Boolean {
        val activity = PythonSDLActivity.mActivity ?: return false
        val inPip = Build.VERSION.SDK_INT >= Build.VERSION_CODES.N && activity.isInPictureInPictureMode
        return activity.hasWindowFocus() && !inPip
    }

    @JvmStatic
    fun isInPipMode(): Boolean {
        val activity = PythonSDLActivity.mActivity ?: return false
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.N && activity.isInPictureInPictureMode
    }

    @JvmStatic
    fun markCleanPause(context: Context, paused: Boolean) {
        val marker = File(getBaseDir(context), PAUSE_MARKER_NAME)
        if (paused) {
            try {
                marker.parentFile?.mkdirs()
                marker.writeText(System.currentTimeMillis().toString())
            } catch (_: Exception) {}
        } else {
            if (marker.exists()) marker.delete()
        }
    }

    @Synchronized
    @JvmStatic
    fun latchStartupCleanPause(context: Context) {
        if (!startupCleanPauseLatched) {
            val marker = File(getBaseDir(context), PAUSE_MARKER_NAME)
            startupCleanPauseResult = marker.exists()
            startupCleanPauseLatched = true
        }
    }

    @Synchronized
    @JvmStatic
    fun consumeCleanPauseMarker(context: Context?): Boolean {
        val ctx = context ?: PythonSDLActivity.mActivity ?: return false
        val marker = File(getBaseDir(ctx), PAUSE_MARKER_NAME)
        val existedOnDisk = marker.exists()
        if (existedOnDisk) marker.delete()
        val latched = startupCleanPauseResult
        startupCleanPauseResult = false
        startupCleanPauseLatched = false
        return latched || existedOnDisk
    }

    @JvmStatic
    fun showToastMessage(text: String) {
        val activity = PythonSDLActivity.mActivity ?: return
        activity.runOnUiThread {
            Toast.makeText(activity, text, Toast.LENGTH_SHORT).show()
        }
    }

    @JvmStatic
    fun getExternalBackupBaseDir(): File {
        val docs = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS)
        return File(docs, EXT_BACKUP_DIR_NAME)
    }

    @JvmStatic
    fun hasExternalStorageAccess(context: Context): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            Environment.isExternalStorageManager()
        } else {
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.WRITE_EXTERNAL_STORAGE
            ) == PackageManager.PERMISSION_GRANTED
        }
    }

    @JvmStatic
    fun buildExternalStoragePermissionIntent(context: Context): Intent? {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            return Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION).apply {
                data = Uri.parse("package:${context.packageName}")
            }
        }
        return null
    }

    @JvmStatic
    fun requestExternalStorageAccess(activity: Activity) {
        activity.runOnUiThread {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                try {
                    val intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION).apply {
                        data = Uri.parse("package:${activity.packageName}")
                    }
                    activity.startActivity(intent)
                } catch (_: Exception) {
                    try {
                        activity.startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION))
                    } catch (_: Exception) {
                    }
                }
            } else {
                ActivityCompat.requestPermissions(
                    activity,
                    arrayOf(
                        Manifest.permission.WRITE_EXTERNAL_STORAGE,
                        Manifest.permission.READ_EXTERNAL_STORAGE
                    ),
                    4102
                )
            }
        }
    }

    @JvmStatic
    fun isExternalSaveBackupEnabled(context: Context): Boolean {
        return context.getSharedPreferences("app_prefs", Context.MODE_PRIVATE)
            .getBoolean(EXT_BACKUP_PREF_KEY, true)
    }

    @JvmStatic
    fun setExternalSaveBackupEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences("app_prefs", Context.MODE_PRIVATE)
            .edit()
            .putBoolean(EXT_BACKUP_PREF_KEY, enabled)
            .apply()
        if (enabled) {
            if (hasExternalStorageAccess(context)) {
                syncSavesToExternalAsync(context)
            } else if (context is Activity) {
                requestExternalStorageAccess(context)
            }
        }
    }

    @JvmStatic
    fun isExtBackupEnabledForGame(): Boolean {
        val ctx = PythonSDLActivity.mActivity ?: return true
        return isExternalSaveBackupEnabled(ctx)
    }

    @JvmStatic
    fun toggleExtBackupForGame(): Boolean {
        val activity = PythonSDLActivity.mActivity ?: return true
        val next = !isExternalSaveBackupEnabled(activity)
        setExternalSaveBackupEnabled(activity, next)
        return next
    }

    @JvmStatic
    fun syncSavesToExternalAsync(context: Context) {
        val appCtx = context.applicationContext
        extBackupExecutor.execute {
            syncSavesToExternal(appCtx)
        }
    }

    @JvmStatic
    fun syncSavesToExternal(context: Context): Boolean = synchronized(extBackupLock) {
        if (!isExternalSaveBackupEnabled(context) || !hasExternalStorageAccess(context)) {
            return@synchronized false
        }
        val localSaves = getSavesDir(context)
        val localPersistent = File(localSaves, "persistent")
        if (!localPersistent.exists() || localPersistent.length() <= 0L) {
            return@synchronized false
        }
        return@synchronized try {
            val extBase = getExternalBackupBaseDir()
            val extSaves = File(extBase, "saves")
            if (!extSaves.exists()) extSaves.mkdirs()

            localSaves.listFiles()?.forEach { src ->
                if (src.isFile && src.length() > 0L) {
                    val dst = File(extSaves, src.name)
                    val tmp = File(extSaves, "${src.name}.tmp")
                    src.copyTo(tmp, overwrite = true)
                    if (!tmp.renameTo(dst)) {
                        src.copyTo(dst, overwrite = true)
                        tmp.delete()
                    }
                }
            }

            val localChars = getCharactersDir(context)
            if (localChars.isDirectory) {
                val extChars = File(extBase, "characters")
                if (!extChars.exists()) extChars.mkdirs()
                localChars.listFiles()?.forEach { src ->
                    if (src.isFile && src.length() >= 0L) {
                        src.copyTo(File(extChars, src.name), overwrite = true)
                    }
                }
            }
            true
        } catch (_: Exception) {
            false
        }
    }

    @JvmStatic
    fun restoreSavesFromExternalIfNeeded(context: Context): Boolean = synchronized(extBackupLock) {
        if (!isExternalSaveBackupEnabled(context) || !hasExternalStorageAccess(context)) {
            return@synchronized false
        }
        val localSaves = getSavesDir(context)
        val localPersistent = File(localSaves, "persistent")
        if (localPersistent.exists() && localPersistent.length() > 0L) {
            return@synchronized false
        }
        val extBase = getExternalBackupBaseDir()
        val extSaves = File(extBase, "saves")
        val extPersistent = File(extSaves, "persistent")
        if (!extPersistent.exists() || extPersistent.length() <= 0L) {
            return@synchronized false
        }
        return@synchronized try {
            if (!localSaves.exists()) localSaves.mkdirs()
            extSaves.listFiles()?.forEach { src ->
                if (src.isFile && !src.name.endsWith(".tmp") && src.length() > 0L) {
                    src.copyTo(File(localSaves, src.name), overwrite = true)
                }
            }
            val extChars = File(extBase, "characters")
            if (extChars.isDirectory) {
                val localChars = getCharactersDir(context)
                if (!localChars.exists()) localChars.mkdirs()
                extChars.listFiles()?.forEach { src ->
                    if (src.isFile && !src.name.endsWith(".tmp")) {
                        src.copyTo(File(localChars, src.name), overwrite = true)
                    }
                }
            }
            true
        } catch (_: Exception) {
            false
        }
    }
}
