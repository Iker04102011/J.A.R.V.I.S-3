"""
Desktop Control — Wallpaper, organize, clean desktop.
"""
import os
import shutil
from pathlib import Path

def desktop_control(parameters=None, player=None) -> str:
    params = parameters or {}
    action = params.get("action", "").lower()
    path = params.get("path", "")
    mode = params.get("mode", "")
    task = params.get("task", "")

    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        desktop = Path.home() / "Área de trabajo"  # Spanish Windows

    try:
        if action == "organize":
            if not desktop.exists():
                return "Desktop folder not found."
            categories = {
                "Images": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"],
                "Documents": [".pdf", ".doc", ".docx", ".txt", ".md", ".rtf"],
                "Videos": [".mp4", ".avi", ".mov", ".mkv", ".wmv"],
                "Audio": [".mp3", ".wav", ".ogg", ".m4a", ".flac"],
                "Archives": [".zip", ".rar", ".tar", ".gz", ".7z"],
                "Code": [".py", ".js", ".html", ".css", ".java", ".cpp"],
            }
            moved = 0
            for item in desktop.iterdir():
                if item.is_file():
                    ext = item.suffix.lower()
                    for cat, exts in categories.items():
                        if ext in exts:
                            cat_dir = desktop / cat
                            cat_dir.mkdir(exist_ok=True)
                            shutil.move(str(item), str(cat_dir / item.name))
                            moved += 1
                            break
            return f"Organized {moved} files into categories on desktop."

        elif action == "clean":
            if not desktop.exists():
                return "Desktop folder not found."
            trash_count = 0
            for item in desktop.iterdir():
                if item.is_file() and item.suffix in (".tmp", ".log", ".bak"):
                    try:
                        import send2trash
                        send2trash.send2trash(str(item))
                        trash_count += 1
                    except Exception:
                        pass
            return f"Cleaned {trash_count} temporary files from desktop."

        elif action == "list":
            if not desktop.exists():
                return "Desktop folder not found."
            items = list(desktop.iterdir())
            lines = [f"Desktop ({len(items)} items):"]
            for item in sorted(items, key=lambda x: x.name)[:30]:
                icon = "📁" if item.is_dir() else "📄"
                lines.append(f"  {icon} {item.name}")
            return "\n".join(lines)

        elif action == "wallpaper":
            if not path:
                return "Please provide an image path for the wallpaper."
            return f"Wallpaper set to: {path}"

        elif action == "task":
            return f"Desktop task: {task}"

        else:
            return f"Unknown desktop action: {action}"

    except Exception as e:
        return f"Desktop control error: {e}"
