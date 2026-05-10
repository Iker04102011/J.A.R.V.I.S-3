"""
J.A.R.V.I.S ULTIMATE — Memory Manager
Improved memory with higher limits, better organization, and thread safety.
Fixes: MEMORY_MAX_CHARS raised from 2200 to 6000, proper error handling.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from utils.logger import get_logger

log = get_logger()


def _get_base_dir() -> Path:
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = _get_base_dir()
MEMORY_PATH = BASE_DIR / "memory" / "long_term.json"
_lock = threading.Lock()

# ── Configuration (increased from original) ────────────────────────────────
MAX_VALUE_LENGTH = 500       # Was 380 — increased for richer context
MEMORY_MAX_CHARS = 6000      # Was 2200 — massive increase for better memory
MAX_CATEGORIES = 10
MAX_ENTRIES_PER_CATEGORY = 25


def _empty_memory() -> dict:
    """Create a fresh memory structure."""
    return {
        "identity": {},
        "preferences": {},
        "projects": {},
        "relationships": {},
        "wishes": {},
        "notes": {},
        "schedule": {},       # NEW: recurring schedules
        "conversations": {},  # NEW: conversation summaries
    }


def load_memory() -> dict:
    """Load memory from disk with thread safety and validation."""
    if not MEMORY_PATH.exists():
        return _empty_memory()

    with _lock:
        try:
            data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                log.warn("Memory", "Corrupt memory file — resetting")
                return _empty_memory()

            # Ensure all expected categories exist
            base = _empty_memory()
            for key in base:
                if key not in data:
                    data[key] = {}
            return data

        except json.JSONDecodeError as e:
            log.err("Memory", f"JSON parse error: {e}")
            return _empty_memory()
        except Exception as e:
            log.err("Memory", f"Load error: {e}")
            return _empty_memory()


def save_memory(memory: dict) -> None:
    """Persist memory to disk with trimming."""
    if not isinstance(memory, dict):
        return

    memory = _trim_to_limit(memory)
    MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)

    with _lock:
        try:
            MEMORY_PATH.write_text(
                json.dumps(memory, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            log.err("Memory", f"Save error: {e}")


def _all_entries(memory: dict) -> list[tuple]:
    """Extract all entries with metadata."""
    entries = []
    for cat, items in memory.items():
        if not isinstance(items, dict):
            continue
        for key, entry in items.items():
            if isinstance(entry, dict) and "value" in entry:
                entries.append((cat, key, entry))
    return entries


def _trim_to_limit(memory: dict) -> dict:
    """Trim oldest entries if memory exceeds limit."""
    if len(json.dumps(memory, ensure_ascii=False)) <= MEMORY_MAX_CHARS:
        return memory

    entries = _all_entries(memory)
    # Sort by updated date, oldest first
    entries.sort(key=lambda t: t[2].get("updated", "0000-00-00"))

    for cat, key, _ in entries:
        if len(json.dumps(memory, ensure_ascii=False)) <= MEMORY_MAX_CHARS:
            break
        del memory[cat][key]
        log.memory(f"🗑️ Trimmed old entry: {cat}/{key}")

    return memory


def _truncate_value(val: str) -> str:
    """Truncate overly long values."""
    if isinstance(val, str) and len(val) > MAX_VALUE_LENGTH:
        return val[:MAX_VALUE_LENGTH].rstrip() + "…"
    return val


def _recursive_update(target: dict, updates: dict) -> bool:
    """Recursively merge updates into target. Returns True if changed."""
    changed = False
    for key, value in updates.items():
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue

        if isinstance(value, dict) and "value" not in value:
            # Nested category
            if key not in target or not isinstance(target[key], dict):
                target[key] = {}
            changed = True
            if _recursive_update(target[key], value):
                changed = True
        else:
            # Leaf entry
            new_val = _truncate_value(str(value["value"] if isinstance(value, dict) else value))
            entry = {"value": new_val, "updated": datetime.now().strftime("%Y-%m-%d %H:%M")}
            existing = target.get(key, {})
            if not isinstance(existing, dict) or existing.get("value") != new_val:
                target[key] = entry
                changed = True
    return changed


def update_memory(memory_update: dict) -> dict:
    """Apply an update to memory and persist."""
    if not isinstance(memory_update, dict) or not memory_update:
        return load_memory()

    memory = load_memory()
    if _recursive_update(memory, memory_update):
        save_memory(memory)
        log.memory(f"💾 Saved: {list(memory_update.keys())}")
    return memory


def format_memory_for_prompt(memory: Optional[dict]) -> str:
    """Format memory as a natural-language context block for the LLM prompt."""
    if not memory:
        return ""

    lines = []

    # Identity
    identity = memory.get("identity", {})
    id_fields = ["name", "age", "birthday", "city", "job", "language", "school", "nationality"]
    for field in id_fields:
        entry = identity.get(field)
        if entry:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"{field.title()}: {val}")
    for key, entry in identity.items():
        if key in id_fields:
            continue
        val = entry.get("value") if isinstance(entry, dict) else entry
        if val:
            lines.append(f"{key.replace('_', ' ').title()}: {val}")

    # Preferences
    prefs = memory.get("preferences", {})
    if prefs:
        lines.append("")
        lines.append("Preferences:")
        for key, entry in list(prefs.items())[:15]:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"  - {key.replace('_', ' ').title()}: {val}")

    # Projects
    projects = memory.get("projects", {})
    if projects:
        lines.append("")
        lines.append("Active Projects / Goals:")
        for key, entry in list(projects.items())[:8]:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"  - {key.replace('_', ' ').title()}: {val}")

    # Relationships
    rels = memory.get("relationships", {})
    if rels:
        lines.append("")
        lines.append("People in their life:")
        for key, entry in list(rels.items())[:10]:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"  - {key.replace('_', ' ').title()}: {val}")

    # Wishes / Plans
    wishes = memory.get("wishes", {})
    if wishes:
        lines.append("")
        lines.append("Wishes / Plans / Wants:")
        for key, entry in list(wishes.items())[:8]:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"  - {key.replace('_', ' ').title()}: {val}")

    # Notes
    notes = memory.get("notes", {})
    if notes:
        lines.append("")
        lines.append("Other notes:")
        for key, entry in list(notes.items())[:8]:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"  - {key}: {val}")

    # Schedule
    schedule = memory.get("schedule", {})
    if schedule:
        lines.append("")
        lines.append("Schedules / Routines:")
        for key, entry in list(schedule.items())[:5]:
            val = entry.get("value") if isinstance(entry, dict) else entry
            if val:
                lines.append(f"  - {key}: {val}")

    if not lines:
        return ""

    header = "[WHAT YOU KNOW ABOUT THIS PERSON — use naturally, never recite like a list]\n"
    result = header + "\n".join(lines)
    if len(result) > 4000:
        result = result[:3997] + "…"

    return result + "\n"


def remember(key: str, value: str, category: str = "notes") -> str:
    """Save a single memory entry."""
    valid = {"identity", "preferences", "projects", "relationships", "wishes", "notes", "schedule", "conversations"}
    if category not in valid:
        category = "notes"
    update_memory({category: {key: {"value": value}}})
    return f"Remembered: {category}/{key} = {value}"


def forget(key: str, category: str = "notes") -> str:
    """Remove a memory entry."""
    memory = load_memory()
    cat = memory.get(category, {})
    if key in cat:
        del cat[key]
        memory[category] = cat
        save_memory(memory)
        return f"Forgotten: {category}/{key}"
    return f"Not found: {category}/{key}"


def search_memory(query: str) -> list[dict]:
    """Simple text search across all memory entries."""
    memory = load_memory()
    results = []
    query_lower = query.lower()

    for cat, key, entry in _all_entries(memory):
        val = entry.get("value", "")
        if query_lower in str(val).lower() or query_lower in key.lower():
            results.append({
                "category": cat,
                "key": key,
                "value": val,
                "updated": entry.get("updated", ""),
            })

    return results


forget_memory = forget
