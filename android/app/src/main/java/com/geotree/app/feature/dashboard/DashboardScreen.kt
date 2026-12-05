package com.geotree.app.feature.dashboard

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.layout.ContentScale
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.shape.CircleShape
import com.geotree.app.R
import com.geotree.app.core.database.TreeEntity
import com.geotree.app.core.design.Formatters
import com.geotree.app.core.design.GeoColors
import com.geotree.app.core.design.TreeImage
import com.geotree.app.core.design.VaneMark
import com.geotree.app.core.design.StatusPill
import com.geotree.app.core.design.label
import com.geotree.app.core.design.tone
import com.geotree.app.feature.help.HelpIcon
import com.geotree.app.feature.help.HelpTopic
import com.geotree.app.geoViewModel

private const val HOME_RECENT_TREE_LIMIT = 3
private val HomeHeroGreen = Color(0xFF173D2B)

@Composable
fun DashboardScreen(
    onTagTree: () -> Unit,
    onOpenMap: () -> Unit,
    onOpenAssessmentHistory: () -> Unit,
    onOpenLeafGuide: () -> Unit,
    onOpenTree: (String) -> Unit,
    onSignInToSync: () -> Unit,
    onOpenGuide: () -> Unit,
) {
    val viewModel = geoViewModel { c, _ ->
        DashboardViewModel(
            repository = c.treeRepository,
            locationSource = c.locationClient,
            syncTrigger = c.syncScheduler,
            syncTracker = c.syncStatusTracker,
            backendStatus = c.backendConnection.status,
            backendUrl = c.backendConfig.baseUrl,
            lastSyncAt = c.syncPreferences.lastSuccessfulSyncAt,
            deviceOnline = c.networkMonitor.isConnected,
            offlineMap = c.offlineMapInstaller.state,
            session = c.sessionStore.session,
            unsyncedAssessments = c.leafAssessmentRepository.observeUnsyncedCount(),
            refreshBackend = { c.backendConnection.refreshStatus() },
            refreshLastKnownFix = { c.locationClient.refreshLastKnown() },
        )
    }
    val state by viewModel.state.collectAsStateWithLifecycle()

    LifecycleResumeEffect(Unit) {
        viewModel.refresh()
        onPauseOrDispose { }
    }

    Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        Image(
            painter = painterResource(R.drawable.home_botanical_background),
            contentDescription = null,
            contentScale = ContentScale.FillBounds,
            modifier = Modifier.fillMaxSize().testTag("home_botanical_background"),
        )
        LazyColumn(
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.fillMaxSize().statusBarsPadding().testTag("dashboard"),
        ) {
        item { HomeHeader(onOpenGuide = onOpenGuide) }
        item { TreeOverview(count = state.counts.total, onTagTree = onTagTree) }
        if (state.authRequired) {
            item { SessionExpiredBanner(waiting = state.waitingToSync, onSignIn = onSignInToSync) }
        }
        item { FieldStatus(state = state, onSyncNow = viewModel::syncNow) }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                PrimaryHomeAction("Geo-tag a Tree", R.drawable.ic_my_location, true, onTagTree, "dash_tag_tree", Modifier.weight(1f))
                PrimaryHomeAction("Assessment History", R.drawable.ic_history, false, onOpenAssessmentHistory, "dash_assessment_history", Modifier.weight(1f))
            }
        }
        item { IllustratedShortcut("Open Map", "View your trees on the map", R.drawable.vane_home_open_map_banner, onOpenMap, "dash_open_map", Color(0xFFF3F0DE), mapBanner = true) }
        item { IllustratedShortcut("Leaf Conditions", "Explore the tamarind leaf guide", R.drawable.vane_home_leaf_conditions, onOpenLeafGuide, "dash_leaf_guide", Color(0xFFE7EFD9)) }
        item { SectionLabel("Recent trees") }
        if (state.recentTrees.isEmpty()) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.testTag("dashboard_empty")) {
                    Text("No trees registered on this device yet.", style = MaterialTheme.typography.bodyMedium)
                    TextButton(onClick = onTagTree, contentPadding = PaddingValues(horizontal = 0.dp, vertical = 4.dp)) {
                        Text("Geo-tag your first tree")
                    }
                }
            }
        } else {
            item {
                Column(Modifier.fillMaxWidth().testTag("dashboard_recent_trees")) {
                    state.recentTrees.take(HOME_RECENT_TREE_LIMIT).forEachIndexed { index, tree ->
                        if (index > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                        RecentTreeRow(tree, onClick = { onOpenTree(tree.id) })
                    }
                }
            }
        }
        }
    }
}

