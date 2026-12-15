package com.geotree.app.data.remote

import okhttp3.MultipartBody
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

/** FastAPI contract. Android talks only to FastAPI, never to MongoDB. */
interface GeoTreeApi {
    @GET("api/v1/health")
    suspend fun health(): HealthDto

    @POST("api/v1/auth/login")
    suspend fun login(@Body body: LoginRequestDto): LoginResponseDto

    @GET("api/v1/auth/me")
    suspend fun me(): UserDto

    @POST("api/v1/trees/sync")
    suspend fun syncTree(@Body body: TreeSyncRequestDto): TreeSyncResponseDto

    @GET("api/v1/trees/changes")
    suspend fun changes(
        @Query("after_version") afterVersion: Long,
        @Query("limit") limit: Int = 200,
    ): TreeChangesDto

    @GET("api/v1/trees/{id}")
    suspend fun tree(@Path("id") id: String): TreeDto

    @Multipart
    @POST("api/v1/trees/{id}/image")
    suspend fun uploadImage(@Path("id") id: String, @Part file: MultipartBody.Part): TreeDto

    // Leaf assessment history (data routes; work without the AI runtime).
    @POST("api/v1/leaf-assessments/sync")
    suspend fun syncLeafAssessment(@Body body: LeafAssessmentSyncRequestDto): LeafAssessmentSyncResponseDto

    @Multipart
    @POST("api/v1/leaf-assessments/{id}/image")
    suspend fun uploadLeafAssessmentImage(@Path("id") id: String, @Part file: MultipartBody.Part): LeafAssessmentRecordDto

    /** Read-only marker colours for the three leaf conditions; works for FIELD_TESTER accounts. */
    @GET("api/v1/condition-styles")
    suspend fun conditionStyles(): ConditionStyleListDto

    @GET("api/v1/leaf-assessments/changes")
    suspend fun leafAssessmentChanges(
        @Query("after_version") afterVersion: Long,
        @Query("limit") limit: Int = 200,
    ): LeafAssessmentChangesDto

    // Field notes, maintenance checklists and reminders (Modules 3.4.16 / 3.4.17).
    @GET("api/v1/maintenance/trees/{treeId}")
    suspend fun treeMaintenance(@Path("treeId") treeId: String): TreeMaintenanceDto

    /** mobileSyncId is the local note id, so a retried request is stored once on the server. */
    @POST("api/v1/maintenance/trees/{treeId}/notes")
    suspend fun createMaintenanceNote(@Path("treeId") treeId: String, @Body body: NoteCreateRequestDto): FieldNoteDto

    @PATCH("api/v1/maintenance/plans/{planId}/items/{taskId}")
    suspend fun updateMaintenanceItem(
        @Path("planId") planId: String,
        @Path("taskId") taskId: String,
        @Body body: TaskUpdateRequestDto,
    ): MaintenancePlanDto

    @GET("api/v1/reminders")
    suspend fun reminders(): ReminderListDto

    companion object {
        const val SERVICE_NAME = "geo-tree-api"
    }
}
