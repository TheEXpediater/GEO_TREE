package com.geotree.app.feature.tutorial

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.geotree.app.R

private val TutorialIvory = Color(0xFFF5F1E6)
private val TutorialForest = Color(0xFF173D2B)
private val TutorialSage = Color(0xFFE3EBCD)
private val TutorialBorder = Color(0xFFDAD6C5)
private val TutorialSecondary = Color(0xFF62675F)

data class TutorialStep(val title: String, val body: String, val image: Int)

val tutorialSteps = listOf(
    TutorialStep(
        "Enable GPS",
        "Turn on device Location or GPS and allow VANE to access your location so it can save tree coordinates. A GPS fix does not need mobile data.",
        R.drawable.vane_tutorial_step_01_enable_gps,
    ),
    TutorialStep(
        "Go to the Tree",
        "Visit the tamarind tree, start a tree tag, get a location fix, and save it. Tree records are stored on this device first, so you can save without internet.",
        R.drawable.vane_tutorial_step_02_visit_tree,
    ),
    TutorialStep(
        "Find on Map",
        "Open Map to find your saved tree marker. Select the marker to view the tree's recorded location and details.",
        R.drawable.vane_tutorial_step_03_find_on_map,
    ),
    TutorialStep(
        "Capture a Leaf",
        "Open the tree record and use its leaf-assessment action to take or select a clear leaf photograph for assessment.",
        R.drawable.vane_tutorial_step_04_capture_leaf,
    ),
    TutorialStep(
        "Sync Your Data",
        "When internet is available and you are signed in, sync saved tree locations and assessment records to the server. Check Sync Status in Settings for the result.",
        R.drawable.vane_tutorial_step_05_sync_data,
    ),
)

const val tutorialOfflineCopy = "Tree tags and leaf assessment records are saved on this device first. The leaf check runs on-device. Sync needs an internet connection and a valid sign-in; check Sync Status in Settings."

/** True for the tutorial route in either variant, so a repeated help tap cannot stack a second copy. */
fun String?.isTutorialRoute(): Boolean = this == "tutorial?firstRun=true" || this == "tutorial?firstRun=false"

fun tutorialNextPage(index: Int): Int = (index + 1).coerceAtMost(tutorialSteps.lastIndex)
fun tutorialPreviousPage(index: Int): Int = (index - 1).coerceAtLeast(0)

