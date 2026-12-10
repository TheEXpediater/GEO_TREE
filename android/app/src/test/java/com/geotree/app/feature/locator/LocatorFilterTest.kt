package com.geotree.app.feature.locator

import com.geotree.app.core.database.AssessmentStatus
import com.geotree.app.core.database.MapTreeRecord
import com.geotree.app.core.database.TreeEntity
import com.geotree.app.core.sync.SyncStatusTracker
import com.geotree.app.data.model.TreeDetails
import com.geotree.app.data.model.TreeDraft
import com.geotree.app.data.repository.CreateTreeResult
import com.geotree.app.data.repository.TreeRepository
import com.geotree.app.feature.locator.map.ConditionColors
import com.geotree.app.feature.locator.map.MapCategory
import com.geotree.app.feature.locator.map.MapSourceType
import com.geotree.app.feature.locator.map.resolveBasemap
import com.geotree.app.feature.navigation.DirectRouteProvider
import com.geotree.app.feature.navigation.FieldNavigationController
import com.geotree.app.testing.FakeLocationSource
import com.geotree.app.testing.FakeTreeDao
import com.geotree.app.testing.gpsFix
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Module 3.4.9: the map's derived categories, layer toggles and combined filters. */
@OptIn(ExperimentalCoroutinesApi::class)
class LocatorFilterTest {
    private val dispatcher = StandardTestDispatcher()
    private val dao = FakeTreeDao()
    private var ids = 0
    private val repository = TreeRepository(dao, clock = { 1_790_000_000_000L + ids }, newId = { "uuid-${++ids}" })
    private val location = FakeLocationSource()
    private val colors = MutableStateFlow(ConditionColors.DEFAULT)
    private var refreshCalls = 0

    @Before
    fun setUp() = Dispatchers.setMain(dispatcher)

    @After
    fun tearDown() = Dispatchers.resetMain()

    private fun viewModel() = LocatorViewModel(
        repository = repository,
        locationSource = location,
        syncTrigger = {},
        syncTracker = SyncStatusTracker(),
        navigation = FieldNavigationController(DirectRouteProvider()),
        basemapSource = flowOf(resolveBasemap(MapSourceType.ONLINE_DEV, null)),
        conditionColorsFlow = colors,
        refreshConditionColors = { refreshCalls++; true },
    )

    private suspend fun tree(code: String, age: Int? = null): TreeEntity {
        val fix = gpsFix(15.2167, 120.6600)
        val draft = TreeDraft(code, null, fix, TreeDetails(age = age))
        return (repository.createTree(draft) as CreateTreeResult.Created).tree
    }

    /** Attaches a latest assessment to an existing tree the way the Room query would report it. */
    private fun assess(tree: TreeEntity, className: String?, at: Long = 1_790_000_000_000L, status: AssessmentStatus? = AssessmentStatus.COMPLETED) {
        dao.mapRecords.value = dao.mapRecords.value + (
            tree.id to MapTreeRecord(tree, "class-$className", className, 0.9f, if (className == null) null else status, if (className == null) null else at)
        )
    }

    @Test
    fun `every tree is visible on open, including unassessed ones`() = runTest {
        val healthy = tree("GEO-TAM-001")
        val spotting = tree("GEO-TAM-002")
        val unassessed = tree("GEO-TAM-003")
        assess(healthy, "Healthy")
        assess(spotting, "Spotting")
        val vm = viewModel()
        advanceUntilIdle()

        assertEquals(MapCategory.entries.toSet(), vm.filters.value.layers)
        assertEquals(3, vm.visibleTrees.value.size)
        assertEquals(
            mapOf(MapCategory.HEALTHY to 1, MapCategory.SPOTTING to 1, MapCategory.POWDERY_MILDEW to 0, MapCategory.UNASSESSED to 1),
            vm.countsByLayer.value,
        )
        assertEquals(MapCategory.UNASSESSED, vm.visibleTrees.value.first { it.tree.id == unassessed.id }.category)
    }

