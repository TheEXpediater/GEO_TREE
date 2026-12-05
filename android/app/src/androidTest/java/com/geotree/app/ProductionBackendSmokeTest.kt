package com.geotree.app

import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry
import com.geotree.app.appContainer
import java.net.HttpURLConnection
import java.net.URL
import java.io.File
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import retrofit2.HttpException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Read-only connectivity checks against the API URL compiled into the release app. */
class ProductionBackendSmokeTest {
    @Test
    fun productionHealthAndProtectedReadRoute() {
        runBlocking {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val config = context.appContainer.backendConfig
        val baseUrl = config.current().trimEnd('/')
        assertEquals(config.defaultBaseUrl.trimEnd('/'), baseUrl)
        assertEquals("https://geo-tree.onrender.com", baseUrl)
        assertTrue(baseUrl.startsWith("https://"))
        assertTrue(!baseUrl.contains("localhost") && !baseUrl.contains("127.0.0.1")
                && !baseUrl.contains("10.0.2.2") && !baseUrl.contains(".docker"))

        val health = config.let { context.appContainer.apiProvider.api().health() }
        assertEquals("ok", health.status)
        assertEquals("geo-tree-api", health.service)
        assertEquals("ok", health.database)

        // SessionStore.current() primes the app's token provider; Retrofit then uses the same
        // bearer interceptor and API contract as normal synchronization. Never write/read a token.
        val container = context.appContainer
        val session = container.sessionStore.current()
        var authenticatedReadCount: Int? = null
        var authenticatedReadStatus: String? = null
        var unauthenticatedStatus: Int? = null
        if (session != null) {
            try {
                authenticatedReadCount = container.apiProvider.api().changes(0, 1).items.size
                authenticatedReadStatus = "HTTP_200"
            } catch (e: HttpException) {
                if (e.code() != 401) throw e
                authenticatedReadStatus = "HTTP_401_REJECTED"
            }
        } else {
            val protectedRead = URL("$baseUrl/api/v1/trees/changes?after_version=0&limit=1")
                .openConnection() as HttpURLConnection
            protectedRead.connectTimeout = 20_000
            protectedRead.readTimeout = 30_000
            protectedRead.requestMethod = "GET"
            unauthenticatedStatus = protectedRead.responseCode
            protectedRead.disconnect()
            assertEquals(401, unauthenticatedStatus)
        }
        val report = JSONObject()
            .put("baseUrl", baseUrl)
            .put("service", health.service)
            .put("health", health.status)
            .put("database", health.database)
            .put("authenticatedSessionPresent", session != null)
            .put("sessionExpiredLocally", session?.isExpired(System.currentTimeMillis()))
            .put("authenticatedReadItems", authenticatedReadCount)
            .put("authenticatedReadStatus", authenticatedReadStatus)
            .put("unauthenticatedReadStatus", unauthenticatedStatus)
            .toString()
        val reportFile = File(context.filesDir, "parity/backend_smoke.json")
        reportFile.parentFile?.mkdirs()
        reportFile.writeText(report)
        Log.i("V19BackendSmoke", report)
        }
    }
}
