package com.geotree.app.feature.settings

import androidx.compose.foundation.clickable
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.geotree.app.R
import com.geotree.app.core.design.StatusPill
import com.geotree.app.core.session.Session
import com.geotree.app.core.session.SessionState
import com.geotree.app.core.session.sessionState
import com.geotree.app.core.sync.SyncActivity
import com.geotree.app.core.sync.SyncScheduler
import com.geotree.app.core.sync.authRequired
import com.geotree.app.core.location.LocationPermission
import com.geotree.app.feature.dashboard.GpsAvailability
import com.geotree.app.feature.dashboard.gpsAvailability
import com.geotree.app.data.repository.AuthRepository
import com.geotree.app.data.repository.SyncCounts
import com.geotree.app.data.repository.TreeRepository
import com.geotree.app.feature.help.HelpDialog
import com.geotree.app.feature.help.HelpIcon
import com.geotree.app.feature.help.HelpTopic
import com.geotree.app.feature.locator.map.Basemap
import com.geotree.app.feature.locator.map.MapSourceSettings
import com.geotree.app.feature.locator.map.MapSourceType
import com.geotree.app.feature.locator.map.resolveBasemap
import com.geotree.app.geoViewModel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/**
 * Settings keeps only what a field user acts on: the account, one sync line, the map source and
 * help. Server addresses, sync timestamps and queue diagnostics are not shown here.
 */
class SettingsViewModel(
    repository: TreeRepository,
    unsyncedScans: Flow<Int>,
    session: Flow<Session?>,
    deviceOnline: Flow<Boolean>,
    basemap: Flow<Basemap>,
    val syncActivity: StateFlow<SyncActivity>,
    private val mapSourceSettings: MapSourceSettings,
    private val syncScheduler: SyncScheduler,
    private val authRepository: AuthRepository,
    private val locationPermission: () -> LocationPermission,
    private val locationEnabled: () -> Boolean,
) : ViewModel() {
    private fun <T> Flow<T>.state(initial: T): StateFlow<T> =
        stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), initial)

    val session = session.state<Session?>(null)
    val counts = repository.observeSyncCounts().state(SyncCounts())
    val unsyncedScans = unsyncedScans.state(0)
    val deviceOnline = deviceOnline.map<Boolean, Boolean?> { it }.state<Boolean?>(null)
    val basemap = basemap.state(resolveBasemap(MapSourceType.OFFLINE_PSAU, null))
    private val _gps = MutableStateFlow(gpsAvailability(locationPermission(), locationEnabled()))
    val gps: StateFlow<GpsAvailability> = _gps

    fun refreshGps() { _gps.value = gpsAvailability(locationPermission(), locationEnabled()) }

    /** Fills in the account name/role for sessions saved before those fields existed. */
    fun refreshProfile() {
        viewModelScope.launch { authRepository.refreshProfile() }
    }

    fun syncNow() {
        syncScheduler.requestSync(replace = true)
    }

    fun setMapSource(type: MapSourceType) {
        viewModelScope.launch { mapSourceSettings.setRequested(type) }
    }

    fun signOut(onDone: () -> Unit) {
        viewModelScope.launch {
            syncScheduler.cancelAll()
            authRepository.logout()
            onDone()
        }
    }
}

