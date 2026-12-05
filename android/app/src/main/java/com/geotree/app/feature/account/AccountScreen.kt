package com.geotree.app.feature.account

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.geotree.app.core.design.Formatters
import com.geotree.app.core.session.Session
import com.geotree.app.core.session.SessionState
import com.geotree.app.core.session.sessionState
import com.geotree.app.core.sync.SyncScheduler
import com.geotree.app.data.repository.AuthRepository
import com.geotree.app.data.repository.SyncCounts
import com.geotree.app.data.repository.TreeRepository
import com.geotree.app.geoViewModel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class AccountUiState(val session: Session?, val sessionState: SessionState, val counts: SyncCounts, val lastSyncAt: Long?)

class AccountViewModel(
    session: kotlinx.coroutines.flow.Flow<Session?>,
    counts: kotlinx.coroutines.flow.Flow<SyncCounts>,
    lastSyncAt: kotlinx.coroutines.flow.Flow<Long?>,
    private val authRepository: AuthRepository,
    private val syncScheduler: SyncScheduler,
    private val clock: () -> Long = System::currentTimeMillis,
) : ViewModel() {
    val currentSession: StateFlow<Session?> = session.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)
    val waitingCounts: StateFlow<SyncCounts> = counts.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), SyncCounts())
    val lastSync: StateFlow<Long?> = lastSyncAt.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)
    fun signOut(onDone: () -> Unit) {
        viewModelScope.launch { syncScheduler.cancelAll(); authRepository.logout(); onDone() }
    }
    fun state(session: Session?, counts: SyncCounts, lastSync: Long?) = AccountUiState(session, sessionState(session, clock()), counts, lastSync)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AccountScreen(
    onBack: () -> Unit,
    onReplayTutorial: () -> Unit,
    onOpenSettings: () -> Unit,
    onSignedOut: () -> Unit,
) {
    val viewModel = geoViewModel { c, _ ->
        AccountViewModel(c.sessionStore.session, c.treeRepository.observeSyncCounts(), c.syncPreferences.lastSuccessfulSyncAt, c.authRepository, c.syncScheduler)
    }
    val session by viewModel.currentSession.collectAsState()
    val counts by viewModel.waitingCounts.collectAsState()
    val lastSync by viewModel.lastSync.collectAsState()
    val state = viewModel.state(session, counts, lastSync)
    var confirmSignOut by remember { mutableStateOf(false) }

    Scaffold(
        topBar = {
            TopAppBar(title = { Text("Account") }, navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") } })
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp)
                .testTag("account_page"),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            OutlinedCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("Signed-in account", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
                    AccountValue("Email", state.session?.email ?: "Not signed in")
                    state.session?.roleLabel?.let { AccountValue("Role", it) }
                    AccountValue("Session", when (state.sessionState) {
                        SessionState.NONE -> "Signed out"
                        SessionState.VALID -> "Signed in"
                        SessionState.EXPIRED -> "Sign-in required to sync"
                    })
                    AccountValue("Application", "VANE")
                    AccountValue("Waiting to sync", (counts.pending + counts.failed + counts.syncing).toString())
                    AccountValue("Last successful sync", lastSync?.let(Formatters::dateTime) ?: "Not yet synced on this device")
                }
            }
            Button(onClick = onReplayTutorial, modifier = Modifier.fillMaxWidth().testTag("account_replay_tutorial")) { Text("Replay Tutorial") }
            OutlinedButton(onClick = onOpenSettings, modifier = Modifier.fillMaxWidth().testTag("account_open_settings")) { Text("Settings and sync") }
            Spacer(Modifier.height(2.dp))
            OutlinedButton(onClick = { confirmSignOut = true }, modifier = Modifier.fillMaxWidth().testTag("account_sign_out")) { Text("Sign Out") }
            Text("Signing out keeps trees, photos, and assessment history saved on this device.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }

    if (confirmSignOut) {
        AlertDialog(
            onDismissRequest = { confirmSignOut = false },
            title = { Text("Sign out?") },
            text = { Text("Your local field records and assessment history will stay on this device." ) },
            confirmButton = { TextButton(onClick = { confirmSignOut = false; viewModel.signOut(onSignedOut) }) { Text("Sign out") } },
            dismissButton = { TextButton(onClick = { confirmSignOut = false }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun AccountValue(label: String, value: String) {
    Column {
        Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.testTag("account_${label.lowercase().replace(' ', '_')}"))
    }
}
