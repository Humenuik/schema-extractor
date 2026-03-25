from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Dict, Optional, Set

logger = logging.getLogger(__name__)


def _normalize_type(raw_type: str) -> str:
    cleaned = raw_type or ""
    if "#" in cleaned:
        cleaned = cleaned.split("#")[-1]
    if "/" in cleaned:
        cleaned = cleaned.split("/")[-1]
    return cleaned


class SchemaRepository:
    def __init__(self, release_dir: Path) -> None:
        self.release_dir = release_dir
        self.types = self._load_types()

    def _load_types(self) -> Dict[str, str]:
        types_file = self.release_dir / "schemaorg-current-https-types.csv"
        if not types_file.exists():
            logger.warning(
                "Schema types file not found: %s. "
                "Type hierarchy checks will be disabled. "
                "Download schema.org release files to %s.",
                types_file,
                self.release_dir,
            )
            return {}
        type_map: Dict[str, str] = {}
        try:
            with types_file.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                for row in reader:
                    label = row["label"]
                    type_map[label] = row["subTypeOf"]
        except (KeyError, csv.Error) as exc:
            logger.error("Failed to parse schema types file: %s", exc)
            return {}
        return type_map

    def normalize(self, raw_type: Optional[str]) -> str:
        return _normalize_type(raw_type or "")

    def is_type_or_subtype(self, raw_type: Optional[str], targets: Set[str]) -> bool:
        label = self.normalize(raw_type)
        if not label:
            return False
        if label in targets:
            return True
        return self._has_ancestor(label, targets)

    def _has_ancestor(self, label: str, targets: Set[str]) -> bool:
        visited: Set[str] = set()
        current = label
        while current:
            if current in targets:
                return True
            if current in visited:
                break
            visited.add(current)
            parent = self.types.get(current)
            current = self.normalize(parent) if parent else None
        return False
