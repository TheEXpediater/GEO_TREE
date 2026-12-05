package com.geotree.app.feature.help

import com.geotree.app.feature.tutorial.isTutorialRoute
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The question mark only asks for confirmation; the tutorial is the only thing it can open. */
class HelpConfirmationTest {

    @Test
    fun `help tap opens the confirmation without opening the tutorial`() {
        var opened = 0
        val help = HelpConfirmation { opened++ }

        help.onHelpTapped()

        assertTrue(help.visible)
        assertEquals(0, opened)
    }

    @Test
    fun `cancel closes the dialog and does not navigate`() {
        var opened = 0
        val help = HelpConfirmation { opened++ }
        help.onHelpTapped()

        help.cancel()

        assertFalse(help.visible)
        assertEquals(0, opened)
    }

    @Test
    fun `open guide closes the dialog and opens the tutorial once`() {
        var opened = 0
        val help = HelpConfirmation { opened++ }
        help.onHelpTapped()

        help.confirm()

        assertFalse(help.visible)
        assertEquals(1, opened)
    }

    @Test
    fun `repeated taps and confirms open only one tutorial`() {
        var opened = 0
        val help = HelpConfirmation { opened++ }

        repeat(3) { help.onHelpTapped() }
        help.confirm()
        help.confirm()

        assertFalse(help.visible)
        assertEquals(1, opened)
    }

    @Test
    fun `confirm without a visible dialog does nothing`() {
        var opened = 0
        val help = HelpConfirmation { opened++ }

        help.confirm()

        assertEquals(0, opened)
    }

    @Test
    fun `tutorial destination is recognised in both variants`() {
        assertTrue("tutorial?firstRun=true".isTutorialRoute())
        assertTrue("tutorial?firstRun=false".isTutorialRoute())
        assertFalse("dashboard".isTutorialRoute())
        assertFalse("leaf_condition/spotting".isTutorialRoute())
        assertFalse(null.isTutorialRoute())
    }
}
