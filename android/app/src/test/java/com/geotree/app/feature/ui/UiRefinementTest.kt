package com.geotree.app.feature.ui

import com.geotree.app.core.session.Session
import com.geotree.app.core.session.SessionState
import com.geotree.app.feature.leafassessment.LeafCondition
import com.geotree.app.feature.leafassessment.LeafGuide
import com.geotree.app.feature.leafassessment.LEAF_GUIDE_NOTE
import com.geotree.app.feature.locator.map.MapSourceSettings
import com.geotree.app.feature.locator.map.MapSourceType
import com.geotree.app.feature.navigation.TabAction
import com.geotree.app.feature.navigation.TopLevelTab
import com.geotree.app.feature.navigation.tabActionFor
import com.geotree.app.feature.settings.SyncRowAction
import com.geotree.app.feature.settings.syncRowState
import com.geotree.app.feature.splash.SplashDestination
import com.geotree.app.feature.splash.startDestination
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Pure decisions behind the UI revision: tabs, settings rows, auth gate and leaf content. */
class UiRefinementTest {

    // --- Navigation ---------------------------------------------------------------------------

    @Test
    fun `home always resolves to the home root from a leaf page`() {
        assertEquals(TabAction.Navigate(restoreState = true), tabActionFor(TopLevelTab.Home, "leaf_guide"))
        assertEquals(TabAction.Navigate(restoreState = true), tabActionFor(TopLevelTab.Home, "leaf_condition/spotting"))
        assertEquals(TabAction.PopToRoot, tabActionFor(TopLevelTab.Home, "dashboard"))
    }

    @Test
    fun `leaf tab re-entry clears a condition detail page`() {
        assertEquals(TabAction.PopToRoot, tabActionFor(TopLevelTab.Leaf, "leaf_condition/powdery_mildew"))
        assertEquals(TabAction.PopToRoot, tabActionFor(TopLevelTab.Leaf, "leaf_guide"))
        val entering = tabActionFor(TopLevelTab.Leaf, "dashboard")
        assertEquals(TabAction.Navigate(restoreState = false), entering)
    }

    @Test
    fun `map and settings keep their own state when re-entered`() {
        assertEquals(TabAction.PopToRoot, tabActionFor(TopLevelTab.Map, "map"))
        assertEquals(TabAction.PopToRoot, tabActionFor(TopLevelTab.Settings, "settings"))
        assertEquals(TabAction.Navigate(restoreState = true), tabActionFor(TopLevelTab.Settings, "leaf_guide"))
    }

    @Test
    fun `leaf condition pages belong to the leaf tab`() {
        assertTrue(TopLevelTab.Leaf.owns("leaf_guide"))
        assertTrue(TopLevelTab.Leaf.owns("leaf_condition/healthy"))
        assertFalse(TopLevelTab.Home.owns("leaf_condition/healthy"))
        assertEquals("leaf_condition/powdery_mildew", TopLevelTab.forCondition("powdery_mildew"))
    }

    // --- Authentication gate ------------------------------------------------------------------

    @Test
    fun `only a valid session enters the app`() {
        assertEquals(SplashDestination.Login, startDestination(SessionState.NONE))
        assertEquals(SplashDestination.LoginExpired, startDestination(SessionState.EXPIRED))
        assertEquals(SplashDestination.Main, startDestination(SessionState.VALID))
    }

    // --- Settings rows ------------------------------------------------------------------------

    @Test
    fun `sync row reports only states the local queue supports`() {
        assertEquals("Synced", syncRowState(0, hasRecords = true, running = false, needsSignIn = false, online = true).label)
        assertEquals(SyncRowAction.NONE, syncRowState(0, true, false, false, true).action)

        val needsSync = syncRowState(2, true, false, false, true)
        assertEquals("Needs sync", needsSync.label)
        assertEquals(SyncRowAction.SYNC_NOW, needsSync.action)

        val signIn = syncRowState(2, true, false, true, true)
        assertEquals("Sign-in required", signIn.label)
        assertEquals(SyncRowAction.SIGN_IN, signIn.action)

        assertEquals("Offline", syncRowState(2, true, false, false, false).label)
        assertEquals("No trees yet", syncRowState(0, false, false, false, true).label)
        assertEquals("Syncing…", syncRowState(2, true, running = true, needsSignIn = false, online = true).label)
    }

    @Test
    fun `map source defaults to offline and only changes on an explicit value`() {
        assertEquals(MapSourceType.OFFLINE_PSAU, MapSourceSettings.parse(null))
        assertEquals(MapSourceType.OFFLINE_PSAU, MapSourceSettings.parse(""))
        assertEquals(MapSourceType.OFFLINE_PSAU, MapSourceSettings.parse("OFFLINE_PACKAGE"))
        assertEquals(MapSourceType.ONLINE_DEV, MapSourceSettings.parse("ONLINE_DEV"))
    }

    @Test
    fun `field tester is displayed as user without changing the stored role`() {
        val fieldTester = Session("t", "field@example.com", 1L, role = "FIELD_TESTER")
        assertEquals("FIELD_TESTER", fieldTester.role)
        assertEquals("User", fieldTester.roleLabel)
        assertEquals("Admin", fieldTester.copy(role = "ADMIN").roleLabel)
        assertNull(fieldTester.copy(role = null).roleLabel)
    }

    // --- Leaf educational content -------------------------------------------------------------

    @Test
    fun `leaf guide covers the three canonical conditions in order`() {
        assertEquals(
            listOf("Healthy", "Spotting", "Powdery Mildew"),
            LeafGuide.conditions.map { it.condition.label },
        )
        assertEquals(LeafCondition.entries.toList(), LeafGuide.conditions.map { it.condition })
    }

    @Test
    fun `each condition has the required educational sections`() {
        val required = listOf(
            "Visible characteristics",
            "Distinguishing signs",
            "What to examine",
            "What to document",
            "Interpretation",
        )
        LeafGuide.conditions.forEach { info ->
            assertEquals(info.condition.label, required, info.sections.map { it.title })
            assertTrue(info.summary.isNotBlank())
            info.sections.forEach { section -> section.paragraphs.forEach { assertTrue(it.isNotBlank()) } }
        }
        LeafGuide.conditions.forEach { assertFalse(it.sections.any { s -> s.paragraphs.any { p -> p.contains("Illustration only") } }) }
        assertFalse(LeafGuide.conditions.any { info -> info.sections.any { it.title.contains("advice", ignoreCase = true) } })
        assertFalse(LeafGuide.conditions.any { info -> info.sections.flatMap { it.paragraphs }.any { it.contains("fungicide", ignoreCase = true) } })
        assertTrue(LEAF_GUIDE_NOTE.contains("not a confirmed diagnosis"))
    }

    @Test
    fun `condition routes resolve to the matching shared content and field photos`() {
        LeafGuide.conditions.forEach { info ->
            assertEquals(info.condition, LeafCondition.fromKey(info.condition.key))
            assertTrue(info.condition.markerImage != 0)
            assertTrue(info.condition.thumbnailImage != 0)
            assertTrue(info.condition.fieldImage != 0)
        }
        assertEquals(
            listOf(
                "Evenly green, intact leaves with no powder, spots or curling.",
                "Distinct dark, brown or greyish spots on the leaf blade.",
                "A white to grey powdery coating on the leaf surface.",
            ),
            LeafGuide.conditions.map { it.summary },
        )
        assertNull(LeafCondition.fromKey("unknown"))
    }
}
