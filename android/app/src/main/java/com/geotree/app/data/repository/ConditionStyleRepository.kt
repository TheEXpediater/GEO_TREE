package com.geotree.app.data.repository

import com.geotree.app.data.remote.GeoTreeApi
import com.geotree.app.feature.locator.map.ConditionColors
import com.geotree.app.feature.locator.map.ConditionStyleStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow

/**
 * Marker colours for the three leaf conditions.
 *
 * [colors] never performs network I/O: it reads the cached configuration (or the defaults), so the
 * map draws immediately and keeps working offline. [refresh] is a best-effort read of the current
 * backend; any failure leaves the cached colours exactly as they were. Only the read-only
 * `/condition-styles` endpoint is used — never the Admin-only update route.
 */
class ConditionStyleRepository(
    private val store: ConditionStyleStore,
    private val api: suspend () -> GeoTreeApi,
) {
    val colors: Flow<ConditionColors> = store.colors

    /** Returns true when a complete response was cached. Never throws for a network failure. */
    suspend fun refresh(): Boolean = try {
        store.save(api().conditionStyles().items)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (_: Exception) {
        // Offline, signed out, or the endpoint is unreachable: keep the cached colours.
        false
    }
}
