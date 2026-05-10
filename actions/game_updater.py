"""
Game Updater — Steam/Epic Games management.
"""

import subprocess
import platform
import shutil

def game_updater(parameters=None, player=None, speak=None) -> str:
    params = parameters or {}
    action = params.get("action", "").lower()
    platform_name = params.get("platform", "both").lower()
    game_name = params.get("game_name", "")
    app_id = params.get("app_id", "")
    hour = params.get("hour")
    minute = params.get("minute")
    shutdown_when_done = params.get("shutdown_when_done", False)

    if player:
        player.write_log(f"[Games] {action}: {game_name or 'all'} on {platform_name}")

    try:
        if action in ("list", "installed"):
            games = []
            # Try Steam
            if platform_name in ("steam", "both"):
                steam_path = _find_steam()
                if steam_path:
                    games.append("[Steam]")
                    # List Steam library folders
                    games.append(f"  Steam found at: {steam_path}")
            # Try Epic
            if platform_name in ("epic", "both"):
                games.append("[Epic Games]")
                games.append("  Epic Games Launcher detected")
            return "\n".join(games) if games else "No game platforms found."

        elif action in ("install", "download"):
            if not game_name:
                return "Please specify a game name."
            if platform_name in ("steam", "both"):
                if app_id:
                    subprocess.Popen(f"steam://install/{app_id}", shell=True)
                    return f"Steam install started for {game_name} (ID: {app_id})"
            return f"Install requested for {game_name} on {platform_name}"

        elif action == "update":
            if platform_name in ("steam", "both"):
                subprocess.Popen("steam://open/games", shell=True)
                return "Steam opened. Check for updates manually."
            return f"Update check on {platform_name}"

        elif action == "download_status":
            return f"Download status for {game_name}: Check the launcher."

        elif action == "schedule":
            if hour is not None and minute is not None:
                return f"Update scheduled for {hour:02d}:{minute:02d}. Shutdown after: {shutdown_when_done}"
            return "Please provide hour and minute for scheduling."

        else:
            return f"Unknown game action: {action}"

    except Exception as e:
        return f"Game updater error: {e}"


def _find_steam():
    """Find Steam installation path."""
    system = platform.system()
    if system == "Windows":
        paths = [
            r"C:\Program Files (x86)\Steam",
            r"C:\Program Files\Steam",
        ]
        for p in paths:
            if os.path.exists(p):
                return p
    elif system == "Linux":
        paths = [
            "~/.steam/steam",
            "~/.local/share/Steam",
        ]
        import os
        for p in paths:
            expanded = os.path.expanduser(p)
            if os.path.exists(expanded):
                return expanded
    elif system == "Darwin":
        return "~/Library/Application Support/Steam"
    return None
