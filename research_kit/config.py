"""Configuration schema and loader for the Scientific Research OS (daemon-free)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml

from research_kit.frontmatter import write_utf8_lf

OcrBackend = Literal["pymupdf4llm", "native-vlm"]


@dataclass(slots=True)
class ResearchOSConfig:
    """Cross-platform configuration for a researcher's Plane 1 & Plane 2 setup."""

    researcher_id: str = "researcher"
    ocr_backend: OcrBackend = "pymupdf4llm"
    books_dir: str = "books"
    backup_remote: str = ""
    zotero_api_url: str = "http://127.0.0.1:23119"
    zotero_storage_dir: Path | None = None
    zotero_watch_collections: list[str] = field(
        default_factory=lambda: ["99_Test-Sandbox", "10_Active-Projects", "20_Reading-Books"]
    )
    zotero_watch_tags: list[str] = field(
        default_factory=lambda: ["status/to-digest", "status/reading"]
    )
    default_venue: str = "dfg-a4"
    vault_path: Path = field(default_factory=lambda: Path("vault-starter"))

    @classmethod
    def _from_mapping(cls, raw: dict[str, Any]) -> ResearchOSConfig:
        # Silently ignore legacy local_llm_* / hardware_profile keys from older configs
        ocr_raw = str(raw.get("ocr_backend", "pymupdf4llm"))
        ocr_backend: OcrBackend = "native-vlm" if ocr_raw == "native-vlm" else "pymupdf4llm"
        storage_raw = raw.get("zotero_storage_dir")
        return cls(
            researcher_id=str(raw.get("researcher_id", "researcher")),
            ocr_backend=ocr_backend,
            books_dir=str(raw.get("books_dir", "books")),
            backup_remote=str(raw.get("backup_remote", "")),
            zotero_api_url=str(raw.get("zotero_api_url", "http://127.0.0.1:23119")),
            zotero_storage_dir=Path(str(storage_raw)) if storage_raw else None,
            zotero_watch_collections=[
                str(x)
                for x in raw.get(
                    "zotero_watch_collections",
                    ["99_Test-Sandbox", "10_Active-Projects", "20_Reading-Books"],
                )
            ],
            zotero_watch_tags=[
                str(x) for x in raw.get("zotero_watch_tags", ["status/to-digest", "status/reading"])
            ],
            default_venue=str(raw.get("default_venue", "dfg-a4")),
            vault_path=Path(str(raw.get("vault_path", "vault-starter"))),
        )

    @classmethod
    def from_yaml(cls, path: Path) -> ResearchOSConfig:
        """Load configuration from a YAML file, filling defaults cleanly."""
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            raw = {}
        return cls._from_mapping({str(k): v for k, v in raw.items()})

    @classmethod
    def load_for_vault(
        cls, vault_root: Path, explicit_config: Path | None = None
    ) -> ResearchOSConfig:
        """Merge defaults -> vault/research-os.yml (or explicit_config) -> research-os.local.yml."""
        merged: dict[str, Any] = {}
        base_cfg = (
            explicit_config if explicit_config is not None else (vault_root / "research-os.yml")
        )
        if base_cfg.exists():
            loaded = yaml.safe_load(base_cfg.read_text(encoding="utf-8")) or {}
            if isinstance(loaded, dict):
                merged.update({str(k): v for k, v in loaded.items()})

        local_cfg = vault_root / "research-os.local.yml"
        if local_cfg.exists():
            loaded_local = yaml.safe_load(local_cfg.read_text(encoding="utf-8")) or {}
            if isinstance(loaded_local, dict):
                merged.update({str(k): v for k, v in loaded_local.items()})

        merged["vault_path"] = vault_root.as_posix()
        return cls._from_mapping(merged)

    def to_yaml(self, path: Path) -> None:
        """Persist configuration to UTF-8 LF YAML with portable forward-slash paths."""
        payload: dict[str, Any] = {
            "researcher_id": self.researcher_id,
            "ocr_backend": self.ocr_backend,
            "books_dir": self.books_dir,
            "backup_remote": self.backup_remote,
            "zotero_api_url": self.zotero_api_url,
            "zotero_watch_collections": self.zotero_watch_collections,
            "zotero_watch_tags": self.zotero_watch_tags,
            "default_venue": self.default_venue,
            "vault_path": self.vault_path.as_posix(),
        }
        if self.zotero_storage_dir is not None:
            payload["zotero_storage_dir"] = self.zotero_storage_dir.as_posix()
        write_utf8_lf(path, yaml.safe_dump(payload, sort_keys=False))
