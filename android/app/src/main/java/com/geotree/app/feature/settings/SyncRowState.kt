package com.geotree.app.feature.settings

import com.geotree.app.core.design.PillTone

enum class SyncRowAction { NONE, SYNC_NOW, SIGN_IN }

/**
 * One truthful line for the Settings sync row. Work is "waiting" only when the local queues hold
 * records; "Synced" is claimed only once every queue is empty.
 */
data class SyncRowState(val label: String, val tone: PillTone, val action: SyncRowAction = SyncRowAction.NONE)

fun syncRowState(
    waiting: Int,
    hasRecords: Boolean,
    running: Boolean,
    needsSignIn: Boolean,
    online: Boolean?,
): SyncRowState = when {
    running -> SyncRowState("Syncing…", PillTone.Neutral)
    needsSignIn -> SyncRowState("Sign-in required", PillTone.Warning, SyncRowAction.SIGN_IN)
    waiting > 0 && online == false -> SyncRowState("Offline", PillTone.Warning)
    waiting > 0 -> SyncRowState("Needs sync", PillTone.Amber, SyncRowAction.SYNC_NOW)
    !hasRecords -> SyncRowState("No trees yet", PillTone.Neutral)
    else -> SyncRowState("Synced", PillTone.Good)
}
