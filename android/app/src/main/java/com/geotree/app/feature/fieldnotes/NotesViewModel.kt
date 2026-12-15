package com.geotree.app.feature.fieldnotes

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.geotree.app.core.database.FieldNoteEntity
import com.geotree.app.core.database.TreeEntity
import com.geotree.app.data.remote.MaintenancePlanDto
import com.geotree.app.data.repository.FieldNotesRepository
import com.geotree.app.data.repository.TreeRepository
import com.geotree.app.data.repository.decodePlan
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** State for the per-tree Field Notes screen. Everything is read from Room, so it works offline. */
class NotesViewModel(
    private val repository: FieldNotesRepository,
    treeRepository: TreeRepository,
    private val treeId: String,
) : ViewModel() {
    val tree: StateFlow<TreeEntity?> = treeRepository.observeTree(treeId)
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)

    val plans: StateFlow<List<MaintenancePlanDto>> = repository.observePlans(treeId)
        .map { rows -> rows.mapNotNull { it.decodePlan() } }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val notes: StateFlow<List<FieldNoteEntity>> = repository.observeNotes(treeId)
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    private val _loading = MutableStateFlow(true)
    val loading: StateFlow<Boolean> = _loading.asStateFlow()

    private val _offline = MutableStateFlow(false)
    val offline: StateFlow<Boolean> = _offline.asStateFlow()

    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy.asStateFlow()

    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message.asStateFlow()

    fun clearMessage() {
        _message.value = null
    }

    /** Tries to pull the server copy; the saved copy stays visible when there is no connection. */
    fun refresh() {
        viewModelScope.launch {
            _busy.value = true
            _loading.value = true
            try {
                repository.refreshTree(treeId)
                _offline.value = false
                repository.flush()?.let { _message.value = "Saved on this phone. It will sync later." }
            } catch (e: Exception) {
                _offline.value = true
                _message.value = "Could not reach the server. Saved notes and checklists are still available."
            } finally {
                _busy.value = false
                _loading.value = false
            }
        }
    }

    fun addNote(content: String, onSaved: () -> Unit) {
        viewModelScope.launch {
            _busy.value = true
            val error = repository.addNote(treeId, content)
            _busy.value = false
            if (error == null) {
                _offline.value = false
                _message.value = "Field note saved and synced."
            } else {
                _message.value = "Field note saved on this phone. It will sync when the connection returns."
            }
            onSaved()
        }
    }

    fun setStatus(planId: String, taskId: String, status: String, note: String? = null) {
        viewModelScope.launch {
            _busy.value = true
            val error = repository.updateTask(planId, taskId, status, note)
            _busy.value = false
            if (error == null) {
                _offline.value = false
                _message.value = if (status == "COMPLETED") "Maintenance task marked complete." else "Checklist updated."
            } else {
                _message.value = "Checklist change saved on this phone. It will sync later."
            }
        }
    }
}
