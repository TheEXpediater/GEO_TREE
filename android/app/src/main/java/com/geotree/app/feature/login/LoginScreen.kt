package com.geotree.app.feature.login

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.LocalTextSelectionColors
import androidx.compose.foundation.text.selection.TextSelectionColors
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.error
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.geotree.app.R
import com.geotree.app.core.design.GeoColors
import com.geotree.app.core.design.VaneMark
import com.geotree.app.geoViewModel

@Composable
/**
 * [reauth] = the stored session expired and the user chose "Sign In to Sync": local data stays,
 * the new token replaces the old one, and [onBack] returns to the app without signing in.
 */
fun LoginScreen(onSignedIn: () -> Unit, reauth: Boolean = false, onBack: (() -> Unit)? = null) {
    val viewModel = geoViewModel { c, _ ->
        val prefill = resolveLoginPrefill(
            enabled = com.geotree.app.BuildConfig.DEV_LOGIN_PREFILL_ENABLED,
            email = com.geotree.app.BuildConfig.DEV_LOGIN_EMAIL,
            password = com.geotree.app.BuildConfig.DEV_LOGIN_PASSWORD,
        )
        LoginViewModel(
            authRepository = c.authRepository,
            initialEmail = prefill.email,
            initialPassword = prefill.password,
            afterSignIn = {
                c.syncScheduler.requestSync(replace = true)
                c.syncScheduler.schedulePeriodicSync()
            },
        )
    }
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(state.signedIn) { if (state.signedIn) onSignedIn() }

    BoxWithConstraints(Modifier.fillMaxSize().background(GeoColors.Cream).safeDrawingPadding().imePadding()) {
        val availableHeight = maxHeight
        Image(
            painter = painterResource(R.drawable.home_botanical_background),
            contentDescription = null,
            contentScale = ContentScale.FillBounds,
            modifier = Modifier.fillMaxSize(),
        )
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 24.dp, vertical = 18.dp)
                .widthIn(max = 480.dp)
                .align(Alignment.TopCenter),
        ) {
            if (reauth) {
                ReauthNotice(onBack)
                Spacer(Modifier.height(16.dp))
            }

            BrandHeader()
            Spacer(Modifier.height(30.dp))

            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.Start) {
                Text(
                    "Welcome Back",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    color = GeoColors.ForestDeep,
                )
                Spacer(Modifier.height(5.dp))
                Text(
                    "Sign in to continue monitoring your tamarind trees.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = GeoColors.Stone,
                )
            }
            Spacer(Modifier.height(16.dp))

            CompositionLocalProvider(
                LocalTextSelectionColors provides TextSelectionColors(
                    handleColor = GeoColors.Forest,
                    backgroundColor = GeoColors.Forest.copy(alpha = 0.22f),
                ),
            ) {
                Surface(
                    shape = RoundedCornerShape(24.dp),
                    color = Color(0xFFFFFDF7),
                    contentColor = GeoColors.Charcoal,
                    shadowElevation = 5.dp,
                    border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFFDCE4D1)),
                    modifier = Modifier.fillMaxWidth().testTag("login_form_card"),
                ) {
                    Column(
                        Modifier.padding(horizontal = 20.dp, vertical = 20.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                    Text("Sign in", style = MaterialTheme.typography.titleLarge, color = GeoColors.ForestDeep)

                    OutlinedTextField(
                        value = state.email,
                        onValueChange = viewModel::onEmailChange,
                        label = { Text("Email") },
                        placeholder = { Text("name@example.com") },
                        leadingIcon = {
                            Icon(painterResource(R.drawable.ic_email), contentDescription = null)
                        },
                        singleLine = true,
                        isError = state.emailError != null,
                        supportingText = state.emailError?.let { { Text(it) } },
                        enabled = !state.isLoading,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
                        colors = loginFieldColors(),
                        modifier = Modifier.fillMaxWidth().testTag("login_email"),
                    )
                    OutlinedTextField(
                        value = state.password,
                        onValueChange = viewModel::onPasswordChange,
                        label = { Text("Password") },
                        placeholder = { Text("Enter your password") },
                        leadingIcon = {
                            Icon(painterResource(R.drawable.ic_lock), contentDescription = null)
                        },
                        singleLine = true,
                        isError = state.passwordError != null,
                        supportingText = state.passwordError?.let { { Text(it) } },
                        enabled = !state.isLoading,
                        visualTransformation = if (state.passwordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { viewModel.submit() }),
                        trailingIcon = {
                            IconButton(
                                onClick = viewModel::togglePasswordVisibility,
                                enabled = !state.isLoading,
                                modifier = Modifier.size(48.dp),
                            ) {
                                Icon(
                                    painterResource(if (state.passwordVisible) R.drawable.ic_visibility_off else R.drawable.ic_visibility),
                                    contentDescription = if (state.passwordVisible) "Hide password" else "Show password",
                                    tint = GeoColors.Forest,
                                )
                            }
                        },
                        colors = loginFieldColors(),
                        modifier = Modifier.fillMaxWidth().testTag("login_password"),
                    )
                    state.errorMessage?.let { message ->
                        Surface(color = MaterialTheme.colorScheme.errorContainer, shape = MaterialTheme.shapes.small) {
                            Text(
                                message,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier.padding(12.dp).semantics { error(message) }.testTag("login_error"),
                            )
                        }
                    }
                    Button(
                        onClick = viewModel::submit,
                        enabled = !state.isLoading,
                        shape = RoundedCornerShape(14.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color(0xFF173D2B),
                            contentColor = Color.White,
                            disabledContainerColor = Color(0xFF9AAA9B),
                            disabledContentColor = Color.White,
                        ),
                        modifier = Modifier.fillMaxWidth().height(54.dp).testTag("login_submit"),
                    ) {
                        if (state.isLoading) {
                            CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.5.dp, color = MaterialTheme.colorScheme.onPrimary)
                            Spacer(Modifier.size(10.dp))
                            Text("Signing in…")
                        } else {
                            Text("Sign In", style = MaterialTheme.typography.titleSmall)
                        }
                    }
                    }
                }
            }

            // Use the available portrait height for a calm footer position, while keeping
            // compact screens and the keyboard path free to scroll without forced gaps.
            Spacer(Modifier.height(if (availableHeight > 700.dp) 140.dp else 14.dp))
            Text(
                "VANE  ·  SMART TAMARIND CARE",
                style = MaterialTheme.typography.labelSmall,
                letterSpacing = 1.1.sp,
                color = GeoColors.Moss,
            )
        }
    }
}

