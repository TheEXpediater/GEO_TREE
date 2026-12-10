package com.geotree.app.feature.locator.map

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import com.geotree.app.data.remote.ConditionStyleDto
import java.io.IOException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

/**
 * The last known marker colours, persisted on the device.
 *
 * The map must open instantly and work without a reachable backend, so colours are read from here
 * first (defaults when nothing was ever saved) and only replaced by a complete, successful server
 * response. A failed request never removes a marker or resets a colour.
 */
class ConditionStyleStore(private val dataStore: DataStore<Preferences>) {

    val colors: Flow<ConditionColors> = dataStore.data
        .catch { cause -> if (cause is IOException) emit(emptyPreferences()) else throw cause }
        .map { preferences -> decode(preferences[STYLES]) }

    /**
     * Persists a server response. Only a response that carries all three conditions with a usable
     * colour replaces the cache; a partial or malformed payload leaves the last valid one in place.
     */
    suspend fun save(items: List<ConditionStyleDto>): Boolean {
        val cached = MapCategory.conditions.mapNotNull { category ->
            val item = items.firstOrNull { it.classKey == category.key } ?: return@mapNotNull null
            val fill = item.hexColor?.takeIf(::isHex) ?: return@mapNotNull null
            val outline = item.outlineHex?.takeIf(::isHex) ?: "#FFFFFF"
            CachedStyle(category.key, fill, outline)
        }
        if (cached.size != MapCategory.conditions.size) return false
        val text = json.encodeToString(cached)
        dataStore.edit { it[STYLES] = text }
        return true
    }

    private fun decode(text: String?): ConditionColors {
        if (text == null) return ConditionColors.DEFAULT
        val cached = runCatching { json.decodeFromString<List<CachedStyle>>(text) }.getOrNull()
            ?: return ConditionColors.DEFAULT
        val merged = ConditionColors.DEFAULT.swatches.toMutableMap()
        for (entry in cached) {
            val category = MapCategory.conditions.firstOrNull { it.key == entry.classKey } ?: continue
            val fallback = ConditionColors.DEFAULT[category]
            merged[category] = ConditionSwatch(
                parseHexColor(entry.fill, fallback.fill),
                parseHexColor(entry.outline, fallback.outline),
            )
        }
        return ConditionColors(merged)
    }

    private fun isHex(value: String): Boolean {
        val hex = value.removePrefix("#")
        return (hex.length == 6 || hex.length == 8) && hex.all { it.isDigit() || it.lowercaseChar() in 'a'..'f' }
    }

    @Serializable
    private data class CachedStyle(val classKey: String, val fill: String, val outline: String)

    private companion object {
        val STYLES = stringPreferencesKey("condition_styles_v1")
        val json = Json { ignoreUnknownKeys = true }
    }
}
