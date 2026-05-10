"""
Send Message — Send messages via WhatsApp, Telegram, etc.
"""
import subprocess
import platform
import time

def send_message(parameters=None, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    receiver = params.get("receiver", "")
    message = params.get("message_text", "")
    platform_name = params.get("platform", "").lower()
    if not all([receiver, message, platform_name]):
        return "Missing required parameters: receiver, message_text, platform."
    if player:
        player.write_log(f"[Message] Sending to {receiver} via {platform_name}")
    try:
        if "whatsapp" in platform_name:
            import webbrowser
            import urllib.parse
            url = f"https://wa.me/?text={urllib.parse.quote(message)}"
            webbrowser.open(url)
            time.sleep(2)
            return f"WhatsApp opened for {receiver}. Please select the contact and send."
        elif "telegram" in platform_name:
            import webbrowser
            webbrowser.open(f"https://t.me/")
            return f"Telegram opened. Navigate to {receiver} to send your message."
        else:
            return f"Platform '{platform_name}' is not yet supported. Try WhatsApp or Telegram."
    except Exception as e:
        return f"Failed to send message: {e}"
