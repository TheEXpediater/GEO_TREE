package com.geotree.app.core.session

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.booleanPreferencesKey

/** Per-account tutorial completion, keyed by the authenticated account's normalized email. */
class MobileOnboardingStore(private val dataStore: DataStore<Preferences>) {
    suspend fun tutorialCompleted(accountEmail: String): Boolean {
        val key = tutorialCompletionKey(accountEmail)
        var completed = false
        dataStore.edit { preferences ->
            val legacyCompleted = preferences[TUTORIAL_V1] == true || preferences[FIELD_TUTORIAL_V1] == true
            if (preferences[key] == null && legacyCompleted) {
                // Older releases stored one device-wide value. Bind that existing completion to
                // the first authenticated account seen after upgrade, then use account keys.
                preferences[key] = true
                preferences.remove(TUTORIAL_V1)
                preferences.remove(FIELD_TUTORIAL_V1)
            }
            completed = preferences[key] == true
        }
        return completed
    }

    suspend fun completeTutorial(accountEmail: String) {
        dataStore.edit { it[tutorialCompletionKey(accountEmail)] = true }
    }

    suspend fun shouldShowFirstRunTutorial(accountEmail: String): Boolean = !tutorialCompleted(accountEmail)

    private fun tutorialCompletionKey(accountEmail: String) =
        booleanPreferencesKey("tutorial_v2_completed_${accountEmail.trim().lowercase()}")

    private companion object {
        val TUTORIAL_V1 = booleanPreferencesKey("tutorial_v1_completed")
        // Kept as a read/write compatibility key for installations with the earlier tutorial.
        val FIELD_TUTORIAL_V1 = booleanPreferencesKey("field_tutorial_v1_completed")
    }
}
