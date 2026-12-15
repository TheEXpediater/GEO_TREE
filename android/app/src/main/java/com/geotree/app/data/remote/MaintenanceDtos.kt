package com.geotree.app.data.remote

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class MaintenanceItemDto(
    val taskId: String,
    val title: String,
    val description: String? = null,
    val status: String = "PENDING",
    val scheduledFor: String? = null,
    val createdBy: String? = null,
    val createdByName: String? = null,
    val createdAt: String? = null,
    val updatedByName: String? = null,
    val updatedAt: String? = null,
    val completedBy: String? = null,
    val completedByName: String? = null,
    val completedAt: String? = null,
    val completionNote: String? = null,
)

@Serializable
data class MaintenancePlanDto(
    val id: String,
    val treeId: String,
    val source: String = "manual",
    val assessmentId: String? = null,
    val assessmentClass: String? = null,
    val title: String = "Maintenance checklist",
    val createdBy: String? = null,
    val createdByName: String? = null,
    val createdAt: String? = null,
    val items: List<MaintenanceItemDto> = emptyList(),
)

@Serializable
data class FieldNoteDto(
    val id: String,
    val treeId: String,
    val content: String,
    val authorEmail: String? = null,
    val authorName: String? = null,
    val createdAt: String? = null,
    val updatedAt: String? = null,
)

@Serializable
data class TreeMaintenanceDto(
    val treeId: String,
    val treeCode: String? = null,
    val notes: List<FieldNoteDto> = emptyList(),
    val plans: List<MaintenancePlanDto> = emptyList(),
)

@Serializable
data class ReminderDto(
    val id: String,
    val category: String,
    val categoryLabel: String = "",
    val treeId: String,
    val treeCode: String? = null,
    val title: String,
    val message: String = "",
    val dueAt: String? = null,
    val scheduled: Boolean = false,
)

@Serializable
data class ReminderListDto(
    val items: List<ReminderDto> = emptyList(),
)

@Serializable
data class NoteCreateRequestDto(
    val content: String,
    @SerialName("relatedAssessmentId") val relatedAssessmentId: String? = null,
    @SerialName("mobileSyncId") val mobileSyncId: String? = null,
)

@Serializable
data class TaskUpdateRequestDto(
    val status: String? = null,
    val completionNote: String? = null,
    val scheduledFor: String? = null,
    val title: String? = null,
    val description: String? = null,
)
