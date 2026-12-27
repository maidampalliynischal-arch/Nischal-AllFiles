import sys
import time
from datetime import date
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

PROFILE = Path.home() / "eenadu_profile"
FOLDER = Path.home() / "OneDrive" / "Desktop" / "newspaper"
FOLDER.mkdir(parents=True, exist_ok=True)
PDF = FOLDER / f"Eenadu Greater Hyderabad {date.today():%d-%m-%Y}.pdf"
HEADLESS = False  # set True once everything works


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


def click_edition(page):
    """Try several ways to open the Greater Hyderabad edition."""
    attempts = [
        lambda: page.get_by_text("GREATER HYDERABAD", exact=False).first.click(timeout=8000),
        lambda: page.locator("text=/greater hyderabad/i").first.click(timeout=8000),
        lambda: page.locator("img[alt*='HYDERABAD' i]").first.click(timeout=8000),
        lambda: page.locator("a[href*='eid=3']").first.click(timeout=8000),
    ]
    for n, attempt in enumerate(attempts, 1):
        try:
            attempt()
            log("Opened edition with method", n)
            return True
        except Exception as e:
            log("Click method", n, "failed")
    return False


def maybe_google_login(page):
    """If a sign-in popup appears, try the Google button."""
    try:
        btn = page.get_by_text("Google", exact=False).first
        if btn.is_visible(timeout=2000):
            log("Login prompt seen, clicking Google")
            btn.click()
            page.wait_for_timeout(5000)
    except Exception:
        pass


def get_urls(page):
    page.wait_for_selector("#Pagelist .item img", timeout=60000)
    page.wait_for_timeout(3000)
    urls = page.eval_on_selector_all(
        "#Pagelist .item img",
        "els => els.map(e => e.getAttribute('xhighres') || e.getAttribute('highres') || e.getAttribute('src'))",
    )
    seen, ordered = set(), []
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            ordered.append(u)
    return ordered


def download(ctx, url, tries=3):
    for t in range(1, tries + 1):
        try:
            resp = ctx.request.get(url, timeout=60000)
            if resp.ok:
                return Image.open(BytesIO(resp.body())).convert("RGB")
            log("HTTP", resp.status, "for", url)
        except Exception as e:
            log("Download error, try", t)
        time.sleep(2)
    return None


def main():
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE), channel="chrome", headless=HEADLESS)
        page = ctx.new_page()
        try:
            page.goto(f"https://epaper.eenadu.net/Home/Index?date={date.today():%d/%m/%Y}&eid=3", timeout=60000)
            page.wait_for_timeout(4000)
            maybe_google_login(page)

            page.wait_for_timeout(3000)
            page = ctx.pages[-1]  # the reader may open in a new tab
            urls = get_urls(page)
            log("Pages found:", len(urls))
            if len(urls) < 4:
                raise RuntimeError("Too few pages found, something is wrong")

            images = []
            for i, url in enumerate(urls, 1):
                img = download(ctx, url)
                if img is None:
                    raise RuntimeError(f"Page {i} failed to download")
                images.append(img)
                log("Downloaded page", i, "of", len(urls))
        except Exception as e:
            shot = FOLDER / "error.png"
            try:
                ctx.pages[-1].screenshot(path=str(shot))
                log("Saved debug screenshot:", shot)
            except Exception:
                pass
            log("FAILED:", e)
            ctx.close()
            sys.exit(1)
        ctx.close()

    images[0].save(PDF, save_all=True, append_images=images[1:])
    log("Saved", PDF, "with", len(images), "pages")


if __name__ == "__main__":
    main()