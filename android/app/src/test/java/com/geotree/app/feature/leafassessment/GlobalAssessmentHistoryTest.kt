package com.geotree.app.feature.leafassessment

import com.geotree.app.core.database.AssessmentStatus
import com.geotree.app.core.database.AssessmentWithTreeCode
import com.geotree.app.core.database.LeafAssessmentEntity
import com.geotree.app.core.database.SyncStatus
import org.junit.Assert.assertEquals
import org.junit.Test

class GlobalAssessmentHistoryTest {
    @Test
    fun filtersByTreeCodeAndOutcomeWithoutChangingNewestFirstOrder() {
        val newest = row("new", "TAM-02", AssessmentStatus.UNCERTAIN)
        val other = row("other", "TAM-01", AssessmentStatus.UNCERTAIN)
        val completed = row("completed", "TAM-02", AssessmentStatus.COMPLETED)

        assertEquals(
            listOf("new", "completed"),
            filterAssessments(listOf(newest, other, completed), "tam-02", AssessmentFilter.ALL)
                .map { it.assessment.id },
        )
        assertEquals(
            listOf("new"),
            filterAssessments(listOf(newest, other, completed), "TAM-02", AssessmentFilter.UNCERTAIN)
                .map { it.assessment.id },
        )
    }

    private fun row(id: String, treeCode: String, status: AssessmentStatus) = AssessmentWithTreeCode(
        assessment = LeafAssessmentEntity(
            id = id,
            treeId = "tree-$treeCode",
            imageLocalPath = null,
            remoteImagePath = null,
            classId = null,
            className = if (status.hasResult) "Healthy" else null,
            confidence = null,
            modelName = "internal-model-id",
            modelDisplayName = "internal model display",
            modelVersion = 123,
            status = status,
            errorCode = null,
            errorMessage = null,
            createdAt = 3,
            completedAt = null,
            updatedAt = 3,
            syncStatus = SyncStatus.PENDING,
            serverVersion = null,
            lastSyncError = null,
        ),
        treeCode = treeCode,
    )
}
