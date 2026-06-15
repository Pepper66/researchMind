"""Paper library metadata management tools."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .base import Tool


def _default_library_dir() -> Path:
    configured = os.getenv("RESEARCHMIND_LIBRARY_DIR")
    if configured:
        return Path(configured)
    new = Path(".researchmind_library")
    legacy = Path(".paperagent_library")
    return legacy if legacy.exists() and not new.exists() else new


LIB_DIR = _default_library_dir()
PAPERS_DIR = Path("papers")
CATALOG_FILE = "catalog.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _library_path(library_name: str) -> Path:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in library_name).strip("_")
    return LIB_DIR / (safe or "default")


def _catalog_path(library_name: str) -> Path:
    return _library_path(library_name) / CATALOG_FILE


def _load_catalog(library_name: str) -> list[dict[str, Any]]:
    path = _catalog_path(library_name)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def _save_catalog(library_name: str, records: list[dict[str, Any]]) -> None:
    path = _catalog_path(library_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def _fingerprint(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _split_tags(tags: str | list[str] | None) -> list[str]:
    if tags is None:
        return []
    if isinstance(tags, list):
        raw = tags
    else:
        raw = tags.replace(";", ",").split(",")
    cleaned = []
    for tag in raw:
        value = str(tag).strip()
        if value and value not in cleaned:
            cleaned.append(value)
    return cleaned


def upsert_paper_record(
    file_path: str,
    library_name: str = "default",
    title: str | None = None,
    authors: str | None = None,
    year: str | None = None,
    tags: str | list[str] | None = None,
    notes: str | None = None,
    copy_file: bool = False,
) -> dict[str, Any]:
    """Add or update one paper in the metadata catalog."""
    source = Path(file_path)
    if not source.exists():
        raise FileNotFoundError(file_path)
    if source.suffix.lower() != ".pdf":
        raise ValueError(f"Only PDF files are supported, got: {source.suffix}")

    stored_path = source
    if copy_file:
        PAPERS_DIR.mkdir(exist_ok=True)
        target = PAPERS_DIR / source.name
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
        stored_path = target

    digest = _fingerprint(stored_path)
    catalog = _load_catalog(library_name)
    existing = next((r for r in catalog if r.get("id") == digest), None)

    stat = stored_path.stat()
    record = existing or {
        "id": digest,
        "added_at": _now(),
    }
    record.update(
        {
            "title": title or record.get("title") or stored_path.stem,
            "authors": authors if authors is not None else record.get("authors", ""),
            "year": str(year) if year is not None else record.get("year", ""),
            "tags": _split_tags(tags) or record.get("tags", []),
            "notes": notes if notes is not None else record.get("notes", ""),
            "file_path": str(stored_path),
            "file_name": stored_path.name,
            "size_bytes": stat.st_size,
            "updated_at": _now(),
        }
    )

    if existing is None:
        catalog.append(record)

    catalog.sort(key=lambda r: (str(r.get("title", "")).lower(), str(r.get("file_name", "")).lower()))
    _save_catalog(library_name, catalog)
    return record


def format_records(records: list[dict[str, Any]]) -> str:
    if not records:
        return "No papers found in this library."

    lines = []
    for i, r in enumerate(records, start=1):
        tags = ", ".join(r.get("tags", [])) or "-"
        bits = [
            f"{i}. {r.get('title') or r.get('file_name')}",
            f"ID: {str(r.get('id', ''))[:12]}",
            f"Year: {r.get('year') or '-'}",
            f"Tags: {tags}",
            f"File: {r.get('file_path')}",
        ]
        if r.get("authors"):
            bits.insert(2, f"Authors: {r['authors']}")
        if r.get("notes"):
            bits.append(f"Notes: {r['notes']}")
        lines.append("\n".join(bits))
    return "\n\n".join(lines)


class AddPaperRecordTool(Tool):
    name = "add_paper_record"
    description = "Add or update a PDF paper's metadata in the paper library catalog."

    parameters = {
        "type": "object",
        "properties": {
            "file_path": {"type": "string"},
            "library_name": {"type": "string", "default": "default"},
            "title": {"type": "string"},
            "authors": {"type": "string"},
            "year": {"type": "string"},
            "tags": {"type": "string", "description": "Comma-separated tags."},
            "notes": {"type": "string"},
            "copy_file": {"type": "boolean", "default": False},
        },
        "required": ["file_path"],
    }

    def execute(
        self,
        file_path: str,
        library_name: str = "default",
        title: str | None = None,
        authors: str | None = None,
        year: str | None = None,
        tags: str | None = None,
        notes: str | None = None,
        copy_file: bool = False,
    ) -> str:
        try:
            record = upsert_paper_record(
                file_path=file_path,
                library_name=library_name,
                title=title,
                authors=authors,
                year=year,
                tags=tags,
                notes=notes,
                copy_file=copy_file,
            )
        except Exception as e:
            return f"Error: {e}"

        return f"Added/updated paper in library '{library_name}'.\n\n{format_records([record])}"


class ListPaperLibraryTool(Tool):
    name = "list_paper_library"
    description = "List papers in a library catalog, optionally filtering by keyword or tag."

    parameters = {
        "type": "object",
        "properties": {
            "library_name": {"type": "string", "default": "default"},
            "query": {"type": "string", "description": "Keyword for title, author, notes, tags, or file name."},
            "tag": {"type": "string"},
            "limit": {"type": "integer", "default": 50},
        },
        "required": [],
    }

    def execute(self, library_name: str = "default", query: str = "", tag: str = "", limit: int = 50) -> str:
        records = _load_catalog(library_name)
        if query:
            q = query.lower()
            records = [
                r for r in records
                if q in json.dumps(r, ensure_ascii=False).lower()
            ]
        if tag:
            records = [
                r for r in records
                if tag.lower() in [str(t).lower() for t in r.get("tags", [])]
            ]
        return format_records(records[: max(1, limit)])


class UpdatePaperMetadataTool(Tool):
    name = "update_paper_metadata"
    description = "Update title, authors, year, tags, or notes for a paper in the catalog."

    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {"type": "string", "description": "Full id or unique id prefix."},
            "library_name": {"type": "string", "default": "default"},
            "title": {"type": "string"},
            "authors": {"type": "string"},
            "year": {"type": "string"},
            "tags": {"type": "string", "description": "Comma-separated replacement tags."},
            "notes": {"type": "string"},
        },
        "required": ["paper_id"],
    }

    def execute(
        self,
        paper_id: str,
        library_name: str = "default",
        title: str | None = None,
        authors: str | None = None,
        year: str | None = None,
        tags: str | None = None,
        notes: str | None = None,
    ) -> str:
        records = _load_catalog(library_name)
        matches = [r for r in records if str(r.get("id", "")).startswith(paper_id)]
        if not matches:
            return f"Error: paper '{paper_id}' not found in library '{library_name}'."
        if len(matches) > 1:
            return f"Error: paper id prefix '{paper_id}' matches multiple records. Use a longer id."

        record = matches[0]
        updates = {
            "title": title,
            "authors": authors,
            "year": str(year) if year is not None else None,
            "notes": notes,
        }
        for key, value in updates.items():
            if value is not None:
                record[key] = value
        if tags is not None:
            record["tags"] = _split_tags(tags)
        record["updated_at"] = _now()
        _save_catalog(library_name, records)
        return f"Updated paper metadata in library '{library_name}'.\n\n{format_records([record])}"


class RemovePaperRecordTool(Tool):
    name = "remove_paper_record"
    description = "Remove a paper from the metadata catalog. This does not rewrite the FAISS vector index."

    parameters = {
        "type": "object",
        "properties": {
            "paper_id": {"type": "string", "description": "Full id or unique id prefix."},
            "library_name": {"type": "string", "default": "default"},
            "delete_file": {"type": "boolean", "default": False},
        },
        "required": ["paper_id"],
    }

    def execute(self, paper_id: str, library_name: str = "default", delete_file: bool = False) -> str:
        records = _load_catalog(library_name)
        matches = [r for r in records if str(r.get("id", "")).startswith(paper_id)]
        if not matches:
            return f"Error: paper '{paper_id}' not found in library '{library_name}'."
        if len(matches) > 1:
            return f"Error: paper id prefix '{paper_id}' matches multiple records. Use a longer id."

        record = matches[0]
        records = [r for r in records if r is not record]
        _save_catalog(library_name, records)

        file_msg = ""
        if delete_file:
            path = Path(str(record.get("file_path", "")))
            try:
                if path.exists():
                    path.unlink()
                    file_msg = f"\nDeleted file: {path}"
            except Exception as e:
                file_msg = f"\nWarning: metadata removed, but file deletion failed: {e}"

        return (
            f"Removed paper from catalog: {record.get('title') or record.get('file_name')}"
            f"{file_msg}\nNote: rebuild the vector library if you need the semantic index to forget this paper."
        )


class ExportPaperLibraryTool(Tool):
    name = "export_paper_library"
    description = "Export paper library metadata to JSON or CSV."

    parameters = {
        "type": "object",
        "properties": {
            "library_name": {"type": "string", "default": "default"},
            "output_path": {"type": "string"},
            "format": {"type": "string", "enum": ["json", "csv"], "default": "json"},
        },
        "required": ["output_path"],
    }

    def execute(self, output_path: str, library_name: str = "default", format: str = "json") -> str:
        records = _load_catalog(library_name)
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fmt = format.lower()

        if fmt == "json":
            out.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        elif fmt == "csv":
            fields = ["id", "title", "authors", "year", "tags", "notes", "file_path", "added_at", "updated_at"]
            with out.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                for record in records:
                    row = {field: record.get(field, "") for field in fields}
                    row["tags"] = ", ".join(record.get("tags", []))
                    writer.writerow(row)
        else:
            return "Error: format must be 'json' or 'csv'."

        return f"Exported {len(records)} paper records from library '{library_name}' to {out}."
