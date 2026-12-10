package com.geotree.app.feature.locator

import androidx.compose.ui.graphics.Color
import com.geotree.app.core.database.AssessmentStatus
import com.geotree.app.core.database.MapTreeRecord
import com.geotree.app.core.database.SyncStatus
import com.geotree.app.core.database.TreeEntity
import com.geotree.app.feature.locator.map.ConditionColors
import com.geotree.app.feature.locator.map.MapCategory
import com.geotree.app.feature.locator.map.mapCategoryOf
import com.geotree.app.feature.locator.map.parseHexColor
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Module 3.4.9: marker categories derived from assessments, and the map filters. */
class MapFiltersTest {

    private val zone = ZoneId.of("Asia/Manila")

    private fun at(day: LocalDate, hour: Int = 12): Long =
        ZonedDateTime.of(day.atTime(hour, 0), zone).toInstant().toEpochMilli()

    private fun record(
        code: String,
        age: Int? = null,
        className: String? = null,
        assessmentAt: Long? = null,
        status: AssessmentStatus? = if (className != null) AssessmentStatus.COMPLETED else null,
    ) = MapTreeRecord(
        tree = TreeEntity(
            id = "id-$code",
            treeCode = code,
            localImagePath = null,
            remoteImagePath = null,
            latitude = 15.2,
            longitude = 120.7,
            accuracyMeters = 4f,
            altitudeMeters = null,
            locationCapturedAt = 0L,
            age = age,
            tasteCategory = null,
            yearlyYield = null,
            fruitQuality = null,
            notes = null,
            createdAt = 0L,
            updatedAt = 0L,
            syncStatus = SyncStatus.SYNCED,
            serverVersion = 1L,
            lastSyncError = null,
        ),
        latestClassId = "class-$className",
        latestClassName = className,
        latestConfidence = 0.9f,
        latestStatus = status,
        latestAssessmentAt = assessmentAt,
    )

    // Categories -------------------------------------------------------------------------------
    @Test
    fun `the three canonical class names map to their categories`() {
        assertEquals(MapCategory.HEALTHY, mapCategoryOf("Healthy"))
        assertEquals(MapCategory.SPOTTING, mapCategoryOf("Spotting"))
        assertEquals(MapCategory.POWDERY_MILDEW, mapCategoryOf("Powdery Mildew"))
    }

    @Test
    fun `class names are matched regardless of case, spacing or separators`() {
        assertEquals(MapCategory.POWDERY_MILDEW, mapCategoryOf("powdery_mildew"))
        assertEquals(MapCategory.POWDERY_MILDEW, mapCategoryOf("POWDERY-MILDEW"))
        assertEquals(MapCategory.HEALTHY, mapCategoryOf("  healthy "))
    }

    @Test
    fun `an unknown class or no result is a neutral unassessed marker, never Healthy`() {
        assertEquals(MapCategory.UNASSESSED, mapCategoryOf("Rust"))
        assertEquals(MapCategory.UNASSESSED, mapCategoryOf(null))
        assertEquals(MapCategory.UNASSESSED, record("GEO-TAM-001").category)
    }

    @Test
    fun `an uncertain result keeps its classification`() {
        val uncertain = record("GEO-TAM-001", className = "Spotting", status = AssessmentStatus.UNCERTAIN)
        assertEquals(MapCategory.SPOTTING, uncertain.category)
        assertEquals(AssessmentStatus.UNCERTAIN, uncertain.latestStatus)
    }

    // Defaults ---------------------------------------------------------------------------------
    @Test
    fun `every condition layer is enabled by default and nothing is filtered`() {
        val filters = MapFilters()
        assertEquals(MapCategory.entries.toSet(), filters.layers)
        assertFalse(filters.hasFilter)
        assertEquals(0, filters.activeCount)
        val all = listOf(
            record("A", className = "Healthy"),
            record("B", className = "Spotting"),
            record("C", className = "Powdery Mildew"),
            record("D"),
        )
        assertEquals(all, filterTrees(all, filters, zone))
    }

