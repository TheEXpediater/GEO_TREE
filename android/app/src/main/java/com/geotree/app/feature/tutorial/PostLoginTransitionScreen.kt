package com.geotree.app.feature.tutorial

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.geotree.app.core.design.VaneMark
import kotlinx.coroutines.delay
import androidx.compose.runtime.LaunchedEffect

@Composable
fun PostLoginTransitionScreen(
    loadTreeOverview: suspend () -> Unit,
    shouldShowTutorial: suspend () -> Boolean,
    onContinue: () -> Unit,
    onStartTutorial: () -> Unit,
) {
    var ready by rememberSaveable { mutableStateOf(false) }
    val lifecycleOwner = LocalLifecycleOwner.current
    LaunchedEffect(lifecycleOwner) {
        lifecycleOwner.lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            val startedAt = android.os.SystemClock.elapsedRealtime()
            // Read the local dashboard source while the user sees the transition. No network
            // request or additional sync is started here.
            loadTreeOverview()
            val remaining = postLoginTransitionRemainingMillis(startedAt, android.os.SystemClock.elapsedRealtime())
            delay(remaining)
            if (!ready) {
                ready = true
                if (shouldShowTutorial()) onStartTutorial() else onContinue()
            }
        }
    }

    Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center, modifier = Modifier.padding(28.dp)) {
            VaneMark(size = 96.dp)
            Spacer(Modifier.height(12.dp))
            Text("Smart Tamarind Care", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.height(32.dp))
            LinearProgressIndicator(modifier = Modifier.width(152.dp))
            Spacer(Modifier.height(12.dp))
            Text("Preparing your tree overview…", style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("post_login_status"))
        }
    }
}

private const val MIN_VISIBLE_MILLIS = 3_000L

fun postLoginTransitionRemainingMillis(startedAt: Long, currentTime: Long): Long =
    (MIN_VISIBLE_MILLIS - (currentTime - startedAt)).coerceAtLeast(0L)

