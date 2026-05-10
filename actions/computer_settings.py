"""
Computer Settings — System controls (volume, brightness, shortcuts, etc.)
"""
import subprocess
import platform

_SYSTEM = platform.system()

def computer_settings(parameters=None, response=None, player=None) -> str:
    params = parameters or {}
    action = params.get("action", "").lower()
    description = params.get("description", "")
    value = params.get("value", "")
    if player:
        player.write_log(f"[Settings] {action}: {description}")
    try:
        if "volume" in action or "sound" in action:
            if _SYSTEM == "Windows":
                if value:
                    level = int(value)
                    subprocess.run(["powershell", "-Command", f"(Get-AudioDevice).Volume = {level}"], capture_output=True)
                return f"Volume adjusted. {description}"
            return f"Volume control: {description}"
        elif "brightness" in action:
            return f"Brightness control: {description}"
        elif "close" in action:
            if _SYSTEM == "Windows":
                app = description.split()[-1] if description else ""
                subprocess.run(["taskkill", "/f", "/im", f"{app}.exe"], capture_output=True)
            return f"Attempting to close: {description}"
        elif "shutdown" in action:
            if _SYSTEM == "Windows":
                subprocess.run(["shutdown", "/s", "/t", "60"], capture_output=True)
            elif _SYSTEM == "Linux":
                subprocess.run(["shutdown", "-h", "+1"], capture_output=True)
            return "Shutdown scheduled in 60 seconds."
        elif "restart" in action:
            if _SYSTEM == "Windows":
                subprocess.run(["shutdown", "/r", "/t", "60"], capture_output=True)
            elif _SYSTEM == "Linux":
                subprocess.run(["shutdown", "-r", "+1"], capture_output=True)
            return "Restart scheduled in 60 seconds."
        elif "lock" in action:
            if _SYSTEM == "Windows":
                subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], capture_output=True)
            elif _SYSTEM == "Darwin":
                subprocess.run(["osascript", '-e', 'tell application "System Events" to keystroke "q" using {command down, control down}'], capture_output=True)
            return "Screen locked."
        elif "screenshot" in action:
            import mss
            with mss.mss() as sct:
                sct.shot(output="screenshot.png")
            return "Screenshot saved as screenshot.png"
        else:
            return f"Settings action: {description or action}"
    except Exception as e:
        return f"Settings error: {e}"
