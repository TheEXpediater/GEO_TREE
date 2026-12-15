import java.security.MessageDigest
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

// Release builds use the hosted Render API by default. Debug builds use the Android emulator alias
// unless overridden by -Pgeotree.baseUrl (for example, the PC's LAN address for a physical-phone APK).
// A release build must use a hosted HTTPS server that is not retired (checked below).
val baseUrlOverride = findProperty("geotree.baseUrl") as String?
val releaseBaseUrl = baseUrlOverride ?: "https://geo-tree.onrender.com"
val localDeveloperProperties = Properties().apply {
    rootProject.file("local.properties").takeIf(File::isFile)?.inputStream()?.use(::load)
}
val debugBaseUrl = baseUrlOverride
    ?: localDeveloperProperties.getProperty("vane.apiBaseUrl")
    ?: "http://10.0.2.2:8000"
// Local one-tap sign-in is opt-in and read only for debug. These values become constants in a
// private debug APK, so keep them in ignored local.properties and leave them blank by default.
val devLoginPrefill = localDeveloperProperties.getProperty("vane.devLoginPrefill")?.toBooleanStrictOrNull() == true
val devLoginEmail = localDeveloperProperties.getProperty("vane.devLoginEmail").orEmpty()
val devLoginPassword = localDeveloperProperties.getProperty("vane.devLoginPassword").orEmpty()
fun buildConfigString(value: String): String = "\"${value.replace("\\", "\\\\").replace("\"", "\\\"").replace("\r", "\\r").replace("\n", "\\n")}\""
// Optional isolated package ID for emulator preview builds. The normal debug/release identity is
// unchanged; this lets UI validation run alongside a newer field APK without replacing its data.
val debugApplicationIdSuffixOverride = findProperty("geotree.debugApplicationIdSuffix") as String?
// Allow a package update over an installed field build without changing the checked-in baseline.
val versionCodeOverride = (findProperty("geotree.versionCode") as String?)?.toIntOrNull()
    ?: if (findProperty("geotree.versionCode") != null) throw GradleException("geotree.versionCode must be an integer") else null
val versionNameOverride = findProperty("geotree.versionName") as String?
val backendDefaultMigrationId = findProperty("geotree.backendDefaultMigrationId") as String? ?: ""

/** Hosts that no longer serve GEO Tree (the former Hostinger VPS expired on 2026-10-19). */
val retiredHosts = setOf("geotree.museuma7k9x3.tech", "geotree.museuma7k9x.tech")

/** localhost, loopback, the emulator alias and private LAN ranges: the development servers. */
fun isLocalServer(url: String): Boolean {
    val host = url.substringAfter("://").substringBefore("/").substringBefore(":").lowercase()
    if (host == "localhost") return true
    val octets = host.split(".").mapNotNull { it.toIntOrNull() }
    if (octets.size != 4) return false
    val (a, b) = octets
    return a == 127 || a == 10 || (a == 172 && b in 16..31) || (a == 192 && b == 168)
}

// Distribution signing. The keystore and its passwords live OUTSIDE the repository in a properties
// file (storeFile, storePassword, keyAlias, keyPassword) passed as
// -Pgeotree.signingProperties=<path>; without it a release build is left unsigned. GEO Tree keeps the
// certificate that signed earlier releases (SHA-256 071b9904…) so installed apps upgrade in place;
// a different key would force every tester to uninstall. See README "Hosted deployment".
val signingProperties = (findProperty("geotree.signingProperties") as String?)?.let { path ->
    val file = File(path)
    if (!file.isFile) throw GradleException("geotree.signingProperties: $path not found")
    Properties().apply { file.inputStream().use(::load) }
}

