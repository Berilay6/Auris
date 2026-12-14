"""FastAPI dependency providers (SCRUM-31)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from auris.storage.layout import DataLayout


def get_data_layout() -> DataLayout:
    """Resolve the active file-store `DataLayout` from `AURIS_DATA_DIR` (or `<repo>/auris-data`)."""
    return DataLayout.from_env()


DataLayoutDep = Annotated[DataLayout, Depends(get_data_layout)]
