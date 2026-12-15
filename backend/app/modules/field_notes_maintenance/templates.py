"""Suggested maintenance actions for a disease result.

These are suggestions for a human to edit, not agricultural instructions. They only exist for the
two disease classes; a Healthy result never creates a checklist on its own.
"""

from __future__ import annotations

DISEASE_CLASSES = ("Spotting", "Powdery Mildew")

SUGGESTED_ACTIONS: tuple[dict[str, str], ...] = (
    {"title": "Watering", "description": "Check the soil moisture around the root zone and water if the soil is dry."},
    {"title": "Pruning", "description": "Remove dead, damaged or overcrowded branches and take the cuttings away from the tree."},
    {"title": "Cleaning", "description": "Clear fallen leaves and debris around the trunk to reduce the spread of the disease."},
    {"title": "Fertilization", "description": "Apply the recommended fertilizer for the age and size of the tree."},
    {"title": "Follow-up inspection", "description": "Inspect the leaves again to see whether the condition has improved."},
    {"title": "Leaf reassessment", "description": "Take a new leaf photo with the field app so the condition is assessed again."},
)
