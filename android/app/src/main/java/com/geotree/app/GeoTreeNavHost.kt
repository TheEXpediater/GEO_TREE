package com.geotree.app

import androidx.annotation.DrawableRes
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavController
import androidx.navigation.NavDestination
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.navigation
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.geotree.app.feature.account.AccountScreen
import com.geotree.app.feature.dashboard.DashboardScreen
import com.geotree.app.feature.fieldnotes.NotesScreen
import com.geotree.app.feature.notifications.PendingDeepLink
import com.geotree.app.feature.leafassessment.AssessmentDetailScreen
import com.geotree.app.feature.leafassessment.GlobalAssessmentHistoryScreen
import com.geotree.app.feature.leafassessment.LeafConditionDetailScreen
import com.geotree.app.feature.leafassessment.LeafConditionGuideScreen
import com.geotree.app.feature.leafassessment.LeafGuide
import com.geotree.app.feature.leafassessment.LeafAssessmentScreen
import com.geotree.app.feature.locator.LocatorScreen
import com.geotree.app.feature.login.LoginScreen
import com.geotree.app.feature.navigation.TabAction
import com.geotree.app.feature.navigation.TopLevelTab
import com.geotree.app.feature.navigation.tabActionFor
import com.geotree.app.feature.settings.SettingsScreen
import com.geotree.app.feature.splash.SplashDestination
import com.geotree.app.feature.splash.SplashScreen
import com.geotree.app.feature.tagtree.TagTreeScreen
import com.geotree.app.feature.treedetail.TreeDetailScreen
import com.geotree.app.feature.tutorial.PostLoginTransitionScreen
import com.geotree.app.feature.tutorial.TutorialScreen
import com.geotree.app.feature.tutorial.isTutorialRoute
import kotlinx.coroutines.launch

private object Routes {
    const val SPLASH = "splash"
    const val LOGIN = "login"
    /** Login with an optional re-authentication flag (an expired session that needs a new token). */
    const val LOGIN_PATTERN = "login?reauth={reauth}"
    const val REAUTH = "login?reauth=true"

    /** Authenticated shell graph: Home | Map | Leaf | Settings with a persistent bottom bar. */
    const val MAIN = "main"
    const val DASHBOARD = "dashboard"
    const val MAP = "map"
    const val SETTINGS = "settings"
    const val ASSESSMENT_HISTORY = "assessment_history"
    const val LEAF_GUIDE = "leaf_guide"
    const val LEAF_CONDITION_PATTERN = "leaf_condition/{condition}"
    fun leafCondition(key: String) = "leaf_condition/$key"
    const val TUTORIAL_PATTERN = "tutorial?firstRun={firstRun}"
    fun tutorial(firstRun: Boolean) = "tutorial?firstRun=$firstRun"
    const val POST_LOGIN = "post_login_transition"
    const val ACCOUNT = "account"

    const val TAG_TREE = "tag_tree"
    const val TREE_DETAIL = "tree/{id}"
    fun treeDetail(id: String) = "tree/$id"

    const val LEAF_ASSESSMENT = "tree/{id}/leaf"
    fun leafAssessment(id: String) = "tree/$id/leaf"

    // Module 3.4.16: the Notes area is always scoped to one tree.
    const val TREE_NOTES = "tree/{id}/notes"
    fun treeNotes(id: String) = "tree/$id/notes"

    /** One scan by its stable id: the result page right after a scan, or a read-only history entry. */
    const val ASSESSMENT = "assessment/{assessmentId}?result={result}"
    fun assessment(assessmentId: String, asResult: Boolean = false) = "assessment/$assessmentId?result=$asResult"

    /** One-shot request on the Tree Detail entry: scroll to its history (from "View History"). */
    const val SCROLL_TO_HISTORY_KEY = "scroll_to_history"

    /** One-shot requests for the Map, stored on the MAIN graph entry (always on the back stack while signed in). */
    const val FOCUS_TREE_KEY = "focus_tree_id"
    const val SAVED_TREE_CODE_KEY = "saved_tree_code"
    const val NAVIGATE_TREE_KEY = "navigate_tree_id"
}

/**
 * Bottom-navigation semantics. Selecting a tab always resolves to that tab's root: Home is the
 * shell start destination and stays at the bottom of the stack, and a Leaf condition page is
 * cleared when Leaf or Home is selected again.
 */
private fun NavController.navigateToTab(tab: TopLevelTab) {
    when (val action = tabActionFor(tab, currentDestination?.route)) {
        TabAction.PopToRoot -> popBackStack(tab.route, inclusive = false)
        is TabAction.Navigate -> navigate(tab.route) {
            popUpTo(Routes.DASHBOARD) { saveState = true }
            launchSingleTop = true
            restoreState = action.restoreState
        }
    }
}

