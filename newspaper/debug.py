from pathlib import Path
from playwright.sync_api import sync_playwright

profile = Path.home() / "eenadu_profile"
folder = Path.home() / "OneDrive" / "Desktop" / "newspaper"
folder.mkdir(parents=True, exist_ok=True)
out = folder / "page.html"

with sync_playwright() as p:
    browser = p.chromium.launch_persistent_context(
        str(profile), channel="chrome", headless=False)
    page = browser.new_page()
    page.goto("https://epaper.eenadu.net/")
    input("Open Greater Hyderabad, wait for thumbnails, then press Enter...")
    page = browser.pages[-1]  # newest tab
    for attempt in range(10):
        page.wait_for_timeout(3000)
        try:
            out.write_text(page.content(), encoding="utf-8")
            print("Saved to", out, "from", page.url)
            break
        except Exception:
            print("Page still loading, retrying...")
    else:
        print("Could not save the page")
    browser.close()