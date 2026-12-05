package com.geotree.app.feature.help

import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

const val HELP_CONFIRM_TITLE = "Open VANE Help Guide?"
const val HELP_CONFIRM_MESSAGE = "Would you like to view the step-by-step guide on how to use VANE?"

/**
 * The interaction behind every header question mark. Tapping ? only asks whether to open the
 * tutorial: it never navigates on its own, and a second confirm cannot open it twice.
 *
 * Kept as plain state with Compose observation so the JVM tests exercise the exact transitions the
 * dialog drives.
 */
class HelpConfirmation(private val openGuide: () -> Unit) {
    var visible by mutableStateOf(false)
        private set

    fun onHelpTapped() {
        visible = true
    }

    fun cancel() {
        visible = false
    }

    fun confirm() {
        if (!visible) return
        visible = false
        openGuide()
    }
}

@Composable
fun HelpConfirmationDialog(onDismiss: () -> Unit, onOpenGuide: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(HELP_CONFIRM_TITLE, modifier = Modifier.testTag("help_confirm_title")) },
        text = { Text(HELP_CONFIRM_MESSAGE) },
        confirmButton = {
            TextButton(onClick = onOpenGuide, modifier = Modifier.testTag("help_open_guide")) { Text("Open Guide") }
        },
        dismissButton = {
            TextButton(onClick = onDismiss, modifier = Modifier.testTag("help_cancel")) { Text("Cancel") }
        },
    )
}
