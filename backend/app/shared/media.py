"""Image URLs shared by the tree, assessment and map modules.

The routes that return records never expose a file system path, only the authenticated
``/uploads`` download route.
"""

from __future__ import annotations


def image_url(image_path: str | None) -> str | None:
    """The authenticated download route for a stored image (never a file system path)."""
    return f"/uploads/{image_path}" if image_path else None