    @Test
    fun `reset restores the opening map`() {
        val filters = MapFilters(
            treeCode = "TAM", minAge = 5, maxAge = 20, fromDate = LocalDate.of(2026, 10, 1),
            includeUnknownAge = true, includeUndated = true, layers = setOf(MapCategory.SPOTTING),
        )
        assertTrue(filters.hasFilter)
        val reset = MapFilters()
        assertEquals(MapFilters(), reset)
        assertTrue(reset.layers.containsAll(MapCategory.entries))
    }

    // Tree Code ---------------------------------------------------------------------------------
    @Test
    fun `tree code search is partial and case-insensitive`() {
        val trees = listOf(record("GEO-TAM-001"), record("GEO-TAM-002"), record("PSAU-001"))
        val visible = filterTrees(trees, MapFilters(treeCode = "tam-00"), zone)
        assertEquals(listOf("GEO-TAM-001", "GEO-TAM-002"), visible.map { it.tree.treeCode })
        assertEquals(2, filterTrees(trees, MapFilters(treeCode = "Tam"), zone).size)
        assertEquals(0, filterTrees(trees, MapFilters(treeCode = "nomatch"), zone).size)
    }

    // Age -----------------------------------------------------------------------------------------
    @Test
    fun `age range is inclusive and unknown age is only included when asked`() {
        val trees = listOf(record("A", age = 4), record("B", age = 5), record("C", age = 20), record("D", age = 21), record("E", age = null))
        val filtered = filterTrees(trees, MapFilters(minAge = 5, maxAge = 20), zone)
        assertEquals(listOf("B", "C"), filtered.map { it.tree.treeCode })

        val withUnknown = filterTrees(trees, MapFilters(minAge = 5, maxAge = 20, includeUnknownAge = true), zone)
        assertEquals(listOf("B", "C", "E"), withUnknown.map { it.tree.treeCode })
    }

    @Test
    fun `trees with an unknown age are not treated as age zero`() {
        val trees = listOf(record("A", age = null), record("B", age = 0))
        assertEquals(listOf("B"), filterTrees(trees, MapFilters(minAge = 0, maxAge = 3), zone).map { it.tree.treeCode })
    }

    @Test
    fun `an impossible age range is reported instead of silently filtering`() {
        val filters = MapFilters(minAge = 20, maxAge = 5)
        assertEquals("Minimum age is above the maximum age.", filters.ageError)
        assertFalse(filters.isValid)
        assertTrue(filterTrees(listOf(record("A", age = 10)), filters, zone).isEmpty())
    }

    // Assessment date ----------------------------------------------------------------------------
    @Test
    fun `assessment date bounds are inclusive`() {
        val day = LocalDate.of(2026, 10, 8)
        val trees = listOf(
            record("BEFORE", className = "Healthy", assessmentAt = at(day.minusDays(1), 23)),
            record("FIRST", className = "Healthy", assessmentAt = at(day, 0)),
            record("LAST", className = "Healthy", assessmentAt = at(day, 23)),
            record("AFTER", className = "Healthy", assessmentAt = at(day.plusDays(1), 0)),
        )
        val filtered = filterTrees(trees, MapFilters(fromDate = day, toDate = day), zone)
        assertEquals(listOf("FIRST", "LAST"), filtered.map { it.tree.treeCode })
    }

    @Test
    fun `trees without an assessment date are excluded by a date range unless included`() {
        val day = LocalDate.of(2026, 10, 8)
        val trees = listOf(record("ASSESSED", className = "Healthy", assessmentAt = at(day)), record("NONE"))
        assertEquals(listOf("ASSESSED"), filterTrees(trees, MapFilters(fromDate = day), zone).map { it.tree.treeCode })
        assertEquals(
            listOf("ASSESSED", "NONE"),
            filterTrees(trees, MapFilters(fromDate = day, includeUndated = true), zone).map { it.tree.treeCode },
        )
    }

