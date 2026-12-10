package com.geotree.app.feature.locator

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.geotree.app.feature.locator.map.ConditionColors
import com.geotree.app.feature.locator.map.MapCategory
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

/**
 * The map's filter / layer panel (Module 3.4.9).
 *
 * Every layer starts enabled and no filter is applied, so opening the map never hides a tree.
 * Layers are independent toggles; the other filters combine (AND) and update the map live.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MapFilterSheet(
    filters: MapFilters,
    counts: Map<MapCategory, Int>,
    visibleCount: Int,
    totalCount: Int,
    colors: ConditionColors,
    onChange: (MapFilters) -> Unit,
    onReset: () -> Unit,
    onDismiss: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            verticalArrangement = Arrangement.spacedBy(14.dp),
            modifier = Modifier
                .verticalScroll(rememberScrollState())
                .imePadding()
                .padding(horizontal = 20.dp)
                .navigationBarsPadding()
                .padding(bottom = 20.dp)
                .testTag("map_filter_sheet"),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Filters & layers", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Text(
                        "$visibleCount of $totalCount trees shown",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.testTag("filter_visible_count"),
                    )
                }
                IconButton(onClick = onDismiss) { Icon(Icons.Default.Close, contentDescription = "Close filters") }
            }

            // Leaf-condition layers -----------------------------------------------------------------
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Leaf condition", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                TextButton(onClick = { onChange(filters.copy(layers = MapCategory.entries.toSet())) }) { Text("Select all") }
                TextButton(onClick = { onChange(filters.copy(layers = emptySet())) }, modifier = Modifier.testTag("clear_layers")) { Text("Clear") }
            }
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                for (category in MapCategory.entries) {
                    val swatch = colors[category]
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(MaterialTheme.shapes.small)
                            .testTag("layer_${category.key}"),
                    ) {
                        Box(
                            Modifier
                                .size(18.dp)
                                .clip(CircleShape)
                                .background(swatch.fill)
                                .border(2.dp, swatch.outline, CircleShape),
                        )
                        Text(
                            category.label,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.weight(1f).padding(start = 10.dp),
                        )
                        Text(
                            "${counts[category] ?: 0}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Checkbox(
                            checked = category in filters.layers,
                            onCheckedChange = {
                                val layers = filters.layers
                                onChange(filters.copy(layers = if (category in layers) layers - category else layers + category))
                            },
                            modifier = Modifier.testTag("layer_checkbox_${category.key}"),
                        )
                    }
                }
            }
            Text(
                "Colours show each tree's newest completed assessment. Change them in the web Tags page.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            HorizontalDivider()

            // Tree Code -----------------------------------------------------------------------------
            OutlinedTextField(
                value = filters.treeCode,
                onValueChange = { onChange(filters.copy(treeCode = it)) },
                label = { Text("Tree Code") },
                placeholder = { Text("e.g. TAM-001") },
                singleLine = true,
                trailingIcon = {
                    if (filters.treeCode.isNotEmpty()) {
                        IconButton(onClick = { onChange(filters.copy(treeCode = "")) }) {
                            Icon(Icons.Default.Close, contentDescription = "Clear Tree Code search")
                        }
                    }
                },
                modifier = Modifier.fillMaxWidth().testTag("filter_tree_code"),
            )

            // Age -----------------------------------------------------------------------------------
            Text("Tree age (years)", style = MaterialTheme.typography.titleSmall)
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                AgeField(
                    label = "Minimum",
                    value = filters.minAge,
                    modifier = Modifier.weight(1f),
                    tag = "filter_min_age",
                ) { onChange(filters.copy(minAge = it)) }
                AgeField(
                    label = "Maximum",
                    value = filters.maxAge,
                    modifier = Modifier.weight(1f),
                    tag = "filter_max_age",
                ) { onChange(filters.copy(maxAge = it)) }
            }
            filters.ageError?.let {
                Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("age_error"))
            }
            CheckRow(
                label = "Include trees with unknown age",
                checked = filters.includeUnknownAge,
                onCheckedChange = { onChange(filters.copy(includeUnknownAge = it)) },
                enabled = filters.ageFiltered,
                tag = "filter_include_unknown_age",
            )

            // Latest assessment date ----------------------------------------------------------------
            Text("Latest assessment date", style = MaterialTheme.typography.titleSmall)
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                DateField("From", filters.fromDate, Modifier.weight(1f), "filter_from_date") {
                    onChange(filters.copy(fromDate = it))
                }
                DateField("To", filters.toDate, Modifier.weight(1f), "filter_to_date") {
                    onChange(filters.copy(toDate = it))
                }
            }
            filters.dateError?.let {
                Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("date_error"))
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                CheckRow(
                    label = "Include trees without an assessment date",
                    checked = filters.includeUndated,
                    onCheckedChange = { onChange(filters.copy(includeUndated = it)) },
                    enabled = filters.dateFiltered,
                    tag = "filter_include_undated",
                    modifier = Modifier.weight(1f),
                )
                if (filters.dateFiltered) {
                    TextButton(onClick = { onChange(filters.copy(fromDate = null, toDate = null)) }) { Text("Clear dates") }
                }
            }

            HorizontalDivider()

            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedButton(
                    onClick = onReset,
                    modifier = Modifier.weight(1f).testTag("reset_filters"),
                ) { Text("Reset filters") }
                Button(
                    onClick = onDismiss,
                    modifier = Modifier.weight(1f).testTag("apply_filters"),
                ) { Text(if (filters.hasFilter) "Show $visibleCount" else "Done") }
            }
        }
    }
}

@Composable
private fun AgeField(
    label: String,
    value: Int?,
    modifier: Modifier = Modifier,
    tag: String,
    onChange: (Int?) -> Unit,
) {
    // The text is local so a half-typed value never becomes a filter; the parsed number is applied.
    var text by remember(value) { mutableStateOf(value?.toString() ?: "") }
    OutlinedTextField(
        value = text,
        onValueChange = { raw ->
            val digits = raw.filter(Char::isDigit).take(4)
            text = digits
            onChange(digits.toIntOrNull())
        },
        label = { Text(label) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        modifier = modifier.testTag(tag),
    )
}

@Composable
private fun CheckRow(
    label: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    enabled: Boolean,
    tag: String,
    modifier: Modifier = Modifier,
) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = modifier) {
        Checkbox(checked = checked, onCheckedChange = onCheckedChange, enabled = enabled, modifier = Modifier.testTag(tag))
        Text(
            label,
            style = MaterialTheme.typography.bodySmall,
            color = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(start = 2.dp),
        )
    }
}

/** A date button; the picker returns UTC midnight, so the chosen calendar day is converted back. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DateField(
    label: String,
    date: LocalDate?,
    modifier: Modifier = Modifier,
    tag: String,
    onChange: (LocalDate?) -> Unit,
) {
    var open by remember { mutableStateOf(false) }
    OutlinedButton(onClick = { open = true }, modifier = modifier.testTag(tag)) {
        Text(date?.format(DATE_FORMAT) ?: label, maxLines = 1)
    }
    if (open) {
        val state = rememberDatePickerState(
            initialSelectedDateMillis = date?.atStartOfDay(ZoneOffset.UTC)?.toInstant()?.toEpochMilli(),
        )
        DatePickerDialog(
            onDismissRequest = { open = false },
            confirmButton = {
                TextButton(onClick = {
                    state.selectedDateMillis?.let { millis ->
                        onChange(Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate())
                    }
                    open = false
                }) { Text("Set") }
            },
            dismissButton = { TextButton(onClick = { open = false }) { Text("Cancel") } },
        ) {
            DatePicker(state = state)
        }
    }
}

private val DATE_FORMAT: DateTimeFormatter = DateTimeFormatter.ofPattern("yyyy-MM-dd")
