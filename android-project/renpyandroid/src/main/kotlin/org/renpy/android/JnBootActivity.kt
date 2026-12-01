package org.renpy.android

import android.Manifest
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.io.InputStream
import java.util.Locale
import java.util.zip.ZipInputStream

/**
 * Standalone launcher entry point for Just Natsuki v1.3.5 (Android RU port).
 *
 * Extracts bundled base DDLC/JN `.rpa` archives (`ddlc_rpas.zip` -> `game/`) and
 * Just Natsuki + Outfit Pack `v1.3.1` + Russian localization (`jn_bundle.zip` -> `justnatsuki-edition/`),
 * preserves existing saves/logs/characters across updates, sets Russian as default UI locale,
 * and launches [PythonSDLActivity].
 */
class JnBootActivity : BaseActivity() {

    companion object {
        const val JN_BUNDLE_VERSION = "1.3.5-ru-v6"
        private const val BUNDLE_STAMP_FILE = ".jn_bundle_version"
        private val REQUIRED_DDLC_RPAS = listOf("audio.rpa", "images.rpa", "scripts.rpa", "fonts.rpa")
    }

    private lateinit var titleView: TextView
    private lateinit var statusView: TextView
    private lateinit var progressBar: ProgressBar
    private lateinit var actionButton: Button
    private lateinit var secondaryButton: Button

    private val scope = CoroutineScope(Dispatchers.Main + Job())

