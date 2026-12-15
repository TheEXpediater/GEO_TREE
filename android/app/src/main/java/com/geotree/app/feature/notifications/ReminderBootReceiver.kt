package com.geotree.app.feature.notifications

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.geotree.app.GeoTreeApplication
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Android drops every alarm when the phone restarts or the app is updated. The reminder dates are
 * still in Room, so they are scheduled again here without any network access.
 */
class ReminderBootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_BOOT_COMPLETED && intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
        val app = context.applicationContext as? GeoTreeApplication ?: return
        val pending = goAsync()
        CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
            try {
                app.container.reminderNotifications.ensureChannel()
                app.container.fieldNotesRepository.rescheduleSavedReminders()
            } finally {
                pending.finish()
            }
        }
    }
}
