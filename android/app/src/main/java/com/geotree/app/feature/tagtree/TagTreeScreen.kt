package com.geotree.app.feature.tagtree

import android.Manifest
import android.content.Intent
import android.provider.Settings
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.union
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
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
import androidx.compose.runtime.remember
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.OffsetMapping
import androidx.compose.ui.text.input.TransformedText
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.geotree.app.appContainer
import com.geotree.app.core.camera.CameraCaptureScreen
import com.geotree.app.core.design.VaneMark
import com.geotree.app.core.location.GpsAccuracyPolicy
import com.geotree.app.geoViewModel

@OptIn(ExperimentalMaterial3Api::class, ExperimentalFoundationApi::class)
@Composable
fun TagTreeScreen(onBack: () -> Unit, onSaved: (id: String, treeCode: String) -> Unit) {
    val context = LocalContext.current
    val viewModel = geoViewModel { c, _ ->
        TagTreeViewModel(c.treeRepository, c.locationClient, c.imageStore, onTreeSaved = { c.syncScheduler.requestSync() })
    }
    val state by viewModel.state.collectAsStateWithLifecycle()

    val locationPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        viewModel.onLocationPermissionResult()
    }
    val cameraPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) viewModel.openCamera() else viewModel.onCameraPermissionDenied()
    }

    LaunchedEffect(state.saved) { state.saved?.let { onSaved(it.id, it.treeCode) } }

    // The keyboard is closed only for actions that need the screen (camera, GPS, save, dialogs),
    // never on keystrokes.
    val focusManager = LocalFocusManager.current
    val keyboard = LocalSoftwareKeyboardController.current
    val dismissKeyboard = {
        keyboard?.hide()
        focusManager.clearFocus(force = true)
    }
    val codeFocus = remember { FocusRequester() }
    val codeInView = remember { BringIntoViewRequester() }
    val detailsInView = remember { BringIntoViewRequester() }
    val gpsInView = remember { BringIntoViewRequester() }

    // After a failed save, scroll the first problem into view (and focus the Tree Code when that is it).
    LaunchedEffect(state.attention) {
        when (state.attention?.field) {
            TagTreeField.TREE_CODE -> {
                codeInView.bringIntoView()
                codeFocus.requestFocus()
            }
            TagTreeField.DETAILS -> detailsInView.bringIntoView()
            TagTreeField.LOCATION -> gpsInView.bringIntoView()
            null -> Unit
        }
    }

    if (state.cameraOpen) {
        BackHandler(onBack = viewModel::closeCamera)
        CameraCaptureScreen(
            imageStore = context.appContainer.imageStore,
            onCaptured = viewModel::onImageCaptured,
            onClose = viewModel::closeCamera,
        )
        return
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        VaneMark(size = 28.dp)
                        Spacer(Modifier.size(10.dp))
                        Text("Tag Tree")
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back") }
                },
            )
        },
        bottomBar = {
            SaveBar(saving = state.saving, onSave = {
                dismissKeyboard()
                viewModel.save()
            })
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        Column(
            verticalArrangement = Arrangement.spacedBy(16.dp),
            modifier = Modifier
                .fillMaxSize()
                // Scaffold's bottom padding already includes the Save bar, which itself sits above the
                // keyboard, so the form scrolls in the space between the app bar and the Save bar.
                .padding(padding)
                .consumeWindowInsets(padding)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
        ) {
            TreeImageSection(
                imagePath = state.imagePath,
                message = state.cameraMessage,
                onCapture = {
                    dismissKeyboard()
                    cameraPermission.launch(Manifest.permission.CAMERA)
                },
            )
            OutlinedTextField(
                value = state.treeCode,
                onValueChange = viewModel::onTreeCodeChange,
                label = { Text("Tree Code") },
                placeholder = { Text("GEO-TAM-003") },
                singleLine = true,
                isError = state.treeCodeError != null,
                supportingText = { Text(state.treeCodeError ?: "Human-readable code, unique per tree. e.g. GEO-TAM-003") },
                visualTransformation = UppercaseTransformation,
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Characters, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { dismissKeyboard() }),
                modifier = Modifier
                    .fillMaxWidth()
                    .bringIntoViewRequester(codeInView)
                    .focusRequester(codeFocus)
                    .testTag("tree_code"),
            )
            OptionalDetailsSection(state = state, viewModel = viewModel, modifier = Modifier.bringIntoViewRequester(detailsInView))
            GpsCard(
                location = state.location,
                onAcquire = {
                    dismissKeyboard()
                    viewModel.acquireLocation()
                },
                onRequestPermission = {
                    locationPermission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
                },
                onOpenLocationSettings = { context.startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)) },
                modifier = Modifier.bringIntoViewRequester(gpsInView),
            )
            state.formError?.let { message ->
                Surface(color = MaterialTheme.colorScheme.errorContainer, shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth()) {
                    Text(message, color = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.padding(12.dp).testTag("form_error"))
                }
            }
            Spacer(Modifier.height(8.dp))
        }
    }

    if (state.confirmLowAccuracy) {
        AlertDialog(
            onDismissRequest = viewModel::dismissLowAccuracyDialog,
            title = { Text("Low GPS accuracy") },
            text = { Text("${GpsAccuracyPolicy.LOW_ACCURACY_MESSAGE}\n\nSave Anyway accepts this low-accuracy fix as it is; it does not improve the coordinates. You can recapture instead.") },
            confirmButton = {
                TextButton(onClick = { viewModel.save(confirmLowAccuracy = true) }, modifier = Modifier.testTag("save_anyway")) { Text("Save Anyway") }
            },
            dismissButton = {
                TextButton(onClick = {
                    viewModel.dismissLowAccuracyDialog()
                    viewModel.acquireLocation()
                }) { Text("Recapture") }
            },
        )
    }
}

/** Shows Tree Codes in upper case without rewriting the underlying text (same length, identity offsets). */
internal val UppercaseTransformation = VisualTransformation { text ->
    TransformedText(AnnotatedString(text.text.uppercase()), OffsetMapping.Identity)
}

/** Stays reachable above the soft keyboard (IME) as well as above the navigation bar. */
@Composable
private fun SaveBar(saving: Boolean, onSave: () -> Unit) {
    Surface(tonalElevation = 3.dp, shadowElevation = 6.dp) {
        Button(
            onClick = onSave,
            enabled = !saving,
            modifier = Modifier
                .fillMaxWidth()
                .windowInsetsPadding(WindowInsets.ime.union(WindowInsets.navigationBars))
                .padding(horizontal = 16.dp, vertical = 12.dp)
                .height(54.dp)
                .testTag("save_tag"),
        ) {
            if (saving) {
                CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.5.dp, color = MaterialTheme.colorScheme.onPrimary)
                Spacer(Modifier.size(10.dp))
                Text("Saving…")
            } else {
                Text("Save Tree", fontWeight = FontWeight.SemiBold)
            }
        }
    }
}
