package com.geotree.app.feature.notifications

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * A reminder tapped from the notification shade while the app is running. MainActivity records the
 * request; the navigation host opens the tree (or its Notes screen) once the field shell is ready.
 */
object PendingDeepLink {
    data class Request(val treeId: String, val openNotes: Boolean)

    private val _request = MutableStateFlow<Request?>(null)
    val request: StateFlow<Request?> = _request

    fun post(treeId: String, openNotes: Boolean) {
        _request.value = Request(treeId, openNotes)
    }

    fun consume() {
        _request.value = null
    }
}