@Composable
private fun HomeHeader(onOpenGuide: () -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
    ) {
        VaneMark(size = 40.dp)
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text("VANE", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
            Text("Tamarind tree monitoring", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        HelpIcon(HelpTopic.HOME, onOpenGuide = onOpenGuide)
    }
}

@Composable
private fun TreeOverview(count: Int, onTagTree: () -> Unit) {
    Box(Modifier.fillMaxWidth().height(228.dp).clip(RoundedCornerShape(20.dp)).testTag("dashboard_tree_overview")) {
        Image(
            painter = painterResource(R.drawable.vane_home_hero_orchard),
            contentDescription = "Tamarind orchard",
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
        )
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xCC102B1D), Color(0x99142F21), Color(0xCC102B1D)))))
        Column(Modifier.align(Alignment.BottomStart).padding(20.dp)) {
                Text("Your tamarind trees", style = MaterialTheme.typography.titleMedium, color = Color.White.copy(alpha = 0.9f))
                Text("TREES MONITORED", style = MaterialTheme.typography.labelMedium, letterSpacing = 1.2.sp, color = Color.White.copy(alpha = 0.82f))
                Text(
                    count.toString(),
                    style = MaterialTheme.typography.displaySmall.copy(fontSize = 52.sp, fontWeight = FontWeight.SemiBold),
                    color = Color.White,
                    maxLines = 1,
                    modifier = Modifier.testTag("dashboard_tree_count"),
                )
                Text(
                    if (count == 0) "Tag your first tree to begin."
                    else "Saved on this device",
                    style = MaterialTheme.typography.bodySmall,
                    color = Color.White.copy(alpha = 0.88f),
                )
                if (count == 0) {
                    TextButton(
                        onClick = onTagTree,
                        contentPadding = PaddingValues(horizontal = 0.dp, vertical = 4.dp),
                        modifier = Modifier.testTag("dashboard_empty_register"),
                    ) { Text("Geo-tag a Tree", color = Color.White, fontWeight = FontWeight.SemiBold) }
                }
        }
    }
}

/** One compact line while sign-in is required; field work stays available. */
@Composable
private fun SessionExpiredBanner(waiting: Int, onSignIn: () -> Unit) {
    Surface(
        color = GeoColors.GpsAmberLight,
        shape = MaterialTheme.shapes.medium,
        modifier = Modifier.fillMaxWidth().testTag("signin_to_sync_banner"),
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.padding(start = 14.dp, end = 4.dp, top = 6.dp, bottom = 6.dp),
        ) {
            Column(Modifier.weight(1f)) {
                Text("Sign-in required", style = MaterialTheme.typography.titleSmall, color = Color(0xFF6B4300))
                Text(
                    if (waiting > 0) "$waiting saved record${if (waiting == 1) "" else "s"} stay on this device. Sign in to resume sync."
                    else "Local records stay on this device. Sign in to resume sync.",
                    style = MaterialTheme.typography.bodySmall,
                    color = Color(0xFF6B4300),
                )
            }
            TextButton(onClick = onSignIn, modifier = Modifier.testTag("signin_to_sync")) { Text("Sign in") }
        }
    }
}

private enum class HomeHealth { Healthy, Attention, Transition }

