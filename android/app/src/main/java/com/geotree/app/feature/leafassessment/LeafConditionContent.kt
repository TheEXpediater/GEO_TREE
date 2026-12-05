package com.geotree.app.feature.leafassessment

import com.geotree.app.R

/** The fixed, supported conditions. Keys remain aligned with the classifier's canonical labels. */
enum class LeafCondition(
    val key: String,
    val label: String,
    val summary: String,
    val markerImage: Int,
    val thumbnailImage: Int,
    val fieldImage: Int,
) {
    Healthy(
        "healthy",
        "Healthy",
        "Evenly green, intact leaves with no powder, spots or curling.",
        R.drawable.leaf_marker_healthy,
        R.drawable.vane_leaf_field_healthy,
        R.drawable.vane_leaf_field_healthy,
    ),
    Spotting(
        "spotting",
        "Spotting",
        "Distinct dark, brown or greyish spots on the leaf blade.",
        R.drawable.leaf_marker_spotting,
        R.drawable.vane_leaf_field_spotting,
        R.drawable.vane_leaf_field_spotting,
    ),
    PowderyMildew(
        "powdery_mildew",
        "Powdery Mildew",
        "A white to grey powdery coating on the leaf surface.",
        R.drawable.leaf_marker_powdery_mildew,
        R.drawable.vane_leaf_field_powdery_mildew,
        R.drawable.vane_leaf_field_powdery_mildew,
    );

    companion object {
        fun fromKey(key: String?): LeafCondition? = entries.firstOrNull { it.key == key }
    }
}

data class LeafSection(val title: String, val paragraphs: List<String>)

data class LeafConditionInfo(
    val condition: LeafCondition,
    val summary: String,
    val sections: List<LeafSection>,
)

/** Shared guide copy for the list and detail pages; descriptions stay within visible evidence. */
object LeafGuide {
    val conditions: List<LeafConditionInfo> = listOf(
        LeafConditionInfo(
            condition = LeafCondition.Healthy,
            summary = LeafCondition.Healthy.summary,
            sections = listOf(
                LeafSection(
                    "Visible characteristics",
                    listOf(
                        "Leaflets are evenly green and flat, with intact edges and no powdery film.",
                        "No distinct dark or pale spots are visible on either leaf surface.",
                    ),
                ),
                LeafSection(
                    "Distinguishing signs",
                    listOf(
                        "The sampled leaf shows none of the visible signs described for Spotting or Powdery Mildew.",
                        "A healthy-looking leaf does not guarantee that the whole tree is disease-free: symptoms can appear on other leaves, shoots or pods.",
                    ),
                ),
                LeafSection(
                    "What to examine",
                    listOf(
                        "Check both the upper and lower leaf surfaces, the leaflet edges and the newest shoots.",
                        "Look at several leaves from different parts of the canopy rather than a single leaf.",
                    ),
                ),
                LeafSection(
                    "What to document",
                    listOf(
                        "Use the existing assessment flow to associate a clear leaf photo with its tree; the observation date is recorded with the assessment.",
                    ),
                ),
                LeafSection(
                    "Interpretation",
                    listOf("Visible appearance is a field observation and does not confirm the health of the whole tree."),
                ),
            ),
        ),
        LeafConditionInfo(
            condition = LeafCondition.Spotting,
            summary = LeafCondition.Spotting.summary,
            sections = listOf(
                LeafSection(
                    "Visible characteristics",
                    listOf("One or more distinct dark, brown, or grayish spots are visible on the leaf blade."),
                ),
                LeafSection(
                    "Distinguishing signs",
                    listOf(
                        "Spots are separate marks on the leaf surface; Powdery Mildew is described by a pale powder-like coating.",
                        "Several causes can produce similar-looking spots, so their appearance alone does not identify a cause.",
                    ),
                ),
                LeafSection(
                    "What to examine",
                    listOf(
                        "Note the spots' colour, shape, location on the leaf, and whether they appear on one or both surfaces.",
                        "Compare more than one leaf and observe whether nearby leaves show similar marks.",
                    ),
                ),
                LeafSection(
                    "What to document",
                    listOf(
                        "Use the existing assessment flow to associate a clear photo of the visible marks with its tree; the observation date is recorded with the assessment.",
                    ),
                ),
                LeafSection(
                    "Interpretation",
                    listOf(
                        "Leaf spot is a visible symptom description. Tamarind references report more than one possible cause, and a photo alone cannot confirm which one is present.",
                    ),
                ),
            ),
        ),
        LeafConditionInfo(
            condition = LeafCondition.PowderyMildew,
            summary = LeafCondition.PowderyMildew.summary,
            sections = listOf(
                LeafSection(
                    "Visible characteristics",
                    listOf("A white-to-gray powder-like coating is visible on part of the leaf surface."),
                ),
                LeafSection(
                    "Distinguishing signs",
                    listOf(
                        "The visible sign is a pale coating or patches rather than the separate dark, brown, or grayish spots described for Spotting.",
                        "Dust or residue can also appear as a pale surface film, so appearance alone is not confirmation.",
                    ),
                ),
                LeafSection(
                    "What to examine",
                    listOf(
                        "Check which leaf surface carries the coating and whether it appears on newer or older leaves.",
                        "Compare multiple leaves and note whether the visible pattern is patchy or broadly distributed.",
                    ),
                ),
                LeafSection(
                    "What to document",
                    listOf(
                        "Use the existing assessment flow to associate a clear photo of the visible coating with its tree; the observation date is recorded with the assessment.",
                    ),
                ),
                LeafSection(
                    "Interpretation",
                    listOf(
                        "Powdery mildew is reported on tamarind, but a powder-like appearance by itself does not establish a pathogen or cause.",
                    ),
                ),
            ),
        ),
    )

    fun info(condition: LeafCondition): LeafConditionInfo = conditions.first { it.condition == condition }
}

const val LEAF_GUIDE_NOTE =
    "This guide describes visible characteristics for comparison. An image or VANE result is an indicator, not a confirmed diagnosis."
