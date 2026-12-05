package com.geotree.app.feature.leafassessment

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import coil.compose.AsyncImage
import com.geotree.app.core.database.AssessmentStatus
import com.geotree.app.core.database.AssessmentWithTreeCode
import com.geotree.app.core.database.SyncStatus
import com.geotree.app.core.design.Formatters
import com.geotree.app.core.design.StatusPill
import com.geotree.app.appContainer
import com.geotree.app.data.repository.LeafAssessmentRepository
import com.geotree.app.geoViewModel
import java.io.File
import java.util.Locale
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class GlobalAssessmentHistoryViewModel(repository: LeafAssessmentRepository) : ViewModel() {
    val assessments: StateFlow<List<AssessmentWithTreeCode>> = repository.observeAllWithTreeCode()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
}

enum class AssessmentFilter(val label: String) {
    ALL("All"), COMPLETED("Completed"), UNCERTAIN("Uncertain"), FAILED("Failed"), PROCESSING("Processing"),
}

fun filterAssessments(
    rows: List<AssessmentWithTreeCode>,
    query: String,
    filter: AssessmentFilter,
): List<AssessmentWithTreeCode> {
    val search = query.trim().lowercase(Locale.ROOT)
    return rows.filter { row ->
        val matchesSearch = search.isEmpty() || row.treeCode.lowercase(Locale.ROOT).contains(search)
        val matchesFilter = when (filter) {
            AssessmentFilter.ALL -> true
            AssessmentFilter.COMPLETED -> row.assessment.status == AssessmentStatus.COMPLETED
            AssessmentFilter.UNCERTAIN -> row.assessment.status == AssessmentStatus.UNCERTAIN
            AssessmentFilter.FAILED -> row.assessment.status == AssessmentStatus.FAILED
            AssessmentFilter.PROCESSING -> !row.assessment.status.isFinal
        }
        matchesSearch && matchesFilter
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GlobalAssessmentHistoryScreen(onBack: () -> Unit, onOpenAssessment: (String) -> Unit) {
    val viewModel = geoViewModel { c, _ -> GlobalAssessmentHistoryViewModel(c.leafAssessmentRepository) }
    val rows by viewModel.assessments.collectAsStateWithLifecycle()
    var query by remember { mutableStateOf("") }
    var filter by remember { mutableStateOf(AssessmentFilter.ALL) }
    val visible = remember(rows, query, filter) { filterAssessments(rows, query, filter) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Assessment History") },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") } },
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        Column(
            modifier = Modifier.fillMaxSize().padding(padding).padding(horizontal = 16.dp).testTag("global_assessment_history"),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Review leaf assessments saved on this device.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("${rows.size} ${if (rows.size == 1) "scan" else "scans"}", style = MaterialTheme.typography.titleSmall, modifier = Modifier.testTag("global_history_count"))
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                modifier = Modifier.fillMaxWidth().testTag("history_search"),
                label = { Text("Search by Tree Code") },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                singleLine = true,
            )
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                AssessmentFilter.entries.forEach { option ->
                    FilterChip(
                        selected = filter == option,
                        onClick = { filter = option },
                        label = { Text(option.label) },
                        modifier = Modifier.testTag("history_filter_${option.name.lowercase(Locale.ROOT)}"),
                    )
                }
            }
            if (rows.isEmpty()) {
                Text(
                    "No assessments are stored on this device yet. Open a tree and choose Assess Leaf to create a scan.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 12.dp).testTag("global_history_empty"),
                )
            } else if (visible.isEmpty()) {
                Text("No scans match this search or filter.", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.testTag("global_history_no_matches"))
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.weight(1f).fillMaxWidth().testTag("global_history_list")) {
                    items(visible, key = { it.assessment.id }) { row ->
                        GlobalAssessmentRow(row, onClick = { onOpenAssessment(row.assessment.id) })
                    }
                }
            }
        }
    }
}

@Composable
private fun GlobalAssessmentRow(row: AssessmentWithTreeCode, onClick: () -> Unit) {
    val record = row.assessment
    val localImage = record.imageLocalPath?.let(::File)?.takeIf { it.isFile }
    val context = LocalContext.current
    val photo by produceState<Any?>(localImage, record.id, record.remoteImagePath) {
        value = localImage ?: record.remoteImagePath?.let { context.appContainer.apiProvider.imageUrl(it) }
    }
    OutlinedCard(Modifier.fillMaxWidth().clickable(onClick = onClick).testTag("global_history_${record.id}")) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            if (photo != null) {
                AsyncImage(
                    model = photo,
                    contentDescription = "Leaf photo for ${row.treeCode}",
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.size(64.dp).clip(RoundedCornerShape(12.dp)),
                )
            }
            Spacer(Modifier.width(if (localImage != null) 12.dp else 0.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(row.treeCode, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Text(Formatters.dateTime(record.createdAt), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(conditionText(record), style = MaterialTheme.typography.bodyMedium)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    val (outcome, tone) = statusLabel(record.status)
                    StatusPill(outcome, tone)
                    val sync = when (record.syncStatus) {
                        SyncStatus.SYNCED -> "Synced"
                        SyncStatus.SYNCING -> "Syncing"
                        SyncStatus.FAILED -> "Sync needs attention"
                        SyncStatus.PENDING -> "Waiting to sync"
                    }
                    Text(sync, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}
