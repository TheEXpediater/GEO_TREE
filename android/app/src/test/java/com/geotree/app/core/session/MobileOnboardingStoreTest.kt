package com.geotree.app.core.session

import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import com.geotree.app.testing.testDataStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class MobileOnboardingStoreTest {
    @get:Rule val temp = TemporaryFolder()

    @Test
    fun `tutorial completion persists independently for each authenticated account`() = runTest {
        val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        try {
            val store = MobileOnboardingStore(testDataStore(temp.newFolder(), scope))
            assertTrue(store.shouldShowFirstRunTutorial("one@example.com"))

            store.completeTutorial("One@Example.com")

            assertFalse(store.shouldShowFirstRunTutorial("one@example.com"))
            assertTrue("a different account gets its own first-run tutorial", store.shouldShowFirstRunTutorial("two@example.com"))
            assertTrue("account email keys are case-insensitive", store.tutorialCompleted("ONE@example.com"))
        } finally {
            scope.cancel()
        }
    }

    @Test
    fun `legacy device completion migrates to the first authenticated account`() = runTest {
        val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        try {
            val dataStore = testDataStore(temp.newFolder(), scope)
            dataStore.edit { it[booleanPreferencesKey("field_tutorial_v1_completed")] = true }
            val store = MobileOnboardingStore(dataStore)

            assertFalse(store.shouldShowFirstRunTutorial("existing@example.com"))
            assertTrue(store.shouldShowFirstRunTutorial("another@example.com"))
        } finally {
            scope.cancel()
        }
    }
}
