"""
File Controller — Manages files and folders.
"""

import os
import shutil
import send2trash
from pathlib import Path


def file_controller(parameters=None, player=None) -> str:
    """Manage files and folders."""
    params = parameters or {}
    action = params.get("action", "").lower().strip()
    path = params.get("path", "").strip()
    name = params.get("name", "").strip()
    content = params.get("content", "")
    destination = params.get("destination", "")
    new_name = params.get("new_name", "")
    count = params.get("count", 5)

    # Resolve special paths
    if path.lower() in ("desktop", "desk"):
        path = str(Path.home() / "Desktop")
    elif path.lower() in ("downloads", "download"):
        path = str(Path.home() / "Downloads")
    elif path.lower() in ("documents", "docs"):
        path = str(Path.home() / "Documents")
    elif not path:
        path = str(Path.home())

    target = Path(path) / name if name else Path(path)

    try:
        if action in ("list", "ls"):
            if not target.exists():
                return f"Path does not exist: {target}"
            if target.is_file():
                return f"{target.name} ({target.stat().st_size} bytes)"
            items = list(target.iterdir())
            lines = [f"Contents of {target} ({len(items)} items):\n"]
            for item in sorted(items, key=lambda x: x.name)[:50]:
                icon = "📁" if item.is_dir() else "📄"
                size = f" ({item.stat().st_size} bytes)" if item.is_file() else ""
                lines.append(f"  {icon} {item.name}{size}")
            if len(items) > 50:
                lines.append(f"  ... and {len(items) - 50} more items")
            return "\n".join(lines)

        elif action in ("read", "cat"):
            if not target.exists():
                return f"File does not exist: {target}"
            if not target.is_file():
                return f"{target} is not a file"
            content = target.read_text(encoding="utf-8", errors="replace")
            if len(content) > 5000:
                content = content[:5000] + f"\n\n... ({len(content)} total chars)"
            return content

        elif action in ("write", "create_file", "create"):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return f"Created/wrote: {target}"

        elif action == "delete":
            if not target.exists():
                return f"Does not exist: {target}"
            send2trash.send2trash(str(target))
            return f"Moved to trash: {target.name}"

        elif action == "move":
            if not target.exists():
                return f"Source does not exist: {target}"
            dest = Path(destination)
            shutil.move(str(target), str(dest))
            return f"Moved {target.name} to {dest}"

        elif action == "copy":
            if not target.exists():
                return f"Source does not exist: {target}"
            dest = Path(destination)
            if target.is_dir():
                shutil.copytree(str(target), str(dest))
            else:
                shutil.copy2(str(target), str(dest))
            return f"Copied {target.name} to {dest}"

        elif action == "rename":
            if not target.exists():
                return f"Does not exist: {target}"
            new_path = target.parent / new_name
            target.rename(new_path)
            return f"Renamed to {new_name}"

        elif action in ("find", "search"):
            results = []
            search_dir = target if target.is_dir() else target.parent
            pattern = name or "*"
            for item in search_dir.rglob(pattern):
                results.append(str(item))
                if len(results) >= 20:
                    break
            if not results:
                return f"No files found matching '{pattern}' in {search_dir}"
            return f"Found {len(results)} files:\n" + "\n".join(f"  {r}" for r in results)

        elif action == "disk_usage":
            usage = shutil.disk_usage(path)
            return (
                f"Disk usage for {path}:\n"
                f"  Total: {usage.total // (1024**3)} GB\n"
                f"  Used: {usage.used // (1024**3)} GB\n"
                f"  Free: {usage.free // (1024**3)} GB"
            )

        else:
            return f"Unknown file action: {action}"

    except Exception as e:
        return f"File operation failed: {e}"