@Composable
private fun FieldStatus(state: DashboardUiState, onSyncNow: () -> Unit) {
    val gpsAvailable = state.gps == GpsAvailability.AVAILABLE
    val syncTransition = state.syncRunning || state.sync.label.startsWith("Syncing")
    val syncHealthy = state.waitingToSync == 0 && !state.authRequired && state.sync.label in setOf("All synced", "No trees yet")
    val syncText = when {
        state.authRequired -> "Sign in to sync"
        syncTransition -> "Syncing…"
        syncHealthy -> "Synced"
        state.sync.label.startsWith("Offline") -> "Needs sync"
        else -> "Needs sync"
    }
    Surface(
        color = Color(0xFFE8EFDE),
        shape = RoundedCornerShape(18.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFD4DFC7)),
        shadowElevation = 2.dp,
        modifier = Modifier.fillMaxWidth().testTag("dashboard_field_status"),
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
        ) {
            HomeHealthItem(
                icon = null,
                title = if (gpsAvailable) "GPS Available" else when (state.gps) {
                    GpsAvailability.PERMISSION_REQUIRED -> "GPS Permission Needed"
                    GpsAvailability.LOCATION_OFF -> "GPS Off"
                    GpsAvailability.AVAILABLE -> "GPS Available"
                },
                health = if (gpsAvailable) HomeHealth.Healthy else HomeHealth.Attention,
                modifier = Modifier.weight(1f).testTag("status_gps"),
            )
            VerticalDivider(Modifier.height(30.dp), color = MaterialTheme.colorScheme.outlineVariant)
            HomeHealthItem(
                icon = R.drawable.ic_sync,
                title = syncText,
                health = when { syncTransition -> HomeHealth.Transition; syncHealthy -> HomeHealth.Healthy; else -> HomeHealth.Attention },
                modifier = Modifier.weight(1f).testTag("status_sync"),
            )
        }
    }
    if (!state.authRequired && state.waitingToSync > 0 && !state.syncRunning) {
        TextButton(onClick = onSyncNow, modifier = Modifier.testTag("dash_sync_now")) { Text("Sync now") }
    }
}

