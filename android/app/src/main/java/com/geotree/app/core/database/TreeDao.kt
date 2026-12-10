package com.geotree.app.core.database

import androidx.room.Dao
import androidx.room.Embedded
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

/**
 * A map-ready tree: the record plus the newest assessment that actually produced a class.
 *
 * The assessment is derived by the query, never stored on the tree. Older PROCESSING or FAILED
 * scans are skipped entirely, so they can never erase a valid classification, and
 * [latestAssessmentAt] is the assessment date (completion time, falling back to creation time for
 * imported history). All fields are null when the tree has no valid assessment yet.
 */
data class MapTreeRecord(
    @Embedded val tree: TreeEntity,
    val latestClassId: String?,
    val latestClassName: String?,
    val latestConfidence: Float?,
    val latestStatus: AssessmentStatus?,
    val latestAssessmentAt: Long?,
)

/**
 * The map query, kept as one constant so [MapTreeQueryTest] can run the exact SQL on SQLite.
 * Only COMPLETED/UNCERTAIN rows are candidates, and id breaks createdAt ties deterministically.
 */
const val MAP_TREE_QUERY = """
    SELECT trees.*,
        latest.classId AS latestClassId,
        latest.className AS latestClassName,
        latest.confidence AS latestConfidence,
        latest.status AS latestStatus,
        COALESCE(latest.completedAt, latest.createdAt) AS latestAssessmentAt
    FROM trees
    LEFT JOIN leaf_assessments AS latest ON latest.id = (
        SELECT candidate.id FROM leaf_assessments AS candidate
        WHERE candidate.treeId = trees.id AND candidate.status IN ('COMPLETED', 'UNCERTAIN')
        ORDER BY candidate.createdAt DESC, candidate.id DESC
        LIMIT 1
    )
    WHERE trees.archived = 0
    ORDER BY trees.createdAt DESC
"""

@Dao
interface TreeDao {
    /** Active trees only; trees archived on the web are hidden (still stored, still sync). */
    @Query("SELECT * FROM trees WHERE archived = 0 ORDER BY createdAt DESC")
    fun observeAll(): Flow<List<TreeEntity>>

    /**
     * Active trees with their latest valid assessment, in one query (no flow per tree).
     * COMPLETED and UNCERTAIN both carry a class; the newest of those wins, with id as the
     * deterministic tie-breaker. A newer PROCESSING/FAILED row is ignored by the filter.
     */
    @Query(MAP_TREE_QUERY)
    fun observeMapTrees(): Flow<List<MapTreeRecord>>

    @Query("SELECT * FROM trees WHERE id = :id")
    fun observeById(id: String): Flow<TreeEntity?>

    @Query("SELECT syncStatus, COUNT(*) AS count FROM trees WHERE archived = 0 GROUP BY syncStatus")
    fun observeStatusCounts(): Flow<List<SyncStatusCount>>

    @Query("SELECT COUNT(*) FROM trees")
    suspend fun count(): Int

    @Query("SELECT * FROM trees WHERE id = :id")
    suspend fun getById(id: String): TreeEntity?

    @Query("SELECT * FROM trees WHERE treeCode = :treeCode LIMIT 1")
    suspend fun getByTreeCode(treeCode: String): TreeEntity?

    @Query("SELECT * FROM trees WHERE syncStatus IN ('PENDING', 'FAILED') ORDER BY createdAt ASC")
    suspend fun getUnsynced(): List<TreeEntity>

    /** Fails with a constraint error if the id or Tree Code already exists. */
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(tree: TreeEntity)

    @Update
    suspend fun update(tree: TreeEntity)

    /** Updates by primary key or inserts. Still fails if another tree owns the Tree Code. */
    @Upsert
    suspend fun upsert(tree: TreeEntity)

    @Query("UPDATE trees SET syncStatus = :status, lastSyncError = :error WHERE id = :id")
    suspend fun setSyncStatus(id: String, status: SyncStatus, error: String?)

    /**
     * Marks SYNCED only if the row was not edited while the upload was in flight.
     * Returns the number of rows updated (0 means a newer local edit is still pending).
     */
    @Query(
        """
        UPDATE trees SET syncStatus = 'SYNCED', serverVersion = :serverVersion,
            remoteImagePath = :remoteImagePath, lastSyncError = NULL
        WHERE id = :id AND updatedAt = :expectedUpdatedAt
        """,
    )
    suspend fun markSynced(id: String, expectedUpdatedAt: Long, serverVersion: Long, remoteImagePath: String?): Int

    /** A sync interrupted by process death leaves rows SYNCING; make them eligible again. */
    @Query("UPDATE trees SET syncStatus = 'PENDING' WHERE syncStatus = 'SYNCING'")
    suspend fun resetInterruptedSyncs(): Int
}