    @Test
    fun `an impossible date range is reported`() {
        val filters = MapFilters(fromDate = LocalDate.of(2026, 10, 9), toDate = LocalDate.of(2026, 10, 8))
        assertEquals("The start date is after the end date.", filters.dateError)
        assertFalse(filters.isValid)
    }

    // Layers and combinations ---------------------------------------------------------------------
    @Test
    fun `turning off a layer hides only that category`() {
        val trees = listOf(
            record("A", className = "Healthy"),
            record("B", className = "Spotting"),
            record("C", className = "Powdery Mildew"),
            record("D"),
        )
        val filters = MapFilters(layers = setOf(MapCategory.HEALTHY, MapCategory.SPOTTING, MapCategory.UNASSESSED))
        assertEquals(listOf("A", "B", "D"), filterTrees(trees, filters, zone).map { it.tree.treeCode })
    }

    @Test
    fun `clearing every layer shows no markers`() {
        val trees = listOf(record("A", className = "Healthy"))
        assertTrue(filterTrees(trees, MapFilters(layers = emptySet()), zone).isEmpty())
    }

    @Test
    fun `layer counts respect the other filters but not the layer toggle itself`() {
        val trees = listOf(
            record("A", age = 6, className = "Healthy"),
            record("B", age = 30, className = "Healthy"),
            record("C", age = 6, className = "Spotting"),
        )
        val counts = layerCounts(trees, MapFilters(minAge = 5, maxAge = 20, layers = setOf(MapCategory.SPOTTING)), zone)
        assertEquals(1, counts[MapCategory.HEALTHY])
        assertEquals(1, counts[MapCategory.SPOTTING])
        assertEquals(0, counts[MapCategory.POWDERY_MILDEW])
        assertEquals(0, counts[MapCategory.UNASSESSED])
    }

    @Test
    fun `all filters combine`() {
        val day = LocalDate.of(2026, 10, 8)
        val trees = listOf(
            record("GEO-TAM-001", age = 8, className = "Healthy", assessmentAt = at(day)),
            record("GEO-TAM-002", age = 8, className = "Spotting", assessmentAt = at(day)),
            record("GEO-TAM-003", age = 2, className = "Healthy", assessmentAt = at(day)),
            record("GEO-TAM-004", age = 8, className = "Healthy", assessmentAt = at(day.minusDays(30))),
            record("PSAU-001", age = 8, className = "Healthy", assessmentAt = at(day)),
        )
        val filters = MapFilters(
            treeCode = "TAM-00",
            minAge = 5,
            maxAge = 20,
            fromDate = day.minusDays(1),
            toDate = day,
            layers = setOf(MapCategory.HEALTHY, MapCategory.SPOTTING),
        )
        assertEquals(listOf("GEO-TAM-001", "GEO-TAM-002"), filterTrees(trees, filters, zone).map { it.tree.treeCode })
    }

    // Colours --------------------------------------------------------------------------------------
    @Test
    fun `default colours are green, orange and white with a dark outline for white`() {
        val colors = ConditionColors.DEFAULT
        assertEquals(Color(0xFF2E7D4F), colors[MapCategory.HEALTHY].fill)
        assertEquals(Color(0xFFE07A1F), colors[MapCategory.SPOTTING].fill)
        assertEquals(Color.White, colors[MapCategory.POWDERY_MILDEW].fill)
        assertEquals(Color(0xFF1F3D2B), colors[MapCategory.POWDERY_MILDEW].outline)
        assertEquals(Color(0xFF8A8D86), colors[MapCategory.UNASSESSED].fill)
    }

    @Test
    fun `hex parsing falls back instead of drawing an invisible marker`() {
        assertEquals(Color(0xFFE07A1F), parseHexColor("#E07A1F", Color.Black))
        assertEquals(Color(0xFFE07A1F), parseHexColor("e07a1f", Color.Black))
        assertEquals(Color.Black, parseHexColor("orange", Color.Black))
        assertEquals(Color.Black, parseHexColor(null, Color.Black))
        assertEquals(Color.Black, parseHexColor("#12345", Color.Black))
    }
}
