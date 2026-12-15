package com.geotree.app

import android.app.Application
import android.content.Context
import coil.ImageLoader
import coil.ImageLoaderFactory
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class GeoTreeApplication : Application(), ImageLoaderFactory {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        // Also covers a process restored straight onto the Map, which skips the Splash screen.
        CoroutineScope(SupervisorJob() + Dispatchers.Default).launch { container.offlineMapInstaller.ensureInstalled() }
        // A leaf scan whose request died with the previous process is kept as a FAILED history entry.
        container.applicationScope.launch { container.leafAssessmentRepository.failInterrupted() }
        // Installs and verifies the bundled on-device leaf model now, so the first scan is fast.
        container.applicationScope.launch(Dispatchers.IO) { container.leafClassifier.status() }
        // Module 3.4.17: restore the local reminders after a process restart (no network needed).
        container.reminderNotifications.ensureChannel()
        container.applicationScope.launch(Dispatchers.IO) { container.fieldNotesRepository.rescheduleSavedReminders() }
    }

    /** Coil shares the API's OkHttp client so server images carry the session token. */
    override fun newImageLoader(): ImageLoader = ImageLoader.Builder(this)
        .okHttpClient(container.apiProvider.okHttpClient)
        .crossfade(true)
        .build()
}

val Context.appContainer: AppContainer
    get() = (applicationContext as GeoTreeApplication).container
