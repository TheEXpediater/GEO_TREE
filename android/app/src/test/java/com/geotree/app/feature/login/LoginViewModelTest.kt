package com.geotree.app.feature.login

import com.geotree.app.BuildConfig
import com.geotree.app.core.session.SessionStore
import com.geotree.app.data.repository.AuthRepository
import com.geotree.app.testing.FakeGeoTreeServer
import com.geotree.app.testing.testDataStore
import java.io.IOException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

@OptIn(ExperimentalCoroutinesApi::class)
class LoginViewModelTest {
    @get:Rule val temp = TemporaryFolder()

    private val dispatcher = StandardTestDispatcher()
    private val storeScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private val server = FakeGeoTreeServer()
    private lateinit var sessionStore: SessionStore
    private var afterSignInCalls = 0

    @Before
    fun setUp() {
        Dispatchers.setMain(dispatcher)
        sessionStore = SessionStore(testDataStore(temp.newFolder(), storeScope))
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        storeScope.cancel()
    }

    private fun viewModel(email: String? = "admin@gmail.com", password: String? = "admin123"): LoginViewModel {
        return LoginViewModel(
            authRepository = AuthRepository({ server }, sessionStore),
            afterSignIn = { afterSignInCalls++ },
        ).also { vm ->
            email?.let(vm::onEmailChange)
            password?.let(vm::onPasswordChange)
        }
    }

    @Test
    fun `login fields start empty when no values are supplied`() {
        val state = viewModel(email = null, password = null).state.value
        assertEquals("", state.email)
        assertEquals("", state.password)
        assertFalse(state.passwordVisible)
    }

    @Test
    fun `explicit debug prefill populates fields without submitting`() {
        val values = resolveLoginPrefill(true, "email-from-local-config", "password-from-local-config")
        val vm = viewModel(values.email, values.password)
        val state = vm.state.value

        assertEquals("email-from-local-config", state.email)
        assertEquals("password-from-local-config", state.password)
        assertFalse(state.passwordVisible)
        assertFalse(state.isLoading)
        assertFalse(state.signedIn)
        assertEquals(0, server.loginCalls)
        assertEquals(0, afterSignInCalls)
    }

    @Test
    fun `prefill is empty unless explicitly enabled with both values`() {
        assertEquals(LoginPrefill("", ""), resolveLoginPrefill(false, "local-email", "local-password"))
        assertEquals(LoginPrefill("", ""), resolveLoginPrefill(true, "local-email", ""))
    }

    @Test
    fun `debug build keeps the standard emulator backend default`() {
        assertTrue(BuildConfig.DEBUG)
        assertEquals("http://10.0.2.2:8000", BuildConfig.DEFAULT_BASE_URL)
    }

    @Test
    fun `empty fields ask for user input without network calls`() = runTest(dispatcher) {
        val vm = viewModel(email = null, password = null)
        assertEquals("", vm.state.value.password)

        vm.submit()
        vm.awaitIdle()

        assertNotNull(vm.state.value.passwordError)
        assertEquals(0, server.loginCalls)
        assertEquals(0, afterSignInCalls)
    }

    @Test
    fun `successful login shows loading then signs in and stores the session`() = runTest(dispatcher) {
        val vm = viewModel()
        vm.submit()
        assertTrue(vm.state.value.isLoading)

        vm.awaitIdle()

        val state = vm.state.value
        assertFalse(state.isLoading)
        assertTrue(state.signedIn)
        assertNull(state.errorMessage)
        assertEquals("token-123", sessionStore.current()!!.accessToken)
        assertEquals(1, afterSignInCalls)
    }

    @Test
    fun `wrong password shows inline error and stays signed out`() = runTest(dispatcher) {
        val vm = viewModel(password = "wrong")
        vm.submit()
        vm.awaitIdle()

        assertFalse(vm.state.value.signedIn)
        assertEquals("Incorrect email or password.", vm.state.value.errorMessage)
        assertNull(sessionStore.current())
        assertEquals(0, afterSignInCalls)
    }

    @Test
    fun `unreachable server shows a friendly network error without exposing endpoint`() = runTest(dispatcher) {
        server.loginFailure = IOException("Failed to connect")
        val vm = viewModel()
        vm.submit()
        vm.awaitIdle()

        val message = vm.state.value.errorMessage
        assertNotNull(message)
        assertTrue(message!!.contains("Check your internet connection"))
        assertTrue(message.contains("saved field records stay on this device"))
        assertFalse(message.contains("10.0.2.2"))
        assertFalse(vm.state.value.isLoading)
    }

    @Test
    fun `invalid input is caught before any network call`() = runTest(dispatcher) {
        val vm = viewModel(email = "not-an-email", password = "")
        vm.submit()
        vm.awaitIdle()

        assertEquals("Enter a valid email address.", vm.state.value.emailError)
        assertEquals("Enter your password.", vm.state.value.passwordError)
        assertEquals(0, server.loginCalls)
    }

    @Test
    fun `duplicate submissions while loading are ignored`() = runTest(dispatcher) {
        val vm = viewModel()
        vm.submit()
        vm.submit()
        vm.submit()
        vm.awaitIdle()
        assertEquals(1, server.loginCalls)
    }

    @Test
    fun `password visibility toggles`() {
        val vm = viewModel()
        vm.togglePasswordVisibility()
        assertTrue(vm.state.value.passwordVisible)
    }
}

/** Session persistence runs on a real IO thread, so wait on state rather than the test scheduler. */
private suspend fun LoginViewModel.awaitIdle() = state.first { !it.isLoading }