@Composable
private fun BrandHeader() {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        VaneMark(size = 54.dp)
        Spacer(Modifier.width(12.dp))
        Column {
            Text("VANE", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.ExtraBold, color = GeoColors.ForestDeep, letterSpacing = 2.sp)
            Text("Smart Tamarind Care", style = MaterialTheme.typography.bodySmall, color = GeoColors.Moss)
        }
    }
}

@Composable
private fun loginFieldColors() = OutlinedTextFieldDefaults.colors(
    focusedTextColor = GeoColors.Charcoal,
    unfocusedTextColor = GeoColors.Charcoal,
    disabledTextColor = GeoColors.Stone,
    errorTextColor = GeoColors.Charcoal,
    focusedContainerColor = Color(0xFFFFFEFA),
    unfocusedContainerColor = Color(0xFFFFFEFA),
    disabledContainerColor = Color(0xFFF4F1E8),
    errorContainerColor = Color(0xFFFFFEFA),
    focusedPlaceholderColor = Color(0xFF73786F),
    unfocusedPlaceholderColor = Color(0xFF73786F),
    disabledPlaceholderColor = Color(0xFF858A81),
    errorPlaceholderColor = Color(0xFF73786F),
    focusedBorderColor = GeoColors.Forest,
    unfocusedBorderColor = Color(0xFFC9D3C2),
    focusedLabelColor = GeoColors.Forest,
    unfocusedLabelColor = GeoColors.Charcoal,
    disabledLabelColor = GeoColors.Stone,
    cursorColor = GeoColors.Forest,
    errorCursorColor = MaterialTheme.colorScheme.error,
    focusedLeadingIconColor = GeoColors.Forest,
    unfocusedLeadingIconColor = GeoColors.Moss,
    errorBorderColor = MaterialTheme.colorScheme.error,
    errorLabelColor = MaterialTheme.colorScheme.error,
    errorLeadingIconColor = MaterialTheme.colorScheme.error,
)

@Composable
private fun ReauthNotice(onBack: (() -> Unit)?) {
    Surface(color = GeoColors.GpsAmberLight, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth().testTag("reauth_notice")) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Sign in to resume synchronization", style = MaterialTheme.typography.titleSmall)
            Text(
                "Your 7-day session has expired. Trees, photos and maps on this device are kept, and field work continues offline.",
                style = MaterialTheme.typography.bodySmall,
            )
            if (onBack != null) {
                TextButton(onClick = onBack, modifier = Modifier.testTag("reauth_back")) { Text("Continue without syncing") }
            }
        }
    }
}
