package com.geotree.app.feature.splash

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.geotree.app.BuildConfig
import com.geotree.app.core.design.GeoColors
import com.geotree.app.core.design.VaneMark
import com.geotree.app.core.session.Session
import com.geotree.app.core.session.SessionState
import com.geotree.app.core.session.sessionState
import com.geotree.app.geoViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

enum class SplashDestination { Login, LoginExpired, Main }

/**
 * Startup routing. Only the locally stored session decides; the backend is never contacted, so a
 * signed-in user reaches the app with Wi-Fi, mobile data and the server all off.
 *
 * An expired session does not enter the app: it opens Login with the "session expired" notice.
 * Local records are kept and never bypass the gate, and no token is treated as valid after expiry.
 */
fun startDestination(state: SessionState): SplashDestination = when (state) {
    SessionState.NONE -> SplashDestination.Login
    SessionState.VALID -> SplashDestination.Main
    SessionState.EXPIRED -> SplashDestination.LoginExpired
}

data class SplashUiState(
    val step: String = "Starting…",
    val error: String? = null,
    val destination: SplashDestination? = null,
    val sessionState: SessionState? = null,
)

/** Real initialisation steps, passed as functions so routing can be tested without Android services. */
class SplashViewModel(
    private val openLocalRecords: suspend () -> Unit,
    private val prepareOfflineMap: suspend () -> Unit,
    private val restoreSession: suspend () -> Session?,
    private val prepareApiClient: suspend () -> Unit,
    private val scheduleSync: () -> Unit,
    private val clock: () -> Long = System::currentTimeMillis,
    private val monotonicClock: () -> Long = { android.os.SystemClock.elapsedRealtime() },
    private val minimumVisibleMillis: Long = 3_000L,
) : ViewModel() {
    private val _state = MutableStateFlow(SplashUiState())
    val state: StateFlow<SplashUiState> = _state.asStateFlow()

    init {
        start()
    }

    fun start() {
        _state.value = SplashUiState()
        viewModelScope.launch {
            val visibleSince = monotonicClock()
            try {
                _state.value = SplashUiState(step = "Opening field records…")
                openLocalRecords()
                // First launch copies the bundled field map once; later launches only check metadata.
                // A problem here never blocks field work: the map reports it, trees and GPS still work.
                _state.value = SplashUiState(step = "Preparing offline field map…")
                prepareOfflineMap()
                _state.value = SplashUiState(step = "Restoring session…")
                val session = sessionState(restoreSession(), clock())
                _state.value = SplashUiState(step = "Loading server settings…")
                prepareApiClient() // builds the HTTP client only; no request is sent
                // Offline-safe: the work waits for connectivity and a healthy backend. An expired
                // session is not scheduled: sync would only be refused until the user signs in.
                if (session == SessionState.VALID) scheduleSync()
                delay((minimumVisibleMillis - (monotonicClock() - visibleSince)).coerceAtLeast(0L))
                _state.value = SplashUiState(step = "Ready", destination = startDestination(session), sessionState = session)
            } catch (e: Exception) {
                _state.value = SplashUiState(error = "Could not open local records: ${e.message}")
            }
        }
    }
}

@Composable
fun SplashScreen(onReady: (SplashDestination) -> Unit) {
    val viewModel = geoViewModel { c, _ ->
        SplashViewModel(
            openLocalRecords = { c.treeRepository.treeCount() },
            prepareOfflineMap = { c.offlineMapInstaller.ensureInstalled() },
            restoreSession = { c.sessionStore.current() },
            prepareApiClient = {
                c.backendConfig.migrateLegacyLocalOverride() // hosted builds leave old local servers behind
                c.backendConfig.forgetRetiredServer() // the former VPS is gone; fall back to the build default
                c.backendConfig.migrateSavedOverrideToBuildDefaultOnce(BuildConfig.BACKEND_DEFAULT_MIGRATION_ID)
                c.apiProvider.api()
            },
            scheduleSync = {
                c.syncScheduler.requestSync()
                c.syncScheduler.schedulePeriodicSync()
            },
        )
    }
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(state.destination) {
        state.destination?.let(onReady)
    }

    Box(
        Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).testTag("splash"),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.padding(32.dp)) {
            VaneMark(size = 96.dp)
            Spacer(Modifier.height(12.dp))
            Text(
                "Smart Tamarind Care",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary,
            )
            Spacer(Modifier.height(32.dp))
            if (state.error == null) {
                LinearProgressIndicator(modifier = Modifier.width(160.dp))
                Spacer(Modifier.height(12.dp))
                Text(state.step, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            } else {
                Text(
                    state.error!!,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.error,
                    textAlign = TextAlign.Center,
                )
                TextButton(onClick = viewModel::start) { Text("Try again") }
            }
        }
    }
}
