package com.geotree.app.feature.notifications

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.geotree.app.GeoTreeApplication

/** Fires at the scheduled local time and shows the reminder. Works with no network. */
class ReminderAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val reminderId = intent.getStringExtra(ReminderNotifications.EXTRA_REMINDER_ID) ?: return
        val treeId = intent.getStringExtra(ReminderNotifications.EXTRA_TREE_ID) ?: return
        val app = context.applicationContext as? GeoTreeApplication ?: return
        app.container.reminderNotifications.show(
            reminderId = reminderId,
            treeId = treeId,
            treeCode = intent.getStringExtra(ReminderNotifications.EXTRA_TREE_CODE),
            title = intent.getStringExtra(ReminderNotifications.EXTRA_TITLE) ?: "Tree reminder",
            message = intent.getStringExtra(ReminderNotifications.EXTRA_MESSAGE).orEmpty(),
        )
    }
}
