package com.geotree.app.feature.navigation

/**
 * The four bottom-navigation destinations. [Home] keeps the Dashboard screen; the label is the
 * only thing that changed.
 *
 * [owns] decides tab membership, not just exact route equality: a Leaf condition page belongs to
 * the Leaf tab, so it keeps the bottom bar and is cleared when the tab is re-entered.
 */
enum class TopLevelTab(val route: String, val label: String) {
    Home("dashboard", "Home"),
    Map("map", "Map"),
    Leaf("leaf_guide", "Leaf"),
    Settings("settings", "Settings");

    fun owns(route: String?): Boolean = when (this) {
        Leaf -> route == this.route || route?.startsWith(LEAF_CONDITION_PREFIX) == true
        else -> route == this.route
    }

    companion object {
        const val LEAF_CONDITION_PREFIX = "leaf_condition/"
        fun forCondition(key: String) = "$LEAF_CONDITION_PREFIX$key"
    }
}

sealed interface TabAction {
    /** Already inside this tab: clear its nested pages and show the tab root. */
    data object PopToRoot : TabAction

    /**
     * [restoreState] is false for Leaf so re-entering the tab always shows the conditions list,
     * never a detail page saved from an earlier visit.
     */
    data class Navigate(val restoreState: Boolean) : TabAction
}

fun tabActionFor(tab: TopLevelTab, currentRoute: String?): TabAction =
    if (tab.owns(currentRoute)) TabAction.PopToRoot
    else TabAction.Navigate(restoreState = tab != TopLevelTab.Leaf)
