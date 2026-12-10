package com.geotree.app.feature.locator

import com.geotree.app.core.database.MapTreeRecord
import com.geotree.app.feature.locator.map.MapCategory
import com.geotree.app.feature.locator.map.mapCategoryOf
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

/** The category a tree marker is drawn in: derived from its latest valid assessment, never stored. */
val MapTreeRecord.category: MapCategory get() = mapCategoryOf(latestClassName)

/**
 * The map's filter state (Module 3.4.9).
 *
 * Every value starts unfiltered: all four condition layers are on, no Tree Code, no age bounds and
 * no date range, so opening the map never hides a tree. Null age and a missing assessment date are
 * *absent evidence*, not zero — they are only included when the user opts in, and only while the
 * matching filter is actually set.
 */
data class MapFilters(
    val treeCode: String = "",
    val minAge: Int? = null,
    val maxAge: Int? = null,
    val includeUnknownAge: Boolean = false,
    val fromDate: LocalDate? = null,
    val toDate: LocalDate? = null,
    val includeUndated: Boolean = false,
    val layers: Set<MapCategory> = MapCategory.entries.toSet(),
) {
    val ageFiltered: Boolean get() = minAge != null || maxAge != null
    val dateFiltered: Boolean get() = fromDate != null || toDate != null
    val codeFiltered: Boolean get() = treeCode.isNotBlank()

    /** Shown instead of filtering when the range is impossible; the map keeps showing everything. */
    val ageError: String?
        get() = if (minAge != null && maxAge != null && minAge > maxAge) "Minimum age is above the maximum age." else null

    val dateError: String?
        get() = if (fromDate != null && toDate != null && fromDate.isAfter(toDate)) "The start date is after the end date." else null

    val isValid: Boolean get() = ageError == null && dateError == null

    /** True when anything narrows the map (used for the "filters applied" hint). */
    val hasFilter: Boolean
        get() = codeFiltered || ageFiltered || dateFiltered || layers.size != MapCategory.entries.size

    /** Number of active filters, for the badge on the Filter button. */
    val activeCount: Int
        get() = listOf(codeFiltered, ageFiltered, dateFiltered, layers.size != MapCategory.entries.size).count { it }

    /** True when [record] satisfies every active filter, including the selected layers. */
    fun matches(record: MapTreeRecord, zone: ZoneId = ZoneId.systemDefault()): Boolean {
        if (!isValid) return false
        if (record.category !in layers) return false
        if (codeFiltered && !record.tree.treeCode.contains(treeCode.trim(), ignoreCase = true)) return false
        if (ageFiltered && !matchesAge(record)) return false
        if (dateFiltered && !matchesDate(record, zone)) return false
        return true
    }

    private fun matchesAge(record: MapTreeRecord): Boolean {
        val age = record.tree.age
        if (age == null) return includeUnknownAge
        if (minAge != null && age < minAge) return false
        if (maxAge != null && age > maxAge) return false
        return true
    }

    private fun matchesDate(record: MapTreeRecord, zone: ZoneId): Boolean {
        val at = record.latestAssessmentAt ?: return includeUndated
        val day = Instant.ofEpochMilli(at).atZone(zone).toLocalDate()
        if (fromDate != null && day.isBefore(fromDate)) return false
        if (toDate != null && day.isAfter(toDate)) return false
        return true
    }
}

/** Records visible under [filters]. An invalid range shows nothing rather than a misleading subset. */
fun filterTrees(records: List<MapTreeRecord>, filters: MapFilters, zone: ZoneId = ZoneId.systemDefault()): List<MapTreeRecord> =
    if (!filters.isValid) emptyList() else records.filter { it.category in filters.layers && matchesExceptLayers(it, filters, zone) }

/** Per-category counts for the layer rows: every other active filter applies, the layers do not. */
fun layerCounts(records: List<MapTreeRecord>, filters: MapFilters, zone: ZoneId = ZoneId.systemDefault()): Map<MapCategory, Int> {
    if (!filters.isValid) return MapCategory.entries.associateWith { 0 }
    return MapCategory.entries.associateWith { category ->
        records.count { it.category == category && matchesExceptLayers(it, filters, zone) }
    }
}

/** Counts for the whole unfiltered dataset, used to explain "0 of N trees". */
fun categoryCounts(records: List<MapTreeRecord>): Map<MapCategory, Int> =
    MapCategory.entries.associateWith { category -> records.count { it.category == category } }

private fun matchesExceptLayers(record: MapTreeRecord, filters: MapFilters, zone: ZoneId): Boolean =
    filters.copy(layers = MapCategory.entries.toSet()).matches(record, zone)
