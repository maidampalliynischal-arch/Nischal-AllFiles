"""Explicit local desktop actions exposed by Edith's voice assistant."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path


class DesktopActionError(RuntimeError):
    """Raised when a requested local action cannot be completed."""


USER_AGENT = "EdithDOT/1.0 (local desktop assistant)"
MAX_IMAGE_BYTES = 20 * 1024 * 1024
ALLOWED_IMAGE_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def _open_browser(url: str) -> None:
    """Prefer Chrome for web actions, then use Windows' default browser."""
    try:
        browser = webbrowser.get("chrome")
    except webbrowser.Error:
        webbrowser.open_new_tab(url)
    else:
        browser.open_new_tab(url)


def _open_app(name: str) -> str:
    """Open an installed app using the Windows Start menu's normal app search."""
    name = " ".join(name.split()).strip()
    if not name or len(name) > 100:
        raise DesktopActionError("Tell me the name of the app to open.")
    if os.name != "nt":
        raise DesktopActionError("App launching through Windows search is only available on Windows.")
    if not name.isascii():
        raise DesktopActionError("Please say the app name in English for Windows search.")

    try:
        import pyautogui
    except ImportError as error:
        raise DesktopActionError(
            "App launching needs the pyautogui package already used by Edith."
        ) from error

    pyautogui.FAILSAFE = True
    pyautogui.press("win")
    time.sleep(0.35)
    pyautogui.write(name, interval=0.025)
    time.sleep(0.5)
    pyautogui.press("enter")
    return f"I sent {name} to Windows app search."


def _play_on_youtube(query: str) -> str:
    query = " ".join(query.split()).strip()
    query = re.sub(r"\s+(?:on|in)\s+youtube\s*$", "", query, flags=re.IGNORECASE)
    if not query:
        raise DesktopActionError("Tell me what you want to play on YouTube.")
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    _open_browser(url)
    return f"I opened YouTube results for {query}. Choose a result to start playback."


def _commons_image(query: str) -> dict[str, str]:
    """Find and download one Commons image, saving it under Downloads/Edith."""
    query = " ".join(query.split()).strip()
    if not query or len(query) > 180:
        raise DesktopActionError("Tell me what picture to find in a short phrase.")

    params = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": "6",
            "gsrlimit": "12",
            "prop": "imageinfo",
            "iiprop": "url|mime",
            "iiurlwidth": "1600",
        }
    )
    request = urllib.request.Request(
        "https://commons.wikimedia.org/w/api.php?" + params,
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise DesktopActionError("I could not search Wikimedia Commons right now.") from error

    pages = result.get("query", {}).get("pages", {})
    if not isinstance(pages, dict):
        pages = {}

    for page in pages.values():
        if not isinstance(page, dict):
            continue
        image_info = page.get("imageinfo")
        if not isinstance(image_info, list) or not image_info:
            continue
        info = image_info[0]
        if not isinstance(info, dict):
            continue

        mime = info.get("thumbmime") or info.get("mime")
        url = info.get("thumburl") or info.get("url")
        parsed = urllib.parse.urlsplit(url or "")
        if mime not in ALLOWED_IMAGE_MIMES:
            continue
        if parsed.scheme != "https" or parsed.hostname != "upload.wikimedia.org":
            continue

        download_request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(download_request, timeout=20) as response:
                data = response.read(MAX_IMAGE_BYTES + 1)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise DesktopActionError("I found a picture but could not download it.") from error
        if len(data) > MAX_IMAGE_BYTES:
            continue

        folder = Path.home() / "Downloads" / "Edith"
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise DesktopActionError("I could not create the Downloads/Edith folder.") from error

        title = str(page.get("title", "Edith picture"))
        base_name = title.removeprefix("File:").rsplit(".", 1)[0]
        base_name = re.sub(r"[^A-Za-z0-9 _.-]+", "", base_name).strip(" ._")
        base_name = re.sub(r"\s+", "_", base_name)[:90] or "Edith_picture"
        extension = ALLOWED_IMAGE_MIMES[mime]
        destination = folder / (base_name + extension)
        suffix = 2
        while destination.exists():
            destination = folder / f"{base_name}_{suffix}{extension}"
            suffix += 1
        try:
            with destination.open("xb") as image_file:
                image_file.write(data)
        except OSError as error:
            raise DesktopActionError("I could not save the picture to your Downloads folder.") from error

        page_url = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(
            title.replace(" ", "_"), safe=":_()'")
        _open_browser(page_url)
        return {
            "title": title.removeprefix("File:"),
            "path": str(destination),
            "source": page_url,
        }

    raise DesktopActionError(
        "I could not find a downloadable JPG, PNG, WebP, or GIF for that search."
    )


def handle_desktop_command(text: str) -> dict[str, str] | None:
    """Run a narrowly recognized, explicit action; return None for ordinary chat."""
    command = " ".join(text.lower().strip().split())
    if not command:
        return None

    match = re.fullmatch(r"(?:please\s+)?(?:open|launch|start)\s+(.+)", command)
    if match:
        return {"kind": "action", "reply": _open_app(match.group(1))}

    match = re.fullmatch(r"(?:please\s+)?play\s+(.+)", command)
    if match:
        return {"kind": "action", "reply": _play_on_youtube(match.group(1))}

    match = re.fullmatch(
        r"(?:please\s+)?(?:download|save)\s+(?:me\s+)?(?:an?\s+|the\s+)?"
        r"(?:image|picture|photo)\s+(?:of\s+)?(.+)",
        command,
    )
    if match:
        query = re.sub(r"\s+(?:from|using)\s+(?:google\s+)?(?:chrome|the\s+browser)\s*$", "", match.group(1))
        image = _commons_image(query)
        reply = (
            f"Downloaded {image['title']} to {image['path']}. "
            "I opened its Wikimedia Commons source page in your default browser."
        )
        return {"kind": "action", "reply": reply, "source": image["source"]}

    return None