    @Test
    fun `a new assessment changes the marker automatically`() = runTest {
        val target = tree("GEO-TAM-004")
        assess(target, "Healthy")
        val vm = viewModel()
        advanceUntilIdle()
        assertEquals(MapCategory.HEALTHY, vm.visibleTrees.value.single().category)

        // The same Room row is re-read with the newer assessment: no tree edit, no restart.
        assess(target, "Powdery Mildew", at = 1_790_000_100_000L)
        advanceUntilIdle()

        assertEquals(MapCategory.POWDERY_MILDEW, vm.visibleTrees.value.single().category)
        assertEquals(AssessmentStatus.COMPLETED, vm.visibleTrees.value.single().latestStatus)
    }

    @Test
    fun `an uncertain assessment keeps its category`() = runTest {
        val target = tree("GEO-TAM-005")
        assess(target, "Spotting", status = AssessmentStatus.UNCERTAIN)
        val vm = viewModel()
        advanceUntilIdle()

        assertEquals(MapCategory.SPOTTING, vm.visibleTrees.value.single().category)
        assertEquals(AssessmentStatus.UNCERTAIN, vm.visibleTrees.value.single().latestStatus)
    }

    @Test
    fun `turning off a layer hides only that category`() = runTest {
        val healthy = tree("GEO-TAM-006")
        val spotting = tree("GEO-TAM-007")
        assess(healthy, "Healthy")
        assess(spotting, "Spotting")
        val vm = viewModel()
        advanceUntilIdle()

        vm.toggleLayer(MapCategory.HEALTHY)
        advanceUntilIdle()

        assertEquals(listOf("GEO-TAM-007"), vm.visibleTrees.value.map { it.tree.treeCode })
        assertEquals(1, vm.countsByLayer.value[MapCategory.HEALTHY] ?: 0)

        vm.selectAllLayers()
        advanceUntilIdle()
        assertEquals(2, vm.visibleTrees.value.size)

        vm.clearLayers()
        advanceUntilIdle()
        assertTrue(vm.visibleTrees.value.isEmpty())
    }

    @Test
    fun `combined filters narrow the map and reset restores it`() = runTest {
        val young = tree("GEO-TAM-008", age = 3)
        val older = tree("GEO-TAM-009", age = 12)
        assess(young, "Healthy")
        assess(older, "Healthy")
        val vm = viewModel()
        advanceUntilIdle()

        vm.setTreeCodeFilter("008")
        vm.setAgeRange(5, 20)
        advanceUntilIdle()
        assertEquals("filtered out by age", 0, vm.visibleTrees.value.size)
        assertEquals(2, vm.filters.value.activeCount)

        vm.resetFilters()
        advanceUntilIdle()
        assertEquals(2, vm.visibleTrees.value.size)
        assertFalse(vm.filters.value.hasFilter)
        assertNull(vm.filters.value.minAge)
    }

    @Test
    fun `a filtered-out selection is cleared instead of leaving a stale sheet`() = runTest {
        val healthy = tree("GEO-TAM-010")
        val spotting = tree("GEO-TAM-011")
        assess(healthy, "Healthy")
        assess(spotting, "Spotting")
        val vm = viewModel()
        advanceUntilIdle()

        vm.selectTree(healthy.id)
        assertEquals(healthy.id, vm.selectedTreeId.value)

        vm.toggleLayer(MapCategory.HEALTHY)
        advanceUntilIdle()
        assertNull(vm.selectedTreeId.value)
    }

    @Test
    fun `focusing a tree that filters would hide clears the filters`() = runTest {
        val tree = tree("GEO-TAM-012")
        val vm = viewModel()
        advanceUntilIdle()
        vm.updateFilters(MapFilters(treeCode = "NOT-THIS"))
        advanceUntilIdle()
        assertTrue(vm.visibleTrees.value.isEmpty())

        vm.revealTree(tree.id)
        advanceUntilIdle()

        assertFalse(vm.filters.value.hasFilter)
        assertEquals(tree.id, vm.selectedTreeId.value)
    }

    @Test
    fun `condition colours come from the cached configuration`() = runTest {
        val vm = viewModel()
        advanceUntilIdle()
        assertEquals(ConditionColors.DEFAULT, vm.conditionColors.value)

        vm.refreshConditionStyles()
        advanceUntilIdle()
        assertEquals(1, refreshCalls)
    }
}
