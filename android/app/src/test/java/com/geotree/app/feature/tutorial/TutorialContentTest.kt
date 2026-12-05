package com.geotree.app.feature.tutorial

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TutorialContentTest {
    @Test
    fun `tutorial has five illustrated workflow steps in the requested order`() {
        assertEquals(5, tutorialSteps.size)
        assertEquals(
            listOf("Enable GPS", "Go to the Tree", "Find on Map", "Capture a Leaf", "Sync Your Data"),
            tutorialSteps.map { it.title },
        )
        assertTrue(tutorialSteps.all { it.image != 0 })
        assertTrue(tutorialSteps[0].body.contains("allow VANE to access your location"))
        assertTrue(tutorialSteps[1].body.contains("save without internet"))
        assertTrue(tutorialSteps[2].body.contains("Select the marker"))
        assertTrue(tutorialSteps[3].body.contains("take or select a clear leaf photograph"))
        assertTrue(tutorialSteps[4].body.contains("When internet is available and you are signed in"))
        assertFalse(tutorialSteps[2].body.contains("turn-by-turn"))
    }

    @Test
    fun `next and back move one page and stay inside the five step sequence`() {
        assertEquals(1, tutorialNextPage(0))
        assertEquals(2, tutorialNextPage(1))
        assertEquals(4, tutorialNextPage(3))
        assertEquals(4, tutorialNextPage(4))
        assertEquals(0, tutorialPreviousPage(0))
        assertEquals(1, tutorialPreviousPage(2))
        assertEquals(3, tutorialPreviousPage(4))
    }

    @Test
    fun `tutorial route variants share the existing destination`() {
        assertTrue("tutorial?firstRun=true".isTutorialRoute())
        assertTrue("tutorial?firstRun=false".isTutorialRoute())
        assertFalse("settings".isTutorialRoute())
        assertFalse(null.isTutorialRoute())
    }

    @Test
    fun `offline reminder only describes verified local first storage and sync requirements`() {
        assertTrue(tutorialOfflineCopy.contains("saved on this device first"))
        assertTrue(tutorialOfflineCopy.contains("on-device"))
        assertTrue(tutorialOfflineCopy.contains("valid sign-in"))
        assertTrue(tutorialOfflineCopy.contains("Sync Status in Settings"))
    }

    @Test
    fun `post-login transition waits only for the unelapsed part of three seconds`() {
        assertEquals(3_000L, postLoginTransitionRemainingMillis(100L, 100L))
        assertEquals(1_500L, postLoginTransitionRemainingMillis(100L, 1_600L))
        assertEquals(0L, postLoginTransitionRemainingMillis(100L, 3_200L))
    }
}
