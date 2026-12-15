package com.geotree.app.feature.notifications

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.geotree.app.MainActivity
import com.geotree.app.R
import com.geotree.app.core.database.ReminderEntity

/**
 * Local reminder notifications (Module 3.4.17).
 *
 * Reminder times are scheduled with the device alarm clock, so they fire without a network and in
 * the phone's own time zone. The server only supplies the underlying dates; nothing here needs a
 * connection at the scheduled time.
 */
class ReminderNotifications(private val context: Context) {

    fun ensureChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val manager = context.getSystemService(NotificationManager::class.java) ?: return
        if (manager.getNotificationChannel(CHANNEL_ID) != null) return
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL_ID, "Tree reminders", NotificationManager.IMPORTANCE_DEFAULT).apply {
                description = "Scheduled inspections, pending assessments and maintenance follow-ups."
            },
        )
    }

    /** Schedules one reminder. A past date is skipped: the list still shows it. */
    fun schedule(reminder: ReminderEntity) {
        val dueAt = reminder.dueAt ?: return cancel(reminder.reminderId)
        if (dueAt <= System.currentTimeMillis()) return cancel(reminder.reminderId)
        ensureChannel()
        val manager = context.getSystemService(AlarmManager::class.java)
        val pending = alarmIntent(reminder)
        val alarmManager = manager ?: return
        try {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S || alarmManager.canScheduleExactAlarms()) {
                alarmManager.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, dueAt, pending)
            } else {
                // Without the exact-alarm permission the reminder still arrives, within the window.
                alarmManager.setWindow(AlarmManager.RTC_WAKEUP, dueAt, WINDOW_MILLIS, pending)
            }
        } catch (e: SecurityException) {
            // Older devices can refuse the exact alarm; the notification is not worth a crash.
        }
    }

    fun cancel(reminderId: String) {
        val manager = context.getSystemService(AlarmManager::class.java) ?: return
        manager.cancel(alarmIntentId(reminderId))
    }

    /** Replaces the phone's alarms with exactly the reminders the server currently reports. */
    fun scheduleAll(reminders: List<ReminderEntity>) {
        reminders.forEach(::schedule)
    }

    fun show(reminderId: String, treeId: String, treeCode: String?, title: String, message: String) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            return
        }
        ensureChannel()
        val open = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_TREE_ID, treeId)
            putExtra(EXTRA_OPEN_NOTES, true)
        }
        val contentIntent = PendingIntent.getActivity(
            context, reminderId.hashCode(), open,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_stat_reminder)
            .setContentTitle(treeCode?.let { "$title · $it" } ?: title)
            .setContentText(message)
            .setStyle(NotificationCompat.BigTextStyle().bigText(message))
            .setAutoCancel(true)
            .setContentIntent(contentIntent)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .build()
        NotificationManagerCompat.from(context).notify(reminderId.hashCode(), notification)
    }

    private fun alarmIntent(reminder: ReminderEntity): PendingIntent {
        val intent = Intent(context, ReminderAlarmReceiver::class.java).apply {
            putExtra(EXTRA_REMINDER_ID, reminder.reminderId)
            putExtra(EXTRA_TREE_ID, reminder.treeId)
            putExtra(EXTRA_TREE_CODE, reminder.treeCode)
            putExtra(EXTRA_TITLE, reminder.title)
            putExtra(EXTRA_MESSAGE, reminder.message)
        }
        return PendingIntent.getBroadcast(
            context, reminder.reminderId.hashCode(), intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    private fun alarmIntentId(reminderId: String): PendingIntent {
        val intent = Intent(context, ReminderAlarmReceiver::class.java)
        return PendingIntent.getBroadcast(
            context, reminderId.hashCode(), intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    companion object {
        const val CHANNEL_ID = "tree_reminders"
        const val EXTRA_REMINDER_ID = "reminder_id"
        const val EXTRA_TREE_ID = "tree_id"
        const val EXTRA_TREE_CODE = "tree_code"
        const val EXTRA_TITLE = "reminder_title"
        const val EXTRA_MESSAGE = "reminder_message"
        const val EXTRA_OPEN_NOTES = "open_notes"
        private const val WINDOW_MILLIS = 15 * 60 * 1000L
    }
}
