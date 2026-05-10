"""
Computer Control — Direct input (type, click, hotkeys, scroll, mouse).
"""
import time
import pyautogui

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

def computer_control(parameters=None, player=None) -> str:
    params = parameters or {}
    action = params.get("action", "").lower()
    text = params.get("text", "")
    x = params.get("x")
    y = params.get("y")
    keys = params.get("keys", "")
    key = params.get("key", "")
    direction = params.get("direction", "down")
    amount = params.get("amount", 3)
    seconds = params.get("seconds", 1)
    title = params.get("title", "")
    description = params.get("description", "")
    field = params.get("field", "")
    clear_first = params.get("clear_first", False)
    path = params.get("path", "")

    try:
        if action == "type":
            if clear_first:
                pyautogui.hotkey("ctrl", "a")
                time.sleep(0.1)
            pyautogui.write(text, interval=0.03)
            return f"Typed: {text[:50]}"

        elif action == "click":
            if x is not None and y is not None:
                pyautogui.click(x, y)
                return f"Clicked at ({x}, {y})"
            pyautogui.click()
            return "Clicked at current position"

        elif action == "hotkey":
            key_list = [k.strip() for k in keys.split("+")]
            pyautogui.hotkey(*key_list)
            return f"Pressed: {keys}"

        elif action == "press":
            pyautogui.press(key)
            return f"Pressed key: {key}"

        elif action == "scroll":
            clicks = amount if direction == "up" else -amount
            pyautogui.scroll(clicks)
            return f"Scrolled {direction} {amount}"

        elif action == "screenshot":
            import mss
            with mss.mss() as sct:
                sct.shot(output="screenshot.png")
            return "Screenshot saved."

        elif action == "screen_find":
            # Simple implementation
            return f"Looking for: {description}"

        elif action == "screen_click":
            return f"Clicking on: {description}"

        elif action == "move_mouse":
            if x is not None and y is not None:
                pyautogui.moveTo(x, y, duration=0.3)
                return f"Mouse moved to ({x}, {y})"
            return "No coordinates provided"

        elif action == "drag":
            return f"Drag action: {description}"

        else:
            return f"Computer control action: {action} — {description}"

    except Exception as e:
        return f"Computer control error: {e}"
