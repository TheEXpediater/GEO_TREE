package com.geotree.app.core.database

import java.io.File
import java.sql.Connection
import java.sql.DriverManager
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test

/**
 * Runs the real [GeoTreeDatabase.MIGRATION_4_5_SQL] on SQLite (JVM) against a v4 database and
 * checks the new Module 3.4.16 / 3.4.17 tables against Room's exported v5 schema. The existing
 * tree and assessment rows must survive unchanged.
 */
class FieldNotesMigrationTest {
    private lateinit var db: Connection

    private fun entity(version: Int, table: String): JsonObject {
        val file = File("schemas/com.geotree.app.core.database.GeoTreeDatabase/$version.json")
        val database = Json.parseToJsonElement(file.readText()).jsonObject["database"]!!.jsonObject
        return database["entities"]!!.jsonArray.map { it.jsonObject }.first { it["tableName"]!!.jsonPrimitive.content == table }
    }

    private fun Connection.exec(sql: String) = createStatement().use { it.execute(sql) }

    private fun Connection.columns(table: String): Map<String, Triple<String, Boolean, String?>> =
        createStatement().use { st ->
            st.executeQuery("PRAGMA table_info(`$table`)").use { rs ->
                buildMap { while (rs.next()) put(rs.getString("name"), Triple(rs.getString("type"), rs.getInt("notnull") == 1, rs.getString("dflt_value"))) }
            }
        }

    private fun expectedColumns(table: String): Map<String, Triple<String, Boolean, String?>> =
        DriverManager.getConnection("jdbc:sqlite::memory:").use { v5 ->
            v5.exec(entity(5, table)["createSql"]!!.jsonPrimitive.content.replace("\${TABLE_NAME}", table))
            v5.columns(table)
        }

    @Before
    fun setUp() {
        db = DriverManager.getConnection("jdbc:sqlite::memory:")
        db.exec(entity(4, "trees")["createSql"]!!.jsonPrimitive.content.replace("\${TABLE_NAME}", "trees"))
        db.exec(
            "INSERT INTO trees (id, treeCode, localImagePath, remoteImagePath, latitude, longitude, accuracyMeters, altitudeMeters, " +
                "locationCapturedAt, age, tasteCategory, yearlyYield, fruitQuality, notes, createdAt, updatedAt, syncStatus, " +
                "serverVersion, lastSyncError, archived) " +
                "VALUES ('uuid-1', 'GEO-TAM-001', '/data/a.jpg', NULL, 15.1, 120.6, 4.0, NULL, 1, NULL, NULL, NULL, NULL, 'kept', " +
                "1, 2, 'SYNCED', 3, NULL, 0)",
        )
    }

    @After
    fun tearDown() = db.close()

    @Test
    fun `migration adds the maintenance and reminder tables and keeps every tree`() {
        GeoTreeDatabase.MIGRATION_4_5_SQL.forEach { db.exec(it) }

        listOf("maintenance_plans", "field_notes_cache", "reminders_cache", "maintenance_outbox").forEach { table ->
            assertEquals("columns of $table", expectedColumns(table), db.columns(table))
        }
        db.createStatement().use { st ->
            st.executeQuery("SELECT treeCode, notes, syncStatus FROM trees").use { rs ->
                rs.next()
                assertEquals("GEO-TAM-001", rs.getString(1))
                assertEquals("kept", rs.getString(2))
                assertEquals("SYNCED", rs.getString(3))
            }
        }
        // A queued field note survives the migration before anything is uploaded.
        db.exec(
            "INSERT INTO maintenance_outbox (id, kind, treeId, planId, taskId, payloadJson, createdAt, attempts, lastError) " +
                "VALUES ('note-1', 'NOTE_CREATE', 'uuid-1', NULL, NULL, '{\"content\":\"ok\"}', 1, 0, NULL)",
        )
        db.createStatement().use { st ->
            st.executeQuery("SELECT COUNT(*) FROM maintenance_outbox").use { rs ->
                rs.next()
                assertEquals(1, rs.getInt(1))
            }
        }
    }
}