@Composable
private fun HomeHealthItem(icon: Int?, title: String, health: HomeHealth, modifier: Modifier = Modifier) {
    val color = when (health) {
        HomeHealth.Healthy -> Color(0xFF267442)
        HomeHealth.Attention -> Color(0xFFB3261E)
        HomeHealth.Transition -> Color(0xFF9A6500)
    }
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = modifier.heightIn(min = 54.dp).padding(horizontal = 4.dp).semantics { contentDescription = title },
    ) {
        Box(Modifier.size(30.dp).background(Color.White.copy(alpha = 0.72f), CircleShape), contentAlignment = Alignment.Center) {
            if (icon == null) Icon(Icons.Default.LocationOn, contentDescription = null, tint = color, modifier = Modifier.size(22.dp))
            else Icon(painterResource(icon), contentDescription = null, tint = color, modifier = Modifier.size(18.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(if (title.startsWith("GPS")) "GPS" else "Sync", color = Color(0xFF56624F), style = MaterialTheme.typography.labelSmall)
            Text(title, color = color, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold, maxLines = 1)
        }
        when (health) {
            HomeHealth.Healthy -> Icon(Icons.Default.CheckCircle, contentDescription = "Healthy", tint = Color(0xFF267442), modifier = Modifier.size(20.dp))
            HomeHealth.Attention -> Box(Modifier.size(20.dp).background(Color(0xFFB3261E), CircleShape), contentAlignment = Alignment.Center) {
                Icon(Icons.Default.Close, contentDescription = "Needs attention", tint = Color.White, modifier = Modifier.size(14.dp))
            }
            HomeHealth.Transition -> Icon(painterResource(R.drawable.ic_sync), contentDescription = "In progress", tint = color, modifier = Modifier.size(18.dp))
        }
    }
}

@Composable
private fun PrimaryHomeAction(title: String, icon: Int, primary: Boolean, onClick: () -> Unit, tag: String, modifier: Modifier = Modifier) {
    val background = if (primary) Color(0xFF173D2B) else MaterialTheme.colorScheme.surface
    val foreground = if (primary) Color.White else Color(0xFF173D2B)
    Surface(
        color = background,
        contentColor = foreground,
        shape = RoundedCornerShape(18.dp),
        border = if (primary) null else androidx.compose.foundation.BorderStroke(1.dp, Color(0xFF9BA987)),
        modifier = modifier.heightIn(min = 76.dp).clickable(onClickLabel = title, onClick = onClick).testTag(tag),
    ) {
        Row(Modifier.fillMaxWidth().heightIn(min = 76.dp).padding(horizontal = 10.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(painterResource(icon), contentDescription = null, tint = foreground, modifier = Modifier.size(22.dp))
            Spacer(Modifier.width(6.dp))
            Text(title, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold, maxLines = 2, modifier = Modifier.weight(1f))
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = foreground, modifier = Modifier.size(20.dp))
        }
    }
}

@Composable
private fun IllustratedShortcut(title: String, subtitle: String, image: Int, onClick: () -> Unit, tag: String, surface: Color, mapBanner: Boolean = false) {
    Surface(
        color = surface,
        shape = RoundedCornerShape(18.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, surface.copy(red = (surface.red * 0.9f).coerceAtMost(1f))),
        shadowElevation = 2.dp,
        modifier = Modifier.fillMaxWidth().height(108.dp).clickable(onClickLabel = title, onClick = onClick).testTag(tag),
    ) {
        Box(Modifier.fillMaxSize().clip(RoundedCornerShape(18.dp))) {
            if (mapBanner) {
                Image(painterResource(image), contentDescription = null, contentScale = ContentScale.Crop,
                    modifier = Modifier.align(Alignment.CenterEnd).fillMaxHeight().fillMaxWidth(0.62f))
                Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(listOf(surface, surface.copy(alpha = 0.97f), surface.copy(alpha = 0.58f), Color.Transparent), 0f, 1100f)))
            } else {
                Image(painterResource(image), contentDescription = null, contentScale = ContentScale.Fit,
                    modifier = Modifier.align(Alignment.CenterEnd).fillMaxHeight().fillMaxWidth(0.42f).padding(end = 30.dp, top = 8.dp, bottom = 8.dp))
            }
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxSize().padding(start = 16.dp, end = 8.dp)) {
                if (mapBanner) Icon(Icons.Default.LocationOn, contentDescription = null, tint = Color(0xFF173D2B), modifier = Modifier.size(34.dp))
                else Icon(painterResource(R.drawable.ic_leaf), contentDescription = null, tint = Color(0xFF467345), modifier = Modifier.size(28.dp))
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = Color(0xFF173D2B))
                    Text(subtitle, style = MaterialTheme.typography.bodySmall, color = Color(0xFF4E5B4B), maxLines = 2)
                }
                Box(Modifier.size(40.dp).background(Color.White.copy(alpha = 0.76f), CircleShape), contentAlignment = Alignment.Center) {
                    Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = "Open $title", tint = Color(0xFF173D2B))
                }
            }
        }
    }
}

@Composable
private fun SectionLabel(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        modifier = Modifier.padding(top = 4.dp, bottom = 2.dp).testTag("dashboard_section_${text.lowercase().replace(' ', '_')}"),
    )
}

@Composable
private fun RecentTreeRow(tree: TreeEntity, onClick: () -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClickLabel = "Open ${tree.treeCode}", onClick = onClick)
            .padding(horizontal = 4.dp, vertical = 10.dp)
            .testTag("recent_${tree.treeCode}"),
    ) {
        TreeImage(tree, Modifier.size(44.dp).clip(MaterialTheme.shapes.small))
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(tree.treeCode, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
            Text(
                Formatters.shortDateTime(tree.locationCapturedAt),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        StatusPill(tree.syncStatus.label(), tree.syncStatus.tone())
        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