@Composable
fun SettingsScreen(
    onSignedOut: () -> Unit,
    onSignInToSync: () -> Unit,
    onOpenMap: () -> Unit,
    onOpenAccount: () -> Unit = {},
    onOpenTutorial: () -> Unit = {},
    onOpenLeafGuide: () -> Unit = {},
) {
    val viewModel = geoViewModel { c, _ ->
        SettingsViewModel(
            repository = c.treeRepository,
            unsyncedScans = c.leafAssessmentRepository.observeUnsyncedCount(),
            session = c.sessionStore.session,
            deviceOnline = c.networkMonitor.isConnected,
            basemap = c.basemap(),
            syncActivity = c.syncStatusTracker.state,
            mapSourceSettings = c.mapSourceSettings,
            syncScheduler = c.syncScheduler,
            authRepository = c.authRepository,
            locationPermission = c.locationClient::permission,
            locationEnabled = c.locationClient::isLocationEnabled,
        )
    }
    val session by viewModel.session.collectAsStateWithLifecycle()
    val counts by viewModel.counts.collectAsStateWithLifecycle()
    val unsyncedScans by viewModel.unsyncedScans.collectAsStateWithLifecycle()
    val online by viewModel.deviceOnline.collectAsStateWithLifecycle()
    val activity by viewModel.syncActivity.collectAsStateWithLifecycle()
    val basemap by viewModel.basemap.collectAsStateWithLifecycle()
    val gps by viewModel.gps.collectAsStateWithLifecycle()

    var confirmSignOut by remember { mutableStateOf(false) }
    var confirmOnline by remember { mutableStateOf(false) }
    var mapMenuOpen by remember { mutableStateOf(false) }
    var accountExpanded by remember { mutableStateOf(false) }

    LifecycleResumeEffect(Unit) {
        viewModel.refreshProfile()
        viewModel.refreshGps()
        onPauseOrDispose { }
    }

    val current = session
    val state = sessionState(current, System.currentTimeMillis())
    val needsSignIn = authRequired(state, activity)
    val waiting = counts.pending + counts.failed + unsyncedScans
    val sync = syncRowState(
        waiting = waiting,
        hasRecords = counts.total > 0,
        running = activity.running,
        needsSignIn = needsSignIn,
        online = online,
    )

    Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
    Image(
        painter = painterResource(R.drawable.vane_settings_botanical_background),
        contentDescription = null,
        contentScale = ContentScale.Crop,
        modifier = Modifier.fillMaxSize(),
        alpha = 0.26f,
    )
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .statusBarsPadding()
            .padding(horizontal = 16.dp)
            .padding(top = 8.dp, bottom = 24.dp)
            .testTag("settings"),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
            Text(
                "Settings",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.weight(1f),
            )
            HelpIcon(HelpTopic.SETTINGS, onOpenGuide = onOpenTutorial)
        }

        AccountHeader(
            session = current,
            expanded = accountExpanded,
            onToggle = { accountExpanded = !accountExpanded },
        )

        SectionLabel("Synchronization")
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
        ) {
            Column(Modifier.weight(1f)) {
                Text("Sync status", style = MaterialTheme.typography.bodyLarge)
                Spacer(Modifier.height(2.dp))
                StatusPill(sync.label, sync.tone, Modifier.testTag("settings_sync_status"))
            }
            when (sync.action) {
                SyncRowAction.SYNC_NOW -> TextButton(
                    onClick = viewModel::syncNow,
                    modifier = Modifier.testTag("settings_sync_now"),
                ) { Text("Sync now") }
                SyncRowAction.SIGN_IN -> TextButton(
                    onClick = onSignInToSync,
                    modifier = Modifier.testTag("settings_signin_to_sync"),
                ) { Text("Sign in") }
                SyncRowAction.NONE -> Unit
            }
        }
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)

        SectionLabel("Location")
        StatusCard(
            icon = R.drawable.vane_icon_gps_pin,
            title = "GPS status",
            status = when (gps) {
                GpsAvailability.AVAILABLE -> "Location access available"
                GpsAvailability.PERMISSION_REQUIRED -> "Location permission needed"
                GpsAvailability.LOCATION_OFF -> "Device location is off"
            },
            supporting = "GPS can work without internet when a satellite fix is available.",
            tag = "settings_gps_status",
        )

        SectionLabel("Map")
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
        ) {
            Column(Modifier.weight(1f)) {
                Text("Map source", style = MaterialTheme.typography.bodyLarge)
                Text(
                    if (basemap.requested == MapSourceType.OFFLINE_PSAU) "Offline PSAU map"
                    else "Online map (OpenStreetMap)",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.testTag("settings_map_source_value"),
                )
            }
            Box {
                IconButton(
                    onClick = { mapMenuOpen = true },
                    modifier = Modifier.testTag("settings_map_source_menu"),
                ) {
                    Icon(Icons.Default.MoreVert, contentDescription = "Map source options")
                }
                DropdownMenu(expanded = mapMenuOpen, onDismissRequest = { mapMenuOpen = false }) {
                    if (basemap.requested == MapSourceType.OFFLINE_PSAU) {
                        DropdownMenuItem(
                            text = { Text("Use online map") },
                            onClick = { mapMenuOpen = false; confirmOnline = true },
                            modifier = Modifier.testTag("settings_map_use_online"),
                        )
                    } else {
                        DropdownMenuItem(
                            text = { Text("Use offline map") },
                            onClick = {
                                mapMenuOpen = false
                                viewModel.setMapSource(MapSourceType.OFFLINE_PSAU)
                            },
                            modifier = Modifier.testTag("settings_map_use_offline"),
                        )
                    }
                }
            }
        }
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)

        SectionLabel("Help")
        HelpRow(R.drawable.vane_icon_book_open, "How to use VANE", onOpenTutorial, "settings_help_how_to")

        Spacer(Modifier.height(16.dp))
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        TextButton(
            onClick = { confirmSignOut = true },
            colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error),
            modifier = Modifier.fillMaxWidth().height(48.dp).testTag("settings_sign_out"),
        ) {
            Icon(painterResource(R.drawable.vane_icon_logout), contentDescription = null, modifier = Modifier.size(20.dp))
            Spacer(Modifier.width(8.dp))
            Text("Sign out")
        }
    }
    }

    if (confirmSignOut) {
        AlertDialog(
            onDismissRequest = { confirmSignOut = false },
            title = { Text("Sign out?") },
            text = {
                Text(
                    "Only the saved sign-in is removed. Trees, photos, assessments, queued sync work and offline maps stay on this device.",
                )
            },
            confirmButton = {
                TextButton(
                    onClick = { confirmSignOut = false; viewModel.signOut(onSignedOut) },
                    modifier = Modifier.testTag("settings_sign_out_confirm"),
                ) { Text("Sign out") }
            },
            dismissButton = { TextButton(onClick = { confirmSignOut = false }) { Text("Cancel") } },
        )
    }

    if (confirmOnline) {
        AlertDialog(
            onDismissRequest = { confirmOnline = false },
            title = { Text("Use online map?") },
            text = {
                Text(
                    "The online map loads OpenStreetMap tiles over the internet and uses mobile data. " +
                        "It may not work without a connection. Trees, GPS and field guidance are unaffected.",
                )
            },
            confirmButton = {
                TextButton(
                    onClick = { confirmOnline = false; viewModel.setMapSource(MapSourceType.ONLINE_DEV) },
                    modifier = Modifier.testTag("settings_confirm_online"),
                ) { Text("Switch to online map") }
            },
            dismissButton = { TextButton(onClick = { confirmOnline = false }) { Text("Cancel") } },
        )
    }

}

