package com.geotree.app.feature.fieldnotes

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.geotree.app.core.database.FieldNoteEntity
import com.geotree.app.core.database.TreeEntity
import com.geotree.app.core.design.Formatters
import com.geotree.app.core.design.GeoColors
import com.geotree.app.data.remote.MaintenanceItemDto
import com.geotree.app.data.remote.MaintenancePlanDto
import com.geotree.app.geoViewModel
import java.time.Instant
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

/**
 * Field notes for one tree (Module 3.4.16): the selected tree, suggested maintenance checklists,
 * completion information and free-text observations. Reachable only from the tree it belongs to.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotesScreen(
    treeId: String,
    treeCode: String? = null,
    onBack: () -> Unit,
) {
    val viewModel = geoViewModel(key = "notes_$treeId") { c, _ ->
        NotesViewModel(c.fieldNotesRepository, c.treeRepository, treeId)
    }
    val tree by viewModel.tree.collectAsStateWithLifecycle()
    val plans by viewModel.plans.collectAsStateWithLifecycle()
    val notes by viewModel.notes.collectAsStateWithLifecycle()
    val loading by viewModel.loading.collectAsStateWithLifecycle()
    val offline by viewModel.offline.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    var draft by rememberSaveable { mutableStateOf("") }
    var discardOpen by remember { mutableStateOf(false) }

    LaunchedEffect(treeId) { viewModel.refresh() }

    val requestBack = {
        if (draft.isBlank()) onBack() else discardOpen = true
    }
    BackHandler(enabled = draft.isNotBlank()) { discardOpen = true }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Field Notes", modifier = Modifier.testTag("field_notes_title")) },
                navigationIcon = {
                    IconButton(onClick = requestBack, modifier = Modifier.testTag("field_notes_back")) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            LazyColumn(
                modifier = Modifier.fillMaxSize().testTag("field_notes_list"),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                item(key = "tree") {
                    TreeIdentityCard(tree = tree, treeId = treeId, fallbackCode = treeCode)
                }

                if (offline) {
                    item(key = "offline") {
                        Surface(
                            color = GeoColors.GpsAmberLight,
                            contentColor = Color(0xFF6B4300),
                            shape = MaterialTheme.shapes.small,
                            modifier = Modifier.fillMaxWidth().testTag("field_notes_offline"),
                        ) {
                            Text(
                                "Offline. Saved notes and checklists are shown. New notes and task completions are queued on this phone and sync later.",
                                style = MaterialTheme.typography.bodySmall,
                                modifier = Modifier.padding(12.dp),
                            )
                        }
                    }
                }

                message?.let { text ->
                    item(key = "message") {
                        Surface(
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            shape = MaterialTheme.shapes.small,
                            modifier = Modifier.fillMaxWidth().testTag("field_notes_message"),
                        ) {
                            Row(
                                Modifier.fillMaxWidth().padding(start = 12.dp, end = 4.dp, top = 4.dp, bottom = 4.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(text, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                                TextButton(onClick = viewModel::clearMessage) { Text("Dismiss") }
                            }
                        }
                    }
                }

                if (loading && plans.isEmpty() && notes.isEmpty()) {
                    item(key = "loading") {
                        Row(
                            Modifier.fillMaxWidth().padding(vertical = 24.dp),
                            horizontalArrangement = Arrangement.Center,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(12.dp))
                            Text("Loading notes and checklists…", style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                } else {
                    item(key = "checklist_header") {
                        SectionHeader("Maintenance checklist", plans.size, Modifier.testTag("field_notes_checklists"))
                    }
                    if (plans.isEmpty()) {
                        item(key = "checklist_empty") {
                            EmptyMessage("No maintenance checklist for this tree yet.")
                        }
                    } else {
                        items(plans, key = { "plan_${it.id}" }) { plan ->
                            PlanCard(plan = plan, onStatus = viewModel::setStatus)
                        }
                    }

                    item(key = "notes_header") {
                        SectionHeader("Field notes", notes.size, Modifier.testTag("field_notes_notes"))
                    }
                    item(key = "add_note") {
                        AddNoteCard(
                            draft = draft,
                            busy = busy,
                            onDraftChange = { draft = it },
                            onSave = { viewModel.addNote(draft) { draft = "" } },
                        )
                    }
                    if (notes.isEmpty()) {
                        item(key = "notes_empty") {
                            EmptyMessage("No field notes for this tree yet. Add the first observation above.")
                        }
                    } else {
                        items(notes, key = { "note_${it.noteId}" }) { note ->
                            NoteRow(note)
                        }
                    }
                }
                item { Spacer(Modifier.height(24.dp)) }
            }
        }
    }

    if (discardOpen) {
        AlertDialog(
            onDismissRequest = { discardOpen = false },
            title = { Text("Discard unsaved note?") },
            text = { Text("Your draft has not been saved. Leave Field Notes and lose it?") },
            confirmButton = {
                TextButton(onClick = { discardOpen = false; draft = ""; onBack() }) { Text("Discard") }
            },
            dismissButton = {
                TextButton(onClick = { discardOpen = false }) { Text("Keep editing") }
            },
        )
    }
}

@Composable
private fun TreeIdentityCard(tree: TreeEntity?, treeId: String, fallbackCode: String?) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = MaterialTheme.shapes.medium,
        modifier = Modifier.fillMaxWidth().testTag("field_notes_tree"),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(
                "TREE RECORD",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.primary,
            )
            Text(
                tree?.treeCode ?: fallbackCode ?: "Tree",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.testTag("field_notes_tree_code"),
            )
            Text(
                "Tree ID ${tree?.id ?: treeId}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            tree?.let {
                Text(
                    "${Formatters.latitude(it.latitude)} · ${Formatters.longitude(it.longitude)}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun SectionHeader(title: String, count: Int, modifier: Modifier = Modifier) {
    Row(
        modifier = modifier.fillMaxWidth().padding(top = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
        Text("$count", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun EmptyMessage(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.bodyMedium,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
    )
}

@Composable
private fun AddNoteCard(draft: String, busy: Boolean, onDraftChange: (String) -> Unit, onSave: () -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Add a field note", style = MaterialTheme.typography.titleMedium)
            Text(
                "Record what you observed on this tree. A note is saved on the phone first and synced later.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            OutlinedTextField(
                value = draft,
                onValueChange = onDraftChange,
                label = { Text("Observation") },
                modifier = Modifier.fillMaxWidth().testTag("field_notes_input"),
                minLines = 2,
                maxLines = 5,
            )
            Row(horizontalArrangement = Arrangement.End, modifier = Modifier.fillMaxWidth()) {
                TextButton(
                    enabled = draft.isNotBlank() && !busy,
                    onClick = onSave,
                    modifier = Modifier.testTag("field_notes_save"),
                ) { Text("Save note") }
            }
        }
    }
}

@Composable
private fun PlanCard(plan: MaintenancePlanDto, onStatus: (String, String, String, String?) -> Unit) {
    val pending = plan.items.count { it.status == "PENDING" || it.status == "IN_PROGRESS" }
    val completed = plan.items.count { it.status == "COMPLETED" }
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(plan.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Text(
                listOfNotNull(
                    plan.assessmentClass?.let { "Suggested after a $it assessment" },
                    plan.createdByName?.let { "Created by $it" },
                    "$completed completed · $pending open",
                ).joinToString(" · "),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            HorizontalDivider(Modifier.padding(vertical = 4.dp))
            plan.items.forEach { item ->
                TaskRow(
                    item = item,
                    onToggle = { checked ->
                        onStatus(plan.id, item.taskId, if (checked) "COMPLETED" else "PENDING", item.completionNote)
                    },
                )
            }
        }
    }
}

@Composable
private fun TaskRow(item: MaintenanceItemDto, onToggle: (Boolean) -> Unit) {
    val done = item.status == "COMPLETED"
    Row(verticalAlignment = Alignment.Top, modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
        Checkbox(
            checked = done,
            onCheckedChange = onToggle,
            modifier = Modifier
                .testTag("task_${item.taskId}")
                .semantics {
                    contentDescription = if (done) "Reopen ${item.title}" else "Mark ${item.title} complete"
                },
        )
        Column(Modifier.weight(1f).padding(top = 10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(item.title, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
            item.description?.takeIf { it.isNotBlank() }?.let {
                Text(
                    it,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            val statusLine = listOfNotNull(
                item.status.replace('_', ' ').lowercase().replaceFirstChar { it.uppercase() },
                item.scheduledFor?.let { "Scheduled ${it.toDisplayDate()}" },
            ).joinToString(" · ")
            Text(statusLine, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (done) {
                Text(
                    "Completed by ${item.completedByName ?: item.completedBy ?: "Unknown user"}" +
                        (item.completedAt?.let { " · ${it.toDisplayDateTime()}" } ?: ""),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.testTag("task_completion_${item.taskId}"),
                )
            } else {
                item.createdByName?.let {
                    Text("Added by $it", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            item.completionNote?.takeIf { it.isNotBlank() }?.let {
                Text(it, style = MaterialTheme.typography.bodySmall)
            }
        }
        Spacer(Modifier.width(8.dp))
    }
}

@Composable
private fun NoteRow(note: FieldNoteEntity) {
    Card(
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
        modifier = Modifier.fillMaxWidth().testTag("field_note_${note.noteId}"),
    ) {
        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(note.content, style = MaterialTheme.typography.bodyMedium)
            val meta = listOfNotNull(
                note.authorName ?: "Field note",
                note.createdAt.toDisplayDateTime(),
                when (note.syncStatus) {
                    "PENDING" -> "Saved on this phone · waiting to sync"
                    "FAILED" -> "Not synced yet · saved on this phone"
                    else -> null
                },
            ).joinToString(" · ")
            Text(meta, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

private fun Long.toDisplayDateTime(): String =
    runCatching {
        DateTimeFormatter.ofPattern("d MMM yyyy, HH:mm", Locale.getDefault())
            .format(Instant.ofEpochMilli(this).atZone(ZoneId.systemDefault()))
    }.getOrDefault("")

private fun String.toDisplayDate(): String =
    runCatching {
        DateTimeFormatter.ofPattern("d MMM yyyy", Locale.getDefault())
            .format(OffsetDateTime.parse(this).atZoneSameInstant(ZoneId.systemDefault()))
    }.getOrDefault(take(10))

private fun String.toDisplayDateTime(): String =
    runCatching {
        DateTimeFormatter.ofPattern("d MMM yyyy, HH:mm", Locale.getDefault())
            .format(OffsetDateTime.parse(this).atZoneSameInstant(ZoneId.systemDefault()))
    }.getOrDefault(take(16))