@Composable
fun GeoTreeNavHost(modifier: Modifier = Modifier) {
    val navController = rememberNavController()
    val backStackEntry by navController.currentBackStackEntryAsState()
    val destination = backStackEntry?.destination
    val showBottomBar = TopLevelTab.entries.any { it.owns(destination?.route) }

    // A reminder tapped in the notification shade opens its tree, or that tree's Notes area.
    val reminderTarget by PendingDeepLink.request.collectAsStateWithLifecycle()
    LaunchedEffect(reminderTarget, destination) {
        val target = reminderTarget ?: return@LaunchedEffect
        val inShell = destination?.hierarchy?.any { it.route == Routes.MAIN } == true
        if (!inShell) return@LaunchedEffect
        PendingDeepLink.consume()
        navController.navigate(if (target.openNotes) Routes.treeNotes(target.treeId) else Routes.treeDetail(target.treeId))
    }

    // Screens own their status-bar insets (the map draws edge-to-edge); the bar owns the bottom.
    Scaffold(
        bottomBar = { if (showBottomBar) GeoTreeBottomBar(destination) { navController.navigateToTab(it) } },
        contentWindowInsets = WindowInsets(0),
        modifier = modifier,
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = Routes.SPLASH,
            modifier = Modifier.padding(padding).consumeWindowInsets(padding),
        ) {
            composable(Routes.SPLASH) {
                SplashScreen(onReady = { next ->
                    val route = when (next) {
                        SplashDestination.Login -> Routes.LOGIN
                        SplashDestination.LoginExpired -> Routes.REAUTH
                        SplashDestination.Main -> Routes.MAIN
                    }
                    navController.navigate(route) { popUpTo(Routes.SPLASH) { inclusive = true } }
                })
            }
            composable(
                Routes.TUTORIAL_PATTERN,
                arguments = listOf(navArgument("firstRun") { type = NavType.BoolType; defaultValue = false }),
            ) { entry ->
                val context = LocalContext.current
                val scope = rememberCoroutineScope()
                val firstRun = entry.arguments?.getBoolean("firstRun") == true
                TutorialScreen(
                    onExit = {
                        scope.launch {
                            val accountEmail = context.appContainer.sessionStore.current()?.email.orEmpty()
                            context.appContainer.onboardingStore.completeTutorial(accountEmail)
                            if (firstRun) navController.navigate(Routes.MAIN) { popUpTo(Routes.TUTORIAL_PATTERN) { inclusive = true } }
                            else navController.popBackStack()
                        }
                    },
                    onComplete = {
                        scope.launch {
                            val accountEmail = context.appContainer.sessionStore.current()?.email.orEmpty()
                            context.appContainer.onboardingStore.completeTutorial(accountEmail)
                            if (firstRun) navController.navigate(Routes.MAIN) { popUpTo(Routes.TUTORIAL_PATTERN) { inclusive = true } }
                            else navController.popBackStack()
                        }
                    },
                )
            }
            composable(Routes.POST_LOGIN) {
                val context = LocalContext.current
                PostLoginTransitionScreen(
                    loadTreeOverview = { context.appContainer.treeRepository.treeCount() },
                    shouldShowTutorial = {
                        val accountEmail = context.appContainer.sessionStore.current()?.email.orEmpty()
                        context.appContainer.onboardingStore.shouldShowFirstRunTutorial(accountEmail)
                    },
                    onContinue = {
                        navController.navigate(Routes.MAIN) { popUpTo(Routes.POST_LOGIN) { inclusive = true } }
                    },
                    onStartTutorial = {
                        navController.navigate(Routes.tutorial(firstRun = true)) {
                            popUpTo(Routes.POST_LOGIN) { inclusive = true }
                        }
                    },
                )
            }
            composable(Routes.ACCOUNT) {
                AccountScreen(
                    onBack = { navController.popBackStack() },
                    onReplayTutorial = { navController.openTutorial() },
                    onOpenSettings = {
                        navController.popBackStack()
                        navController.navigateToTab(TopLevelTab.Settings)
                    },
                    onSignedOut = { navController.navigate(Routes.LOGIN) { popUpTo(Routes.MAIN) { inclusive = true } } },
                )
            }
            composable(
                Routes.LOGIN_PATTERN,
                arguments = listOf(navArgument("reauth") { type = NavType.BoolType; defaultValue = false }),
            ) { entry ->
                val reauth = entry.arguments?.getBoolean("reauth") == true
                // From Settings, Back returns to the app. When startup routes here because the stored
                // session expired, there is nothing behind this screen: signing in is required.
                val canLeave = reauth && navController.previousBackStackEntry != null
                LoginScreen(
                    reauth = reauth,
                    onBack = if (canLeave) ({ navController.popBackStack() }) else null,
                    onSignedIn = {
                        if (canLeave) navController.popBackStack()
                        else navController.navigate(Routes.POST_LOGIN) { popUpTo(Routes.LOGIN_PATTERN) { inclusive = true } }
                    },
                )
            }
            navigation(route = Routes.MAIN, startDestination = Routes.DASHBOARD) {
                composable(Routes.DASHBOARD) {
                    DashboardScreen(
                        onTagTree = { navController.navigate(Routes.TAG_TREE) },
                        onOpenMap = { navController.navigateToTab(TopLevelTab.Map) },
                        onOpenAssessmentHistory = { navController.navigate(Routes.ASSESSMENT_HISTORY) },
                        onOpenLeafGuide = { navController.navigateToTab(TopLevelTab.Leaf) },
                        onOpenTree = { id -> navController.navigate(Routes.treeDetail(id)) },
                        onSignInToSync = { navController.navigate(Routes.REAUTH) },
                        onOpenGuide = { navController.openTutorial() },
                    )
                }
                composable(Routes.MAP) { entry ->
                    val handle = remember(entry) { navController.mainHandle() }
                    LocatorScreen(
                        focusTreeId = handle.getStateFlow<String?>(Routes.FOCUS_TREE_KEY, null),
                        savedTreeCode = handle.getStateFlow<String?>(Routes.SAVED_TREE_CODE_KEY, null),
                        navigateTreeId = handle.getStateFlow<String?>(Routes.NAVIGATE_TREE_KEY, null),
                        onFocusConsumed = {
                            handle[Routes.FOCUS_TREE_KEY] = null
                            handle[Routes.SAVED_TREE_CODE_KEY] = null
                        },
                        onNavigateConsumed = { handle[Routes.NAVIGATE_TREE_KEY] = null },
                        onTagTree = { navController.navigate(Routes.TAG_TREE) },
                        onOpenTree = { id -> navController.navigate(Routes.treeDetail(id)) },
                        onOpenGuide = { navController.openTutorial() },
                    )
                }
                composable(Routes.LEAF_GUIDE) {
                    LeafConditionGuideScreen(
                        onOpenCondition = { condition -> navController.navigate(Routes.leafCondition(condition.key)) },
                        onOpenGuide = { navController.openTutorial() },
                    )
                }
                composable(
                    Routes.LEAF_CONDITION_PATTERN,
                    arguments = listOf(navArgument("condition") { type = NavType.StringType }),
                ) { entry ->
                    val condition = LeafGuide.conditions
                        .map { it.condition }
                        .firstOrNull { it.key == entry.arguments?.getString("condition") }
                    if (condition == null) {
                        LaunchedEffect(Unit) { navController.popBackStack() }
                    } else {
                        LeafConditionDetailScreen(
                            condition = condition,
                            onBack = { navController.popBackStack() },
                            onOpenGuide = { navController.openTutorial() },
                        )
                    }
                }
                composable(Routes.SETTINGS) {
                    SettingsScreen(
                        onSignedOut = { navController.navigate(Routes.LOGIN) { popUpTo(Routes.MAIN) { inclusive = true } } },
                        onSignInToSync = { navController.navigate(Routes.REAUTH) },
                        onOpenMap = { navController.navigateToTab(TopLevelTab.Map) },
                        onOpenAccount = { navController.navigate(Routes.ACCOUNT) },
                        onOpenTutorial = { navController.openTutorial() },
                        onOpenLeafGuide = { navController.navigateToTab(TopLevelTab.Leaf) },
                    )
                }
            }
            composable(Routes.ASSESSMENT_HISTORY) {
                GlobalAssessmentHistoryScreen(
                    onBack = { navController.popBackStack() },
                    onOpenAssessment = { id -> navController.navigate(Routes.assessment(id)) },
                )
            }
            composable(Routes.TAG_TREE) {
                TagTreeScreen(
                    onBack = { navController.popBackStack() },
                    onSaved = { id, code ->
                        // Show the new marker immediately: hand the tree to the Map tab.
                        navController.mainHandle().apply {
                            set(Routes.FOCUS_TREE_KEY, id)
                            set(Routes.SAVED_TREE_CODE_KEY, code)
                        }
                        navController.popBackStack()
                        navController.navigateToTab(TopLevelTab.Map)
                    },
                )
            }
            composable(Routes.TREE_DETAIL, arguments = listOf(navArgument("id") { type = NavType.StringType })) { entry ->
                val scrollToHistory by entry.savedStateHandle.getStateFlow(Routes.SCROLL_TO_HISTORY_KEY, false).collectAsStateWithLifecycle()
                TreeDetailScreen(
                    treeId = requireNotNull(entry.arguments?.getString("id")),
                    onBack = { navController.popBackStack() },
                    onCenterOnMap = { id ->
                        navController.mainHandle()[Routes.FOCUS_TREE_KEY] = id
                        navController.popBackStack()
                        navController.navigateToTab(TopLevelTab.Map)
                    },
                    onNavigate = { id ->
                        navController.mainHandle()[Routes.NAVIGATE_TREE_KEY] = id
                        navController.popBackStack()
                        navController.navigateToTab(TopLevelTab.Map)
                    },
                    onAssessLeaf = { id -> navController.navigate(Routes.leafAssessment(id)) },
                    onOpenNotes = { id -> navController.navigate(Routes.treeNotes(id)) },
                    onOpenAssessment = { assessmentId -> navController.navigate(Routes.assessment(assessmentId)) },
                    scrollToHistory = scrollToHistory,
                    onScrolledToHistory = { entry.savedStateHandle[Routes.SCROLL_TO_HISTORY_KEY] = false },
                )
            }
            composable(Routes.TREE_NOTES, arguments = listOf(navArgument("id") { type = NavType.StringType })) { entry ->
                NotesScreen(
                    treeId = requireNotNull(entry.arguments?.getString("id")),
                    onBack = { navController.popBackStack() },
                )
            }
            composable(Routes.LEAF_ASSESSMENT, arguments = listOf(navArgument("id") { type = NavType.StringType })) { entry ->
                LeafAssessmentScreen(
                    treeId = requireNotNull(entry.arguments?.getString("id")),
                    onBack = { navController.popBackStack() },
                    onOpenLeafGuide = { navController.navigate(Routes.LEAF_GUIDE) },
                    // Tree Detail → Assess Leaf → Result: the capture screen is replaced, so Back returns to the tree.
                    onStarted = { assessmentId ->
                        navController.navigate(Routes.assessment(assessmentId, asResult = true)) {
                            popUpTo(Routes.LEAF_ASSESSMENT) { inclusive = true }
                        }
                    },
                )
            }
            composable(
                Routes.ASSESSMENT,
                arguments = listOf(
                    navArgument("assessmentId") { type = NavType.StringType },
                    navArgument("result") { type = NavType.BoolType; defaultValue = false },
                ),
            ) { entry ->
                AssessmentDetailScreen(
                    assessmentId = requireNotNull(entry.arguments?.getString("assessmentId")),
                    asResult = entry.arguments?.getBoolean("result") == true,
                    onBack = { navController.popBackStack() },
                    onViewHistory = {
                        navController.previousBackStackEntry?.savedStateHandle?.set(Routes.SCROLL_TO_HISTORY_KEY, true)
                        navController.popBackStack()
                    },
                    // "Assess again" is a new scan: its result page replaces this one.
                    onOpenAssessment = { newId ->
                        navController.navigate(Routes.assessment(newId, asResult = true)) {
                            popUpTo(Routes.ASSESSMENT) { inclusive = true }
                        }
                    },
                )
            }
        }
    }
}

