"""
Browser Control — Playwright-based browser automation.
"""
import asyncio

_browser = None
_page = None

async def _get_browser(browser_type="chromium", headless=False):
    global _browser, _page
    if _browser is None:
        from playwright.async_api import async_playwright
        pw = await async_playwright().start()
        if browser_type == "firefox":
            _browser = await pw.firefox.launch(headless=headless)
        elif browser_type == "webkit":
            _browser = await pw.webkit.launch(headless=headless)
        else:
            _browser = await pw.chromium.launch(headless=headless)
        _page = await _browser.new_page()
    return _page

def browser_control(parameters=None, player=None) -> str:
    params = parameters or {}
    action = params.get("action", "").lower()
    url = params.get("url", "")
    query = params.get("query", "")
    text = params.get("text", "")
    selector = params.get("selector", "")
    direction = params.get("direction", "down")
    amount = params.get("amount", 3)
    key = params.get("key", "")
    path = params.get("path", "")
    incognito = params.get("incognito", False)
    description = params.get("description", "")

    try:
        loop = asyncio.new_event_loop()
        page = loop.run_until_complete(_get_browser())

        if action == "go_to":
            if not url.startswith("http"):
                url = f"https://{url}"
            loop.run_until_complete(page.goto(url, wait_until="domcontentloaded"))
            return f"Navigated to: {url}"

        elif action == "search":
            search_url = f"https://www.google.com/search?q={query}"
            loop.run_until_complete(page.goto(search_url, wait_until="domcontentloaded"))
            return f"Searched for: {query}"

        elif action == "click":
            if selector:
                loop.run_until_complete(page.click(selector))
                return f"Clicked: {selector}"
            elif text:
                loop.run_until_complete(page.click(f"text={text}"))
                return f"Clicked text: {text}"
            return "No selector or text provided for click."

        elif action == "type":
            if selector:
                loop.run_until_complete(page.fill(selector, text))
                return f"Typed in {selector}: {text[:50]}"
            return "No selector provided for typing."

        elif action == "scroll":
            delta = amount * 100 if direction == "down" else -amount * 100
            loop.run_until_complete(page.mouse.wheel(0, delta))
            return f"Scrolled {direction} {amount}"

        elif action == "get_text":
            if selector:
                content = loop.run_until_complete(page.text_content(selector))
                return content or "No text found"
            content = loop.run_until_complete(page.content())
            return content[:2000]

        elif action == "press":
            loop.run_until_complete(page.keyboard.press(key))
            return f"Pressed: {key}"

        elif action == "close":
            loop.run_until_complete(page.close())
            _browser = None
            return "Browser closed."

        elif action == "screenshot":
            loop.run_until_complete(page.screenshot(path=path or "browser_screenshot.png"))
            return f"Screenshot saved to: {path or 'browser_screenshot.png'}"

        else:
            return f"Unknown browser action: {action}"

    except Exception as e:
        return f"Browser control error: {e}"
