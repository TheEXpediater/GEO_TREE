package com.geotree.app.feature.locator

import androidx.compose.ui.graphics.Color
import com.geotree.app.data.remote.ConditionStyleDto
import com.geotree.app.feature.locator.map.ConditionColors
import com.geotree.app.feature.locator.map.ConditionStyleStore
import com.geotree.app.feature.locator.map.MapCategory
import com.geotree.app.testing.testDataStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/** The offline colour cache: defaults without a configuration, last valid configuration afterwards. */
class ConditionStyleStoreTest {
    @get:Rule val temp = TemporaryFolder()

    private fun styles(spotting: String = "#E07A1F", spottingOutline: String = "#FFFFFF") = listOf(
        ConditionStyleDto("healthy", "Healthy", "leaf", "#2E7D4F", "#FFFFFF"),
        ConditionStyleDto("spotting", "Spotting", "orange", spotting, spottingOutline),
        ConditionStyleDto("powdery_mildew", "Powdery Mildew", "white", "#FFFFFF", "#1F3D2B"),
    )

    @Test
    fun `without a saved configuration the app defaults apply`() = runTest {
        val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        try {
            val store = ConditionStyleStore(testDataStore(temp.newFolder(), scope))
            assertEquals(ConditionColors.DEFAULT, store.colors.first())
        } finally {
            scope.cancel()
        }
    }

    @Test
    fun `a saved configuration is written to disk and read back`() = runTest {
        val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        val folder = temp.newFolder()
        try {
            val store = ConditionStyleStore(testDataStore(folder, scope))
            assertTrue(store.save(styles(spotting = "#8A3B5C")))
            assertEquals(Color(0xFF8A3B5C), store.colors.first()[MapCategory.SPOTTING].fill)
            // The colours live in the preferences file, so they survive the next process start.
            val file = java.io.File(folder, "test.preferences_pb")
            assertTrue("the cache must be persisted, not kept in memory", file.isFile && file.length() > 0)
        } finally {
            scope.cancel()
        }
    }

    @Test
    fun `a partial or unusable response leaves the cached colours alone`() = runTest {
        val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        try {
            val store = ConditionStyleStore(testDataStore(temp.newFolder(), scope))
            assertTrue(store.save(styles(spotting = "#8A3B5C")))
            assertFalse("only two conditions: nothing is replaced", store.save(styles().take(2)))
            assertEquals(Color(0xFF8A3B5C), store.colors.first()[MapCategory.SPOTTING].fill)
            assertFalse(store.save(styles(spotting = "not-a-colour")))
            assertEquals(Color(0xFF8A3B5C), store.colors.first()[MapCategory.SPOTTING].fill)
        } finally {
            scope.cancel()
        }
    }

    @Test
    fun `unknown class keys are ignored and unassessed is never configurable`() = runTest {
        val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        try {
            val store = ConditionStyleStore(testDataStore(temp.newFolder(), scope))
            val withUnknown = styles() + ConditionStyleDto("unassessed", "Unassessed", null, "#000000", "#000000")
            assertTrue(store.save(withUnknown))
            assertEquals(Color(0xFF8A8D86), store.colors.first()[MapCategory.UNASSESSED].fill)
        } finally {
            scope.cancel()
        }
    }
}
