package com.geotree.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import androidx.core.content.ContextCompat
import com.geotree.app.core.design.GeoTreeTheme
import com.geotree.app.feature.notifications.PendingDeepLink
import com.geotree.app.feature.notifications.ReminderNotifications

class MainActivity : ComponentActivity() {
    private val notificationPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    @OptIn(ExperimentalComposeUiApi::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        handleReminderIntent(intent)
        requestNotificationPermission()
        setContent {
            GeoTreeTheme {
                // Exposes test tags to UI Automator for emulator smoke tests.
                GeoTreeNavHost(Modifier.semantics { testTagsAsResourceId = true })
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleReminderIntent(intent)
    }

    /** A reminder notification carries the tree it belongs to; the navigation host opens it. */
    private fun handleReminderIntent(intent: Intent?) {
        val treeId = intent?.getStringExtra(ReminderNotifications.EXTRA_TREE_ID) ?: return
        PendingDeepLink.post(treeId, intent.getBooleanExtra(ReminderNotifications.EXTRA_OPEN_NOTES, false))
        intent.removeExtra(ReminderNotifications.EXTRA_TREE_ID)
    }

    /** Android 13+ needs the user's permission before a reminder can be shown. */
    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return
        val granted = ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        if (!granted) notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
    }
}