@Composable
private fun AccountHeader(session: Session?, expanded: Boolean, onToggle: () -> Unit) {
    val name = session?.displayName?.takeIf { it.isNotBlank() } ?: session?.email
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surface.copy(alpha = 0.94f),
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = 12.dp)
            .animateContentSize()
            .clickable(onClickLabel = if (expanded) "Collapse account details" else "Expand account details", onClick = onToggle)
            .testTag("settings_account_header"),
    ) {
        Column(Modifier.padding(16.dp)) {
          Row(verticalAlignment = Alignment.CenterVertically) {
            Surface(shape = CircleShape, color = MaterialTheme.colorScheme.primary, modifier = Modifier.size(40.dp)) {
                Box(contentAlignment = Alignment.Center) {
                    Text(
                        name?.trim()?.firstOrNull()?.uppercase() ?: "?",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onPrimary,
                    )
                }
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    name ?: "Not signed in",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.testTag("settings_account_name"),
                )
                session?.roleLabel?.let { role ->
                    Text(
                        role,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.testTag("settings_account_role"),
                    )
                }
            }
            Icon(if (expanded) Icons.Default.KeyboardArrowDown else Icons.AutoMirrored.Filled.KeyboardArrowRight,
                contentDescription = if (expanded) "Collapse account details" else "Expand account details",
                tint = MaterialTheme.colorScheme.onSurfaceVariant)
          }
          if (expanded) {
              HorizontalDivider(Modifier.padding(vertical = 12.dp), color = MaterialTheme.colorScheme.outlineVariant)
              AccountDetail("Email", session?.email?.takeIf(String::isNotBlank) ?: "Not available", R.drawable.vane_icon_account)
              Spacer(Modifier.height(10.dp))
              AccountDetail("Created", "Not available", R.drawable.vane_icon_account_calendar)
          }
        }
    }
}

@Composable
private fun AccountDetail(label: String, value: String, icon: Int) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Image(painterResource(icon), contentDescription = null, modifier = Modifier.size(22.dp))
        Column {
            Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.testTag("settings_account_${label.lowercase()}"))
        }
    }
}

@Composable
private fun StatusCard(icon: Int, title: String, status: String, supporting: String, tag: String) {
    OutlinedCard(
        modifier = Modifier.fillMaxWidth().testTag(tag),
        shape = RoundedCornerShape(18.dp),
        colors = androidx.compose.material3.CardDefaults.outlinedCardColors(containerColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.94f)),
    ) {
        Row(Modifier.fillMaxWidth().padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = CircleShape, modifier = Modifier.size(40.dp)) {
                Box(contentAlignment = Alignment.Center) { Image(painterResource(icon), null, Modifier.size(24.dp)) }
            }
            Spacer(Modifier.width(12.dp))
            Column {
                Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                Text(status, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.primary)
                Text(supporting, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun SectionLabel(text: String) {
    Text(
        text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        letterSpacing = 1.2.sp,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(top = 16.dp, bottom = 2.dp),
    )
}

@Composable
private fun HelpRow(icon: Int, title: String, onClick: () -> Unit, tag: String) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClickLabel = title, onClick = onClick)
            .padding(vertical = 14.dp)
            .testTag(tag),
    ) {
        Icon(
            painterResource(icon),
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.size(22.dp),
        )
        Spacer(Modifier.width(14.dp))
        Text(title, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
        Icon(
            Icons.AutoMirrored.Filled.KeyboardArrowRight,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
