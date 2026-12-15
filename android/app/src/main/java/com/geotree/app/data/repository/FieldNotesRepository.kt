package com.geotree.app.data.repository

import com.geotree.app.core.database.FieldNoteEntity
import com.geotree.app.core.database.FieldNotesDao
import com.geotree.app.core.database.MaintenancePlanEntity
import com.geotree.app.core.database.PendingMaintenanceEntity
import com.geotree.app.core.database.ReminderEntity
import com.geotree.app.data.remote.GeoTreeApi
import com.geotree.app.data.remote.GeoTreeJson
import com.geotree.app.data.remote.MaintenancePlanDto
import com.geotree.app.data.remote.NoteCreateRequestDto
import com.geotree.app.data.remote.TaskUpdateRequestDto
import com.geotree.app.data.remote.TreeMaintenanceDto
import com.geotree.app.feature.notifications.ReminderNotifications
import java.time.Instant
import java.time.OffsetDateTime
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.json.Json

/**
 * Field notes, maintenance checklists and reminders on the phone (Modules 3.4.16 / 3.4.17).
 *
 * Read path: the server's copy is cached in Room, so the Notes screen works offline.
 * Write path: a note or a completed item is stored locally first and put in an outbox. The outbox
 * is flushed on the next sync; a note carries its local id as `mobileSyncId`, so a retried upload is
 * stored once. A failed upload never deletes the local record.
 */
