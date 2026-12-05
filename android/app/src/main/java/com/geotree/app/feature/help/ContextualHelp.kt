package com.geotree.app.feature.help

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.width
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/**
 * Screen-specific help copy. Each topic describes what the screen is for and what the user can do
 * next; nothing here starts an action on its own.
 */
enum class HelpTopic(
    val title: String,
    val intro: String,
    val points: List<String>,
    val openMap: Boolean = false,
) {
    HOME(
        title = "Home",
        intro = "Your field work at a glance.",
        points = listOf(
            "Geo-tag a Tree records a tamarind's location, photo and field details.",
            "Assessment History lists the leaf scans saved on this device.",
            "Open Map shows tagged trees, your GPS position and offline field guidance.",
            "Leaf Conditions explains the three labels VANE records.",
        ),
    ),
    MAP(
        title = "Geo-tagging a tree",
        intro = "Tag a tree while you are standing next to it.",
        points = listOf(
            "Open the Map tab and tap Add, or use Geo-tag a Tree on Home.",
            "Wait for a GPS fix; the recorded accuracy is shown before you save.",
            "Enter the tree code, add optional details and take a clear leaf photo.",
            "Save. The tree stays on this device and syncs when a session and connection are available.",
        ),
        openMap = true,
    ),
    LEAF(
        title = "Leaf conditions guide",
        intro = "This guide is educational, not a diagnosis.",
        points = listOf(
            "Each condition opens a page describing what to look for and what to record.",
            "The guide describes visible signs; it does not identify the cause from appearance.",
            "An AI leaf assessment is a separate result, and it is also an indicator rather than a confirmed diagnosis.",
            "When symptoms spread or affect your harvest, ask your municipal agriculturist.",
        ),
    ),
    LEAF_DETAIL(
        title = "Reading this guide",
        intro = "Use this page to observe the leaf, not to confirm a disease.",
        points = listOf(
            "Compare the described signs with the leaf in front of you.",
            "Record what you see; do not choose a cause from appearance alone.",
            "For an assessment, photograph the leaf in daylight and keep the result with the tree.",
            "Confirm uncertain or spreading symptoms with local agricultural advice.",
        ),
    ),
    SETTINGS(
        title = "Settings",
        intro = "Sync and map preferences.",
        points = listOf(
            "Sync status shows whether saved records are waiting, offline, or need a sign-in.",
            "Sync now sends queued records when you are signed in.",
            "Map source switches between the offline PSAU map and the online OpenStreetMap.",
            "The online map uses mobile data; the offline map works inside its covered area.",
        ),
    ),
}

/**
 * The single help affordance used in every screen header. Tapping it asks for confirmation and
 * then opens the existing full tutorial; it never shows screen-specific copy by itself.
 */
@Composable
fun HelpIcon(topic: HelpTopic, onOpenGuide: () -> Unit, modifier: Modifier = Modifier) {
    val openGuide by rememberUpdatedState(onOpenGuide)
    val confirmation = remember { HelpConfirmation { openGuide() } }
    IconButton(
        onClick = confirmation::onHelpTapped,
        modifier = modifier
            .semantics { contentDescription = "Help: ${topic.title}" }
            .testTag("help_${topic.name.lowercase()}"),
    ) {
        Text(
            "?",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
    if (confirmation.visible) {
        HelpConfirmationDialog(onDismiss = confirmation::cancel, onOpenGuide = confirmation::confirm)
    }
}

@Composable
fun HelpDialog(topic: HelpTopic, onDismiss: () -> Unit, onOpenMap: (() -> Unit)? = null) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(topic.title) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(topic.intro, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                topic.points.forEach { point ->
                    Row {
                        Text("•", style = MaterialTheme.typography.bodyMedium)
                        Spacer(Modifier.width(8.dp))
                        Text(point, style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss, modifier = Modifier.testTag("help_close")) { Text("Close") } },
        dismissButton = if (topic.openMap && onOpenMap != null) {
            {
                TextButton(
                    onClick = { onDismiss(); onOpenMap() },
                    modifier = Modifier.testTag("help_open_map"),
                ) { Text("Open Map") }
            }
        } else null,
    )
}
