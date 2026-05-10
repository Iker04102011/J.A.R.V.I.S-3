"""
YouTube Video — Play, summarize, and search YouTube videos.
"""
import webbrowser
import urllib.parse

def youtube_video(parameters=None, response=None, player=None) -> str:
    params = parameters or {}
    action = params.get("action", "play").lower()
    query = params.get("query", "")
    url = params.get("url", "")
    try:
        if action == "play":
            if not query:
                return "Please provide a search query for YouTube."
            search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
            webbrowser.open(search_url)
            return f"Searching YouTube for: {query}"
        elif action == "summarize":
            video_url = url or f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
            if player:
                player.write_log(f"[YouTube] Summarizing: {video_url}")
            return f"To summarize a YouTube video, I would need the video URL. Please provide it."
        elif action == "trending":
            webbrowser.open("https://www.youtube.com/feed/trending")
            return "Opening YouTube Trending page."
        elif action == "get_info":
            if not url:
                return "Please provide a YouTube video URL."
            return f"Video URL: {url}. For detailed info, I'd need to fetch the page."
        else:
            return f"Unknown YouTube action: {action}"
    except Exception as e:
        return f"YouTube error: {e}"
