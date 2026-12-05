package com.geotree.app

import androidx.test.ext.junit.runners.AndroidJUnit4
import java.net.HttpURLConnection
import java.net.URL
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Verifies that the connected emulator can reach the selected local debug backend host. */
@RunWith(AndroidJUnit4::class)
class LocalDockerReachabilityTest {
    @Test
    fun debugBuildCanReadLocalBackendHealth() {
        val baseUrl = BuildConfig.DEFAULT_BASE_URL
        assertTrue("Expected an emulator-local debug URL, got $baseUrl", baseUrl.startsWith("http://10.0.2.2:8000"))
        val connection = URL("$baseUrl/api/v1/health").openConnection() as HttpURLConnection
        connection.connectTimeout = 5_000
        connection.readTimeout = 5_000
        try {
            assertEquals(200, connection.responseCode)
            assertTrue(connection.inputStream.bufferedReader().use { it.readText() }.contains("\"status\":\"ok\""))
        } finally {
            connection.disconnect()
        }
    }
}