private fun NavController.mainHandle(): SavedStateHandle = getBackStackEntry(Routes.MAIN).savedStateHandle

/**
 * Opens the one existing full tutorial. Reachable from the help confirmation and, directly, from
 * Settings. It is pushed on top of the current screen so Back returns there, and a repeated
 * request never stacks a second copy.
 */
private fun NavController.openTutorial() {
    if (currentDestination?.route?.isTutorialRoute() == true) return
    navigate(Routes.tutorial(firstRun = false)) { launchSingleTop = true }
}

@Composable
private fun GeoTreeBottomBar(destination: NavDestination?, onSelect: (TopLevelTab) -> Unit) {
    NavigationBar {
        TopLevelTab.entries.forEach { tab ->
            val selected = tab.owns(destination?.route) ||
                destination?.hierarchy?.any { it.route == tab.route } == true
            NavigationBarItem(
                selected = selected,
                onClick = { onSelect(tab) },
                icon = { TabIcon(tab) },
                label = { Text(tab.label) },
                modifier = Modifier.testTag("tab_${tab.route}"),
            )
        }
    }
}

@Composable
private fun TabIcon(tab: TopLevelTab) {
    when (tab) {
        TopLevelTab.Home -> DrawableIcon(R.drawable.ic_dashboard)
        TopLevelTab.Map -> DrawableIcon(R.drawable.ic_map)
        TopLevelTab.Leaf -> DrawableIcon(R.drawable.ic_leaf)
        TopLevelTab.Settings -> VectorIcon(Icons.Default.Settings)
    }
}

@Composable
private fun DrawableIcon(@DrawableRes id: Int) = Icon(painterResource(id), contentDescription = null)

@Composable
private fun VectorIcon(icon: ImageVector) = Icon(icon, contentDescription = null)