    private val pickDdlcLauncher = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            installWithSelectedDdlcUri(uri)
        }
    }

    private val notificationPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { _ ->
        requestExternalBackupPermissionOrLaunch()
    }

    private val manageStorageLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { _ ->
        restoreBackupAndProceed()
    }

    private val legacyStoragePermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { _ ->
        restoreBackupAndProceed()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Russian-first port: initialize app_prefs language to Русский on first launch.
        val prefs = getSharedPreferences("app_prefs", Context.MODE_PRIVATE)
        if (!prefs.contains("language")) {
            prefs.edit().putString("language", "Русский").apply()
        }

        if (isReadyToLaunchImmediately()) {
            proceedToGame()
            return
        }

        buildSetupUi()
        startSetupSequence()
    }

    private fun isReadyToLaunchImmediately(): Boolean {
        val baseDir = JnBridge.getBaseDir(this)
        val gameDir = JnBridge.getGameDir(this)
        val stampFile = File(baseDir, BUNDLE_STAMP_FILE)
        if (!stampFile.exists() || stampFile.readText().trim() != JN_BUNDLE_VERSION) {
            return false
        }
        return REQUIRED_DDLC_RPAS.all { File(gameDir, it).exists() } &&
            File(gameDir, "script-ch30.rpy").exists()
    }

    private fun buildSetupUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(Color.parseColor("#1D1219"))
            val pad = (32 * resources.displayMetrics.density).toInt()
            setPadding(pad, pad, pad, pad)
        }

        titleView = TextView(this).apply {
            text = getString(R.string.mas_boot_title)
            setTextColor(Color.parseColor("#FFEBF4"))
            textSize = 24f
            typeface = Typeface.DEFAULT_BOLD
            gravity = Gravity.CENTER
        }

        statusView = TextView(this).apply {
            text = getString(R.string.mas_boot_preparing)
            setTextColor(Color.parseColor("#F5B8D4"))
            textSize = 15f
            gravity = Gravity.CENTER
            val top = (14 * resources.displayMetrics.density).toInt()
            setPadding(0, top, 0, top)
        }

        progressBar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progress = 0
            isIndeterminate = true
        }
        val barParams = LinearLayout.LayoutParams(
            (360 * resources.displayMetrics.density).toInt(),
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply {
            topMargin = (12 * resources.displayMetrics.density).toInt()
        }

        actionButton = Button(this).apply {
            visibility = View.GONE
            text = getString(R.string.mas_boot_select_ddlc)
            setOnClickListener {
                pickDdlcLauncher.launch(arrayOf("application/zip", "application/octet-stream", "*/*"))
            }
        }

        secondaryButton = Button(this).apply {
            visibility = View.GONE
            text = getString(R.string.mas_boot_retry)
            setOnClickListener { startSetupSequence() }
        }

        root.addView(titleView)
        root.addView(statusView)
        root.addView(progressBar, barParams)
        root.addView(actionButton)
        root.addView(secondaryButton)
        setContentView(root)
    }

    private fun startSetupSequence() {
        actionButton.visibility = View.GONE
        secondaryButton.visibility = View.GONE
        progressBar.isIndeterminate = true

        scope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching {
                    val baseDir = JnBridge.getBaseDir(this@JnBootActivity)
                    val gameDir = JnBridge.getGameDir(this@JnBootActivity)
                    JnBridge.ensureStandardDirectories(this@JnBootActivity)

                    // 1. Ensure Just Natsuki base archives (audio.rpa, images.rpa, scripts.rpa, fonts.rpa)
                    val stampFile = File(baseDir, BUNDLE_STAMP_FILE)
                    val currentStamp = if (stampFile.exists()) stampFile.readText().trim() else ""
                    val hasAllRpas = REQUIRED_DDLC_RPAS.all { File(gameDir, it).exists() }
                    if (!hasAllRpas || currentStamp != JN_BUNDLE_VERSION) {
                        if (hasAsset("ddlc_rpas.zip")) {
                            updateStatusAsync(getString(R.string.mas_boot_extracting_ddlc))
                            extractZipAsset("ddlc_rpas.zip", gameDir)
                        } else if (!hasAllRpas) {
                            return@runCatching SetupOutcome.NEED_DDLC_FILE
                        }
                    }

                    // 2. Extract Just Natsuki scripts, outfits, localization and assets
                    if (currentStamp != JN_BUNDLE_VERSION || !File(gameDir, "script-ch30.rpy").exists()) {
                        updateStatusAsync(getString(R.string.mas_boot_extracting_mas))
                        if (hasAsset("jn_bundle.zip")) {
                            extractJnBundlePreserveUserData("jn_bundle.zip", baseDir)
                        } else if (!File(gameDir, "script-ch30.rpy").exists()) {
                            error("jn_bundle.zip missing in assets and no scripts found")
                        }
                    }

                    updateStatusAsync(getString(R.string.mas_boot_finalizing))
                    ensureCaCertBundle()
                    sanitizePythonPackagesUtf8Headers()
                    JnBridge.ensureStandardDirectories(this@JnBootActivity)
                    JnBridge.restoreSavesFromExternalIfNeeded(this@JnBootActivity)
                    stampFile.writeText(JN_BUNDLE_VERSION)
                    SetupOutcome.READY
                }
            }

            result.onSuccess { outcome ->
                when (outcome) {
                    SetupOutcome.READY -> requestNotificationPermissionOrLaunch()
                    SetupOutcome.NEED_DDLC_FILE -> {
                        progressBar.isIndeterminate = false
                        progressBar.progress = 0
                        statusView.text = getString(R.string.mas_boot_need_ddlc_prompt)
                        actionButton.visibility = View.VISIBLE
                    }
                }
            }.onFailure { err ->
                progressBar.isIndeterminate = false
                statusView.text = getString(R.string.mas_boot_error, err.message ?: "unknown")
                secondaryButton.visibility = View.VISIBLE
            }
        }
    }

    private fun installWithSelectedDdlcUri(uri: Uri) {
        actionButton.visibility = View.GONE
        secondaryButton.visibility = View.GONE
        progressBar.isIndeterminate = true
        statusView.text = getString(R.string.mas_boot_verifying_ddlc)

        scope.launch {
            val res = withContext(Dispatchers.IO) {
                runCatching {
                    val tempZip = File(cacheDir, "ddlc_import.zip")
                    try {
                        contentResolver.openInputStream(uri)?.use { input ->
                            FileOutputStream(tempZip).use { output -> input.copyTo(output) }
                        } ?: error("Cannot read selected file")

                        updateStatusAsync(getString(R.string.mas_boot_extracting_ddlc))
                        val gameDir = JnBridge.getGameDir(this@JnBootActivity)
                        gameDir.mkdirs()
                        tempZip.inputStream().use { fis ->
                            extractRpasFromStream(fis, gameDir)
                        }
                    } finally {
                        tempZip.delete()
                    }
                }
            }
            res.onSuccess {
                startSetupSequence()
            }.onFailure { err ->
                progressBar.isIndeterminate = false
                statusView.text = getString(R.string.mas_boot_error, err.message ?: "invalid file")
                actionButton.visibility = View.VISIBLE
            }
        }
    }

    private fun requestNotificationPermissionOrLaunch() {
        val prefs = getSharedPreferences("app_prefs", Context.MODE_PRIVATE)
        val alreadyAsked = prefs.getBoolean("asked_post_notif", false)
        if (!alreadyAsked && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                prefs.edit().putBoolean("asked_post_notif", true).apply()
                notificationPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                return
            }
        }
        requestExternalBackupPermissionOrLaunch()
    }

    private fun requestExternalBackupPermissionOrLaunch() {
        val prefs = getSharedPreferences("app_prefs", Context.MODE_PRIVATE)
        val alreadyAsked = prefs.getBoolean("asked_ext_storage", false)
        if (!alreadyAsked &&
            JnBridge.isExternalSaveBackupEnabled(this) &&
            !JnBridge.hasExternalStorageAccess(this)
        ) {
            AlertDialog.Builder(this)
                .setTitle("Сохранение прогресса")
                .setMessage(
                    "Разрешите доступ к хранилищу, чтобы игра автоматически сохраняла прогресс Нацуки в Documents/JustNatsuki_RU и восстанавливала его даже после удаления и переустановки.\n\nЭто можно отключить в меню Порт."
                )
                .setCancelable(false)
                .setPositiveButton("Разрешить") { _, _ ->
                    prefs.edit().putBoolean("asked_ext_storage", true).apply()
                    val intent = JnBridge.buildExternalStoragePermissionIntent(this)
                    if (intent != null) {
                        try {
                            manageStorageLauncher.launch(intent)
                        } catch (_: Exception) {
                            proceedToGame()
                        }
                    } else {
                        legacyStoragePermLauncher.launch(
                            arrayOf(
                                Manifest.permission.WRITE_EXTERNAL_STORAGE,
                                Manifest.permission.READ_EXTERNAL_STORAGE
                            )
                        )
                    }
                }
                .setNegativeButton("Пропустить") { _, _ ->
                    prefs.edit().putBoolean("asked_ext_storage", true).apply()
                    proceedToGame()
                }
                .show()
            return
        }
        proceedToGame()
    }

    private fun restoreBackupAndProceed() {
        scope.launch {
            withContext(Dispatchers.IO) {
                JnBridge.restoreSavesFromExternalIfNeeded(this@JnBootActivity)
            }
            proceedToGame()
        }
    }

    private fun proceedToGame() {
        val intent = Intent(this, PythonSDLActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
            putExtra("base_dir", JnBridge.JN_BASE_DIR_NAME)
        }
        startActivity(intent)
        finish()
    }

    private suspend fun updateStatusAsync(message: String) {
        withContext(Dispatchers.Main) {
            statusView.text = message
        }
    }

    private fun hasAsset(name: String): Boolean {
        return try {
            assets.list("")?.contains(name) == true
        } catch (_: Exception) {
            false
        }
    }

    private fun extractZipAsset(
        assetName: String,
        destDir: File,
        allowedNames: List<String> = REQUIRED_DDLC_RPAS
    ) {
        destDir.mkdirs()
        assets.open(assetName).use { raw ->
            extractRpasFromStream(raw, destDir, allowedNames)
        }
    }

    private fun extractRpasFromStream(
        stream: InputStream,
        destGameDir: File,
        allowedNames: List<String> = REQUIRED_DDLC_RPAS
    ) {
        val canonicalDest = destGameDir.canonicalFile
        ZipInputStream(stream.buffered(65536)).use { zis ->
            val buf = ByteArray(65536)
            var entry = zis.nextEntry
            while (entry != null) {
                val name = entry.name.replace('\\', '/')
                if (!entry.isDirectory && allowedNames.any { name.endsWith("/$it") || name == it }) {
                    val baseName = File(name).name
                    val target = File(canonicalDest, baseName).canonicalFile
                    if (target.parentFile == canonicalDest) {
                        FileOutputStream(target).use { out ->
                            while (true) {
                                val n = zis.read(buf)
                                if (n <= 0) break
                                out.write(buf, 0, n)
                            }
                        }
                    }
                }
                zis.closeEntry()
                entry = zis.nextEntry
            }
        }
    }

    private fun deleteStaleRpycFiles(dir: File) {
        if (!dir.exists() || !dir.isDirectory) return
        dir.listFiles()?.forEach { f ->
            if (f.isDirectory) {
                deleteStaleRpycFiles(f)
            } else if (f.name.endsWith(".rpyc") || f.name.endsWith(".rpymc")) {
                f.delete()
            }
        }
    }

    private fun extractJnBundlePreserveUserData(assetName: String, baseDir: File) {
        val canonicalBase = baseDir.canonicalFile
        File(canonicalBase, "game/dev").deleteRecursively()
        deleteStaleRpycFiles(File(canonicalBase, "game"))
        assets.open(assetName).use { raw ->
            ZipInputStream(raw.buffered(262144)).use { zis ->
                val buf = ByteArray(262144)
                var entry = zis.nextEntry
                while (entry != null) {
                    val rel = entry.name.replace('\\', '/').trimStart('/')
                    if (rel.isNotEmpty() && !rel.contains("..")) {
                        val target = File(canonicalBase, rel)
                        val skipProtected = rel.startsWith("saves/") ||
                            rel.startsWith("log/") ||
                            (rel.startsWith("characters/") && !entry.isDirectory && target.exists())
                        if (!skipProtected) {
                            if (entry.isDirectory) {
                                target.mkdirs()
                            } else {
                                target.parentFile?.mkdirs()
                                FileOutputStream(target).buffered(262144).use { out ->
                                    while (true) {
                                        val n = zis.read(buf)
                                        if (n <= 0) break
                                        out.write(buf, 0, n)
                                    }
                                }
                            }
                        }
                    }
                    zis.closeEntry()
                    entry = zis.nextEntry
                }
            }
        }
    }

    private fun ensureCaCertBundle() {
        try {
            val certFile = File(JnBridge.getGameDir(this), "python-packages/certifi/cacert.pem")
            certFile.parentFile?.mkdirs()
            assets.open("cacert.pem").use { input ->
                FileOutputStream(certFile).use { output -> input.copyTo(output) }
            }
        } catch (_: Exception) {
        }
    }

    private fun sanitizePythonPackagesUtf8Headers() {
        val dir = File(JnBridge.getGameDir(this), "python-packages")
        if (!dir.isDirectory) return
        dir.walkTopDown()
            .filter { it.isFile && it.extension.equals("py", ignoreCase = true) }
            .forEach { file ->
                try {
                    val original = file.readText(Charsets.UTF_8)
                    val lines = original.lineSequence().toList()
                    val filtered = lines.filterNot { line ->
                        val norm = line.removePrefix("\uFEFF").trimStart().lowercase(Locale.US)
                        norm.startsWith("#") && norm.contains("coding") &&
                            (norm.contains("utf8") || norm.contains("utf-8") || norm.contains("utf_8")) &&
                            (norm.contains("coding:") || norm.contains("coding="))
                    }
                    if (filtered.size != lines.size) {
                        val sep = if (original.contains("\r\n")) "\r\n" else "\n"
                        val trailing = original.endsWith("\n")
                        file.writeText(
                            filtered.joinToString(sep) + if (trailing && filtered.isNotEmpty()) sep else "",
                            Charsets.UTF_8
                        )
                    }
                } catch (_: Exception) {
                }
            }
    }

    private enum class SetupOutcome {
        READY,
        NEED_DDLC_FILE
    }
}
