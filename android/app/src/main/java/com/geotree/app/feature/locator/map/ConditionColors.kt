package com.geotree.app.feature.locator.map

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb

/**
 * The four marker categories of the field map.
 *
 * Three are the canonical leaf conditions; the fourth is everything else — a tree with no valid
 * assessment, or a class this build does not recognise. It is deliberately neutral: an unassessed
 * tree is never drawn as Healthy. The category is always derived from the latest assessment.
 */
enum class MapCategory(val key: String, val label: String) {
    HEALTHY("healthy", "Healthy"),
    SPOTTING("spotting", "Spotting"),
    POWDERY_MILDEW("powdery_mildew", "Powdery Mildew"),
    UNASSESSED("unassessed", "Unassessed");

    companion object {
        /** The three configurable conditions, in canonical order. */
        val conditions: List<MapCategory> get() = listOf(HEALTHY, SPOTTING, POWDERY_MILDEW)

        fun ofClassKey(key: String?): MapCategory = entries.firstOrNull { it.key == key } ?: UNASSESSED
    }
}

/**
 * Canonical category for a classifier class name. Normalises case, spaces, hyphens and
 * underscores, so "Powdery Mildew" and "powdery_mildew" agree. Anything else is UNASSESSED
 * (neutral) rather than a guess.
 */
fun mapCategoryOf(className: String?): MapCategory {
    val key = className?.trim()?.lowercase()?.replace(Regex("[^a-z0-9]+"), "_")?.trim('_') ?: return MapCategory.UNASSESSED
    return when (key) {
        "healthy" -> MapCategory.HEALTHY
        "spotting" -> MapCategory.SPOTTING
        "powdery_mildew", "powderymildew" -> MapCategory.POWDERY_MILDEW
        else -> MapCategory.UNASSESSED
    }
}

/** Fill and outline of a map marker. */
data class ConditionSwatch(val fill: Color, val outline: Color) {
    val fillArgb: Int get() = fill.toArgb()
    val outlineArgb: Int get() = outline.toArgb()
}

/**
 * Marker colours by category. The three conditions come from the Admin configuration (cached
 * locally, so the map works offline); UNASSESSED is a fixed neutral grey.
 */
data class ConditionColors(val swatches: Map<MapCategory, ConditionSwatch>) {
    operator fun get(category: MapCategory): ConditionSwatch = swatches[category] ?: DEFAULT[category] ?: NEUTRAL

    companion object {
        /** Applies when the server has never supplied a saved configuration. */
        val DEFAULT = ConditionColors(
            mapOf(
                MapCategory.HEALTHY to ConditionSwatch(Color(0xFF2E7D4F), Color.White),
                MapCategory.SPOTTING to ConditionSwatch(Color(0xFFE07A1F), Color.White),
                // White fill needs a dark outline to stay visible on light map tiles.
                MapCategory.POWDERY_MILDEW to ConditionSwatch(Color.White, Color(0xFF1F3D2B)),
                MapCategory.UNASSESSED to ConditionSwatch(Color(0xFF8A8D86), Color.White),
            ),
        )

        private val NEUTRAL = ConditionSwatch(Color(0xFF8A8D86), Color.White)
    }
}

/** `#RRGGBB` or `#AARRGGBB`; anything else falls back instead of drawing an invisible marker. */
fun parseHexColor(value: String?, fallback: Color): Color {
    val hex = value?.trim()?.removePrefix("#") ?: return fallback
    if (hex.length != 6 && hex.length != 8) return fallback
    val parsed = hex.toLongOrNull(16) ?: return fallback
    val argb = if (hex.length == 6) parsed or 0xFF000000L else parsed
    return Color(argb.toInt())
}
