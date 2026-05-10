"""
Reminder — Set timed reminders.
"""
import subprocess
import platform
import time
from datetime import datetime

_SYSTEM = platform.system()


def reminder(parameters=None, response=None, player=None) -> str:
    params = parameters or {}
    date = params.get("date", "")
    time_str = params.get("time", "")
    message = params.get("message", "")
    if not all([date, time_str, message]):
        return "Missing required parameters: date, time, message."
    if player:
        player.write_log(f"[Reminder] {date} {time_str}: {message}")
    try:
        if _SYSTEM == "Windows":
            cmd = (
                'schtasks /create /tn "JARVIS Reminder" '
                f'/tr "msg * {message}" /sc once /st {time_str} /sd {date} /f'
            )
            subprocess.run(cmd, shell=True, capture_output=True)
            return f"Reminder set for {date} at {time_str}: {message}"
        elif _SYSTEM == "Linux":
            notify_cmd = f'notify-send "JARVIS Reminder" "{message}"'
            cmd = f'echo "{notify_cmd}" | at {time_str} {date}'
            subprocess.run(cmd, shell=True, capture_output=True)
            return f"Reminder set for {date} at {time_str}: {message}"
        elif _SYSTEM == "Darwin":
            escaped = message.replace('"', '\\"')
            cmd = (
                "osascript -e "
                f"'display notification \"{escaped}\" "
                "with title \"JARVIS Reminder\"'"
            )
            subprocess.run(cmd, shell=True, capture_output=True)
            return f"Reminder set for {date} at {time_str}: {message}"
        else:
            return f"Reminders not supported on {_SYSTEM}"
    except Exception as e:
        return f"Failed to set reminder: {e}"
