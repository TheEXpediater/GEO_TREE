package com.geotree.app.data.remote

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Marker colours for the three fixed leaf-assessment conditions (`GET /api/v1/condition-styles`).
 * The server also returns a palette, which this app does not need: it only applies the saved hex.
 */
@Serializable
data class ConditionStyleListDto(
    val items: List<ConditionStyleDto> = emptyList(),
)

@Serializable
data class ConditionStyleDto(
    @SerialName("classKey") val classKey: String,
    @SerialName("name") val name: String? = null,
    @SerialName("colorKey") val colorKey: String? = null,
    @SerialName("hexColor") val hexColor: String? = null,
    @SerialName("outlineHex") val outlineHex: String? = null,
)
