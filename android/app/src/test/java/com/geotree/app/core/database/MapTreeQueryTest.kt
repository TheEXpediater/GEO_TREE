package com.geotree.app.core.database

import java.sql.Connection
import java.sql.DriverManager
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test

/**
 * Runs the real [MAP_TREE_QUERY] on SQLite (JVM): a marker's category must come from the newest
 * assessment that actually produced a class, and nothing may erase an earlier valid result.
 */
class MapTreeQueryTest {
    private lateinit var db: Connection

    @Before
    fun setUp() {
        db = DriverManager.getConnection("jdbc:sqlite::memory:")
        db.createStatement().use { statement ->
            statement.execute(
                "CREATE TABLE trees (id TEXT PRIMARY KEY, treeCode TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0, createdAt INTEGER NOT NULL)",
            )
            statement.execute(
                "CREATE TABLE leaf_assessments (id TEXT PRIMARY KEY, treeId TEXT NOT NULL, classId TEXT, className TEXT, " +
                    "confidence REAL, status TEXT NOT NULL, createdAt INTEGER NOT NULL, completedAt INTEGER)",
            )
        }
    }

    @After
    fun tearDown() = db.close()

    private fun tree(id: String, archived: Int = 0, createdAt: Long = 0) {
        db.prepareStatement("INSERT INTO trees (id, treeCode, archived, createdAt) VALUES (?, ?, ?, ?)").use {
            it.setString(1, id)
            it.setString(2, id.uppercase())
            it.setInt(3, archived)
            it.setLong(4, createdAt)
            it.executeUpdate()
        }
    }

    private fun scan(
        id: String,
        treeId: String,
        className: String?,
        status: String,
        createdAt: Long,
        completedAt: Long? = createdAt,
    ) {
        db.prepareStatement(
            "INSERT INTO leaf_assessments (id, treeId, classId, className, confidence, status, createdAt, completedAt) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ).use {
            it.setString(1, id)
            it.setString(2, treeId)
            it.setString(3, className?.let { name -> "class-$name" })
            it.setString(4, className)
            it.setDouble(5, 0.9)
            it.setString(6, status)
            it.setLong(7, createdAt)
            if (completedAt == null) it.setNull(8, java.sql.Types.INTEGER) else it.setLong(8, completedAt)
            it.executeUpdate()
        }
    }

    /** id → (className, status, assessmentDate). */
    private fun rows(): Map<String, Triple<String?, String?, Long?>> =
        db.createStatement().use { statement ->
            statement.executeQuery(MAP_TREE_QUERY).use { result ->
                buildMap {
                    while (result.next()) {
                        val date = result.getLong("latestAssessmentAt").let { if (result.wasNull()) null else it }
                        put(
                            result.getString("id"),
                            Triple(result.getString("latestClassName"), result.getString("latestStatus"), date),
                        )
                    }
                }
            }
        }

    @Test
    fun `the newest completed assessment decides the marker`() {
        tree("T1")
        scan("a1", "T1", "Healthy", "COMPLETED", createdAt = 100)
        scan("a2", "T1", "Spotting", "COMPLETED", createdAt = 200)

        assertEquals(Triple("Spotting", "COMPLETED", 200L), rows()["T1"])
    }

    @Test
    fun `an uncertain result still classifies the tree and keeps its status`() {
        tree("T1")
        scan("a1", "T1", "Powdery Mildew", "UNCERTAIN", createdAt = 100)

        assertEquals(Triple("Powdery Mildew", "UNCERTAIN", 100L), rows()["T1"])
    }

    @Test
    fun `a newer processing or failed scan does not erase a valid result`() {
        tree("T1")
        scan("a1", "T1", "Spotting", "COMPLETED", createdAt = 100)
        scan("a2", "T1", null, "PROCESSING", createdAt = 200, completedAt = null)
        scan("a3", "T1", null, "FAILED", createdAt = 300)

        assertEquals(Triple("Spotting", "COMPLETED", 100L), rows()["T1"])
    }

    @Test
    fun `a tree with no valid result has no category and no assessment date`() {
        tree("T1")
        scan("a1", "T1", null, "FAILED", createdAt = 100)

        assertEquals(Triple(null, null, null), rows()["T1"])
    }

    @Test
    fun `an older valid result is used when the newest scan failed`() {
        tree("T1")
        scan("a1", "T1", "Healthy", "COMPLETED", createdAt = 100)
        scan("a2", "T1", "Spotting", "COMPLETED", createdAt = 200)
        scan("a3", "T1", null, "FAILED", createdAt = 300)

        assertEquals(Triple("Spotting", "COMPLETED", 200L), rows()["T1"])
    }

    @Test
    fun `the assessment date falls back to creation time for imported history`() {
        tree("T1")
        scan("a1", "T1", "Healthy", "COMPLETED", createdAt = 555, completedAt = null)

        assertEquals(Triple("Healthy", "COMPLETED", 555L), rows()["T1"])
    }

    @Test
    fun `equal timestamps are broken deterministically by id`() {
        tree("T1")
        scan("a1", "T1", "Healthy", "COMPLETED", createdAt = 100)
        scan("z9", "T1", "Spotting", "COMPLETED", createdAt = 100)

        assertEquals(Triple("Spotting", "COMPLETED", 100L), rows()["T1"])
    }

    @Test
    fun `archived trees are excluded from the map`() {
        tree("T1", archived = 1)
        scan("a1", "T1", "Healthy", "COMPLETED", createdAt = 100)

        assertNull(rows()["T1"])
    }

    @Test
    fun `a scan for another tree never colours this one`() {
        tree("T1")
        tree("T2")
        scan("a1", "T2", "Spotting", "COMPLETED", createdAt = 100)

        assertEquals(Triple(null, null, null), rows()["T1"])
        assertEquals("Spotting", rows()["T2"]?.first)
    }
}