android {
    namespace = "com.geotree.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.geotree.app"
        minSdk = 26
        targetSdk = 35
        versionCode = versionCodeOverride ?: 16
        versionName = versionNameOverride ?: "0.8.5"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    signingProperties?.let { props ->
        signingConfigs {
            create("distribution") {
                storeFile = File(props.getProperty("storeFile"))
                storePassword = props.getProperty("storePassword")
                keyAlias = props.getProperty("keyAlias")
                keyPassword = props.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            debugApplicationIdSuffixOverride?.takeIf(String::isNotBlank)?.let { suffix ->
                if (!suffix.startsWith(".")) throw GradleException("geotree.debugApplicationIdSuffix must start with a dot")
                applicationIdSuffix = suffix
            }
            buildConfigField("String", "DEFAULT_BASE_URL", "\"$debugBaseUrl\"")
            buildConfigField("String", "DEV_SERVER_HINT", buildConfigString("Default server: $debugBaseUrl"))
            buildConfigField("String", "BACKEND_DEFAULT_MIGRATION_ID", buildConfigString(backendDefaultMigrationId))
            buildConfigField("boolean", "DEV_LOGIN_PREFILL_ENABLED", devLoginPrefill.toString())
            buildConfigField("String", "DEV_LOGIN_EMAIL", buildConfigString(devLoginEmail))
            buildConfigField("String", "DEV_LOGIN_PASSWORD", buildConfigString(devLoginPassword))
        }
        release {
            isMinifyEnabled = false
            isDebuggable = false
            signingConfigs.findByName("distribution")?.let { signingConfig = it }
            buildConfigField("String", "DEFAULT_BASE_URL", "\"$releaseBaseUrl\"")
            buildConfigField("String", "DEV_SERVER_HINT", "\"\"")
            buildConfigField("String", "BACKEND_DEFAULT_MIGRATION_ID", "\"\"")
            buildConfigField("boolean", "DEV_LOGIN_PREFILL_ENABLED", "false")
            buildConfigField("String", "DEV_LOGIN_EMAIL", "\"\"")
            buildConfigField("String", "DEV_LOGIN_PASSWORD", "\"\"")
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
}

// A client (release) APK must never default to a development server or plain HTTP.
val verifyReleaseBaseUrl by tasks.registering {
    val url = releaseBaseUrl
    val hostedHttps = url.startsWith("https://") && !isLocalServer(url)
    val host = url.substringAfter("://").substringBefore("/").substringBefore(":").lowercase()
    doLast {
        if (host.isEmpty()) throw GradleException("Release base URL is missing or invalid: '$url'")
        if (!hostedHttps) throw GradleException("Release base URL must be a hosted HTTPS server, got: $url")
        if (host in retiredHosts) throw GradleException("Release base URL points at a retired host ($host); use the Render API.")
    }
}
tasks.matching { it.name == "preReleaseBuild" }.configureEach { dependsOn(verifyReleaseBaseUrl) }

// The on-device leaf model (assets/leaf_model, gitignored: trained weights) must be present and
// intact in every APK, or the first offline assessment would fail. Generate it with
// backend/scripts/export_mobile_model.py (README "On-device leaf assessment").
val verifyLeafModel by tasks.registering {
    val modelDir = layout.projectDirectory.dir("src/main/assets/leaf_model").asFile
    inputs.dir(modelDir).optional()
    doLast {
        val manifestFile = modelDir.resolve("manifest.json")
        if (!manifestFile.isFile) {
            throw GradleException("On-device leaf model missing: ${modelDir.path}. Run backend/scripts/export_mobile_model.py (README).")
        }
        @Suppress("UNCHECKED_CAST")
        val manifest = groovy.json.JsonSlurper().parse(manifestFile) as Map<String, Any?>
        fun sha256(file: File): String {
            val digest = MessageDigest.getInstance("SHA-256")
            file.inputStream().use { input ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val read = input.read(buffer)
                    if (read < 0) break
                    digest.update(buffer, 0, read)
                }
            }
            return digest.digest().joinToString("") { "%02x".format(it) }
        }
        for (key in listOf("backbone", "head")) {
            @Suppress("UNCHECKED_CAST")
            val entry = manifest[key] as Map<String, Any?>
            val file = modelDir.resolve(entry["file"] as String)
            if (!file.isFile || sha256(file) != entry["sha256"]) {
                throw GradleException("On-device leaf model file ${file.name} is missing or does not match manifest.json.")
            }
        }
    }
}
tasks.matching { it.name.startsWith("merge") && it.name.endsWith("Assets") }.configureEach { dependsOn(verifyLeafModel) }

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.core)
    debugImplementation(libs.androidx.compose.ui.tooling)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.androidx.work.runtime.ktx)

    implementation(libs.androidx.camera.camera2)
    implementation(libs.androidx.camera.lifecycle)
    implementation(libs.androidx.camera.view)

    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    implementation(libs.kotlinx.serialization.json)

    implementation(libs.play.services.location)
    implementation(libs.kotlinx.coroutines.play.services)
    implementation(libs.coil.compose)
    implementation(libs.maplibre.android)
    implementation(libs.onnxruntime.android)
    implementation(libs.androidx.exifinterface)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.sqlite.jdbc)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.ext.junit)
}