@Composable
fun TutorialScreen(onExit: () -> Unit, onComplete: () -> Unit) {
    var index by rememberSaveable { mutableIntStateOf(0) }
    val step = tutorialSteps[index]
    val scrollState = rememberScrollState()

    LaunchedEffect(index) {
        scrollState.scrollTo(0)
    }

    BackHandler {
        if (index > 0) index = tutorialPreviousPage(index) else onExit()
    }

    Scaffold(
        containerColor = Color.Transparent,
        contentWindowInsets = WindowInsets(0.dp),
        bottomBar = {
            TutorialActions(
                index = index,
                onBack = { if (index > 0) index = tutorialPreviousPage(index) },
                onNext = { index = tutorialNextPage(index) },
                onFinish = onComplete,
            )
        },
    ) { insets ->
        BoxWithConstraints(Modifier.fillMaxSize().background(TutorialIvory).padding(insets)) {
            val illustrationHeight = (maxHeight * 0.35f).coerceIn(240.dp, 286.dp)
            Image(
                painter = painterResource(R.drawable.vane_tutorial_botanical_background_reference),
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize(),
                alpha = 0.28f,
            )

            Column(
                modifier = Modifier.fillMaxSize().statusBarsPadding()
                    .testTag("app_tutorial")
                    .semantics { contentDescription = "Tutorial step ${index + 1} of ${tutorialSteps.size}" },
            ) {
                Column(Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 8.dp)) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = "How to Use VANE",
                            style = MaterialTheme.typography.titleLarge.copy(fontSize = 20.sp),
                            color = TutorialForest,
                            fontWeight = FontWeight.Bold,
                        )
                        Spacer(Modifier.weight(1f))
                        TextButton(
                            onClick = onExit,
                            modifier = Modifier.height(48.dp).testTag("tutorial_skip"),
                        ) {
                            Text("Skip", color = TutorialForest)
                        }
                    }
                    Text(
                        text = "Follow these simple steps to start monitoring your tamarind trees.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = TutorialSecondary,
                        modifier = Modifier.padding(top = 2.dp),
                    )
                    Spacer(Modifier.height(16.dp))
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = "${index + 1} of ${tutorialSteps.size}",
                            style = MaterialTheme.typography.labelLarge,
                            color = TutorialForest,
                            modifier = Modifier.testTag("tutorial_progress_text")
                                .semantics { contentDescription = "Step ${index + 1} of ${tutorialSteps.size}" },
                        )
                        Spacer(Modifier.weight(1f))
                        Text(
                            text = step.title,
                            style = MaterialTheme.typography.labelLarge,
                            color = TutorialSecondary,
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        tutorialSteps.indices.forEach { segment ->
                            Surface(
                                color = if (segment <= index) TutorialForest else TutorialBorder,
                                shape = CircleShape,
                                modifier = Modifier.weight(1f).height(6.dp)
                                    .testTag("tutorial_progress_segment_${segment + 1}"),
                            ) {}
                        }
                    }
                }
                Column(
                    modifier = Modifier.weight(1f).fillMaxWidth()
                        .verticalScroll(scrollState)
                        .padding(horizontal = 24.dp),
                ) {
                    Spacer(Modifier.height(22.dp))
                    Card(
                        modifier = Modifier.fillMaxWidth().height(illustrationHeight)
                            .testTag("tutorial_illustration_${index + 1}"),
                        shape = RoundedCornerShape(22.dp),
                        colors = CardDefaults.cardColors(containerColor = Color(0xFFFFFDF7)),
                        border = BorderStroke(1.dp, TutorialBorder),
                        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
                    ) {
                        Image(
                            painter = painterResource(step.image),
                            contentDescription = "Illustration for step ${index + 1}: ${step.title}",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier.fillMaxSize().padding(8.dp).clip(RoundedCornerShape(16.dp)),
                        )
                    }
                    Spacer(Modifier.height(26.dp))
                    Text(
                        text = step.title,
                        style = MaterialTheme.typography.headlineSmall.copy(fontSize = 24.sp),
                        fontWeight = FontWeight.Bold,
                        color = TutorialForest,
                        modifier = Modifier.testTag("tutorial_title_${index + 1}"),
                    )
                    Text(
                        text = step.body,
                        style = MaterialTheme.typography.bodyLarge,
                        color = TutorialSecondary,
                        modifier = Modifier.padding(top = 12.dp).testTag("tutorial_body_${index + 1}"),
                    )
                    if (index == 1) {
                        OfflineReadyCard(Modifier.fillMaxWidth().padding(top = 14.dp))
                    }
                    Text(
                        text = "Illustrations are for guidance and are not field evidence.",
                        style = MaterialTheme.typography.bodySmall,
                        color = TutorialSecondary,
                        modifier = Modifier.padding(top = 18.dp, bottom = 12.dp).testTag("tutorial_artwork_note"),
                    )
                }
            }
        }
    }
}

@Composable
private fun TutorialActions(
    index: Int,
    onBack: () -> Unit,
    onNext: () -> Unit,
    onFinish: () -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth().background(TutorialIvory.copy(alpha = 0.97f))
            .navigationBarsPadding().padding(horizontal = 20.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (index > 0) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier.weight(1f).height(52.dp).testTag("tutorial_back"),
                shape = RoundedCornerShape(16.dp),
            ) {
                Text("Back")
            }
        }
        Button(
            onClick = if (index == tutorialSteps.lastIndex) onFinish else onNext,
            modifier = Modifier.weight(1f).height(52.dp)
                .testTag(if (index == tutorialSteps.lastIndex) "tutorial_finish" else "tutorial_next"),
            shape = RoundedCornerShape(16.dp),
        ) {
            Text(if (index == tutorialSteps.lastIndex) "Finish" else "Next")
        }
    }
}

@Composable
private fun OfflineReadyCard(modifier: Modifier = Modifier) {
    Card(
        modifier = modifier.testTag("tutorial_offline_ready"),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = TutorialSage.copy(alpha = 0.96f)),
        border = BorderStroke(1.dp, TutorialBorder),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.Top,
        ) {
            Image(
                painter = painterResource(R.drawable.vane_icon_info),
                contentDescription = null,
                modifier = Modifier.size(26.dp).padding(top = 2.dp),
            )
            Column {
                Text("Offline Ready", style = MaterialTheme.typography.titleMedium, color = TutorialForest)
                Text(
                    tutorialOfflineCopy,
                    style = MaterialTheme.typography.bodyMedium,
                    color = TutorialSecondary,
                    modifier = Modifier.padding(top = 4.dp).testTag("tutorial_offline_copy"),
                )
            }
        }
    }
}
