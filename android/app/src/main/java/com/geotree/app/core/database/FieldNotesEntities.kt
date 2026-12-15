package com.geotree.app.core.database

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

/**
 * Module 3.4.16/3.4.17 local storage.
 *
 * The server owns the maintenance plans and field notes. The phone keeps a copy so the Notes screen
 * and the reminders still work offline, and an outbox so a completed item or a new observation is
 * sent when the connection returns. Nothing here replaces the trees or leaf-assessment tables.
 */
@Entity(tableName = "maintenance_plans", indices = [Index("treeId")])
data class MaintenancePlanEntity(
    @PrimaryKey val planId: String,
    val treeId: String,
    val title: String,
    val source: String,
    val assessmentId: String?,
    val payloadJson: String,
    val updatedAt: Long,
)

@Entity(tableName = "field_notes_cache", indices = [Index("treeId")])
data class FieldNoteEntity(
    @PrimaryKey val noteId: String,
    val treeId: String,
    val content: String,
    val authorName: String?,
    val createdAt: Long,
    /** PENDING / SYNCED / FAILED — the server accepted the note or not. */
    val syncStatus: String,
    val lastError: String?,
)

@Entity(tableName = "reminders_cache")
data class ReminderEntity(
    @PrimaryKey val reminderId: String,
    val category: String,
    val title: String,
    val message: String,
    val treeId: String,
    val treeCode: String?,
    val dueAt: Long?,
    val scheduled: Boolean,
)

@Entity(tableName = "maintenance_outbox")
data class PendingMaintenanceEntity(
    @PrimaryKey val id: String,
    /** NOTE_CREATE or TASK_UPDATE */
    val kind: String,
    val treeId: String,
    val planId: String?,
    val taskId: String?,
    val payloadJson: String,
    val createdAt: Long,
    val attempts: Int = 0,
    val lastError: String? = null,
)

@Dao
interface FieldNotesDao {
    @Query("SELECT * FROM maintenance_plans WHERE treeId = :treeId ORDER BY updatedAt DESC")
    fun observePlans(treeId: String): Flow<List<MaintenancePlanEntity>>

    @Query("SELECT * FROM field_notes_cache WHERE treeId = :treeId ORDER BY createdAt DESC")
    fun observeNotes(treeId: String): Flow<List<FieldNoteEntity>>

    @Query("SELECT * FROM maintenance_plans WHERE planId = :planId")
    suspend fun plan(planId: String): MaintenancePlanEntity?

    @Query("SELECT DISTINCT treeId FROM maintenance_plans UNION SELECT DISTINCT treeId FROM field_notes_cache")
    suspend fun cachedTreeIds(): List<String>

    @Upsert
    suspend fun upsertPlans(rows: List<MaintenancePlanEntity>)

    @Query("DELETE FROM maintenance_plans WHERE treeId = :treeId AND planId NOT IN (:keepIds)")
    suspend fun prunePlans(treeId: String, keepIds: List<String>)

    @Query("SELECT * FROM field_notes_cache WHERE treeId = :treeId")
    suspend fun notes(treeId: String): List<FieldNoteEntity>

    @Upsert
    suspend fun upsertNotes(rows: List<FieldNoteEntity>)

    @Query("DELETE FROM field_notes_cache WHERE noteId = :noteId")
    suspend fun deleteNote(noteId: String)

    @Query("DELETE FROM field_notes_cache WHERE treeId = :treeId AND syncStatus = 'SYNCED' AND noteId NOT IN (:keepIds)")
    suspend fun pruneSyncedNotes(treeId: String, keepIds: List<String>)

    @Query("UPDATE field_notes_cache SET syncStatus = 'SYNCED', content = :content, lastError = NULL WHERE noteId = :noteId")
    suspend fun markNoteSynced(noteId: String, content: String)

    @Query("UPDATE field_notes_cache SET syncStatus = 'FAILED', lastError = :error WHERE noteId = :noteId")
    suspend fun markNoteFailed(noteId: String, error: String?)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun addOutbox(entry: PendingMaintenanceEntity)

    @Query("SELECT * FROM maintenance_outbox ORDER BY createdAt ASC LIMIT :limit")
    suspend fun outbox(limit: Int = 50): List<PendingMaintenanceEntity>

    @Query("DELETE FROM maintenance_outbox WHERE id = :id")
    suspend fun deleteOutbox(id: String)

    @Query("UPDATE maintenance_outbox SET attempts = attempts + 1, lastError = :error WHERE id = :id")
    suspend fun failOutbox(id: String, error: String?)

    @Query("SELECT COUNT(*) FROM maintenance_outbox")
    suspend fun pendingCount(): Int

    @Upsert
    suspend fun upsertReminders(rows: List<ReminderEntity>)

    @Query("SELECT * FROM reminders_cache")
    suspend fun reminders(): List<ReminderEntity>

    @Query("DELETE FROM reminders_cache WHERE reminderId NOT IN (:keep)")
    suspend fun pruneReminders(keep: List<String>)
}
