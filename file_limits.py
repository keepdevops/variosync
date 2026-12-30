"""
Shared file-size / memory_limit checks for process and convert paths.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Union


def check_file_size_limit(
    file_path: Union[str, Path],
    memory_limit_mb: Optional[float],
) -> Optional[str]:
    """
    Return an error message if ``file_path`` exceeds ``memory_limit_mb``,
    otherwise ``None``. ``memory_limit_mb`` of ``None`` skips the check.
    """
    if memory_limit_mb is None:
        return None
    try:
        limit_mb = float(memory_limit_mb)
    except (TypeError, ValueError):
        return None
    path = Path(file_path)
    if not path.exists():
        return f"File not found: {file_path}"
    try:
        size_mb = path.stat().st_size / (1024 * 1024)
    except OSError as e:
        return f"Could not read file size for {file_path}: {e}"
    if size_mb > limit_mb:
        return (
            f"File is {size_mb:.2f} MB, exceeds Performance.memory_limit="
            f"{limit_mb:g} MB"
        )
    return None