class FieldNotesRepository(
    private val dao: FieldNotesDao,
    private val api: suspend () -> GeoTreeApi,
    private val notifications: ReminderNotifications,
    private val json: Json = GeoTreeJson,
    private val clock: () -> Long = System::currentTimeMillis,
    private val newId: () -> String = { UUID.randomUUID().toString() },
    private val currentUserName: suspend () -> String? = { null },
) {
    fun observePlans(treeId: String): Flow<List<MaintenancePlanEntity>> = dao.observePlans(treeId)

    fun observeNotes(treeId: String): Flow<List<FieldNoteEntity>> = dao.observeNotes(treeId)

    suspend fun pendingCount(): Int = dao.pendingCount()

    /** Pulls this tree's checklists and notes from the server. Offline errors leave the cache alone. */
    suspend fun refreshTree(treeId: String) {
        val dto = api().treeMaintenance(treeId)
        persist(dto)
    }

    private suspend fun persist(dto: TreeMaintenanceDto) {
        val now = clock()
        dao.upsertPlans(
            dto.plans.map {
                MaintenancePlanEntity(
                    planId = it.id,
                    treeId = it.treeId,
                    title = it.title,
                    source = it.source,
                    assessmentId = it.assessmentId,
                    payloadJson = json.encodeToString(MaintenancePlanDto.serializer(), it),
                    updatedAt = now,
                )
            },
        )
        dao.prunePlans(dto.treeId, dto.plans.map { it.id }.ifEmpty { listOf("") })
        // Local notes that are not uploaded yet must survive the server refresh.
        val unsynced = dao.notes(dto.treeId).filter { it.syncStatus != SYNCED }
        val remoteIds = dto.notes.map { it.id }.toSet()
        dao.upsertNotes(
            dto.notes.map { note ->
                FieldNoteEntity(
                    noteId = note.id,
                    treeId = note.treeId,
                    content = note.content,
                    authorName = note.authorName ?: note.authorEmail,
                    createdAt = parseMillis(note.createdAt) ?: now,
                    syncStatus = SYNCED,
                    lastError = null,
                )
            } + unsynced.filter { it.noteId !in remoteIds },
        )
        dao.pruneSyncedNotes(dto.treeId, remoteIds.toList().ifEmpty { listOf("") })
    }

    /** Stores a note locally first, then tries to upload it. Returns the local error, if any. */
    suspend fun addNote(treeId: String, content: String): String? {
        val text = content.trim()
        if (text.isEmpty()) return "Write something in the note first."
        val now = clock()
        val noteId = newId()
        dao.upsertNotes(
            listOf(FieldNoteEntity(noteId, treeId, text, currentUserName(), now, PENDING, null)),
        )
        dao.addOutbox(
            PendingMaintenanceEntity(
                id = noteId, kind = KIND_NOTE, treeId = treeId, planId = null, taskId = null,
                payloadJson = json.encodeToString(
                    NoteCreateRequestDto.serializer(),
                    NoteCreateRequestDto(content = text, mobileSyncId = noteId),
                ),
                createdAt = now,
            ),
        )
        return flush()
    }

    /** Updates a checklist item locally first, then tries to upload the change. */
    suspend fun updateTask(planId: String, taskId: String, status: String, note: String?): String? {
        val plan = dao.plan(planId) ?: return "This checklist is not on the device."
        val decoded = runCatching { json.decodeFromString(MaintenancePlanDto.serializer(), plan.payloadJson) }.getOrNull()
            ?: return "This checklist could not be read."
        val now = clock()
        val isoNow = Instant.ofEpochMilli(now).toString()
        val actor = currentUserName()
        val completed = status == "COMPLETED"
        val updated = decoded.copy(
            items = decoded.items.map {
                if (it.taskId != taskId) it
                else it.copy(
                    status = status,
                    completionNote = note ?: it.completionNote,
                    completedByName = if (completed) actor ?: it.completedByName else null,
                    completedAt = if (completed) it.completedAt ?: isoNow else null,
                    updatedByName = actor ?: it.updatedByName,
                    updatedAt = isoNow,
                )
            },
        )
        dao.upsertPlans(
            listOf(
                plan.copy(
                    payloadJson = json.encodeToString(MaintenancePlanDto.serializer(), updated),
                    updatedAt = now,
                ),
            ),
        )
        dao.addOutbox(
            PendingMaintenanceEntity(
                id = newId(), kind = KIND_TASK, treeId = plan.treeId, planId = planId, taskId = taskId,
                payloadJson = json.encodeToString(
                    TaskUpdateRequestDto.serializer(),
                    TaskUpdateRequestDto(status = status, completionNote = note),
                ),
                createdAt = now,
            ),
        )
        val error = flush()
        if (error == null) {
            // Pull the authoritative completion user and timestamp recorded by the server.
            try { refreshTree(plan.treeId) } catch (e: CancellationException) { throw e } catch (_: Exception) { }
        }
        return error
    }

    /** Uploads queued changes in order. Stops at the first failure and keeps the rest queued. */
    suspend fun flush(): String? {
        val client = try {
            api()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            return e.message ?: "No connection"
        }
        for (entry in dao.outbox()) {
            try {
                when (entry.kind) {
                    KIND_NOTE -> {
                        val body = json.decodeFromString(NoteCreateRequestDto.serializer(), entry.payloadJson)
                        val saved = client.createMaintenanceNote(entry.treeId, body)
                        // Replace the local temporary id with the server id so a later refresh or retry
                        // shows exactly one note and keeps the author and timestamp the server recorded.
                        dao.deleteNote(entry.id)
                        dao.upsertNotes(
                            listOf(
                                FieldNoteEntity(
                                    noteId = saved.id,
                                    treeId = saved.treeId.ifBlank { entry.treeId },
                                    content = saved.content,
                                    authorName = saved.authorName ?: saved.authorEmail ?: currentUserName(),
                                    createdAt = parseMillis(saved.createdAt) ?: clock(),
                                    syncStatus = SYNCED,
                                    lastError = null,
                                ),
                            ),
                        )
                    }
                    KIND_TASK -> {
                        val body = json.decodeFromString(TaskUpdateRequestDto.serializer(), entry.payloadJson)
                        client.updateMaintenanceItem(entry.planId.orEmpty(), entry.taskId.orEmpty(), body)
                    }
                }
                dao.deleteOutbox(entry.id)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val reason = e.message ?: "Upload failed"
                dao.failOutbox(entry.id, reason)
                if (entry.kind == KIND_NOTE) dao.markNoteFailed(entry.id, reason)
                return reason
            }
        }
        return null
    }

    /**
     * Called after a successful sync: uploads queued work, refreshes reminders and schedules the
     * local notifications. A server error leaves the saved reminders and their alarms in place.
     */
    suspend fun syncWithServer() {
        flush()
        val reminders = api().reminders()
        val rows = reminders.items.map {
            ReminderEntity(
                reminderId = it.id, category = it.category, title = it.title, message = it.message,
                treeId = it.treeId, treeCode = it.treeCode, dueAt = parseMillis(it.dueAt),
                scheduled = it.scheduled && it.dueAt != null,
            )
        }
        dao.upsertReminders(rows)
        dao.pruneReminders(rows.map { it.reminderId }.ifEmpty { listOf("") })
        notifications.scheduleAll(rows.filter { it.dueAt != null })
        // Keep the cached checklists of recently used trees current while the connection is up.
        dao.cachedTreeIds().take(MAX_CACHED_TREES).forEach { treeId ->
            runCatching { refreshTree(treeId) }
        }
    }

    /** After a reboot or an app update the alarms are gone; the saved reminders rebuild them. */
    suspend fun rescheduleSavedReminders() {
        notifications.scheduleAll(dao.reminders().filter { it.dueAt != null })
    }

    private fun parseMillis(value: String?): Long? =
        value?.let { runCatching { OffsetDateTime.parse(it).toInstant().toEpochMilli() }.getOrNull() }

    companion object {
        const val PENDING = "PENDING"
        const val SYNCED = "SYNCED"
        const val FAILED = "FAILED"
        private const val KIND_NOTE = "NOTE_CREATE"
        private const val KIND_TASK = "TASK_UPDATE"
        private const val MAX_CACHED_TREES = 10
    }
}

/** Convenience for the Notes screen: the parsed plan of a cached row. */
fun MaintenancePlanEntity.decodePlan(json: Json = GeoTreeJson): MaintenancePlanDto? =
    runCatching { json.decodeFromString(MaintenancePlanDto.serializer(), payloadJson) }.getOrNull()
