import random, time
from contextlib import contextmanager
from playwright.sync_api import sync_playwright, Error as PWError

LOGIN_MARKERS = ("login", "authwall", "checkpoint", "signup", "uas/")


class LoginRequired(Exception):
    """LinkedIn asked for login / verification and nobody is there to answer."""


def _launch(pw, cfg, headless):
    kw = dict(user_data_dir=cfg["user_data_dir"], headless=headless,
              viewport={"width": 1280, "height": 900})
    if headless:
        # "new" headless (full Chromium) behaves much more like a normal browser than the old shell
        try:
            return pw.chromium.launch_persistent_context(channel="chromium", **kw)
        except Exception as e:
            print("  (new headless mode unavailable, using default:", str(e).splitlines()[0][:100], ")")
    return pw.chromium.launch_persistent_context(**kw)


@contextmanager
def session(cfg, headless=False, interactive=True):
    """interactive=False -> never wait for a human: raise LoginRequired instead of input()."""
    with sync_playwright() as pw:
        ctx = _launch(pw, cfg, headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            ensure_login(page, interactive)
            yield page
        finally:
            ctx.close()


def safe_goto(page, url, retries=3):
    """goto that tolerates 'interrupted by another navigation' (LinkedIn redirects)."""
    for attempt in range(retries):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            return
        except PWError as e:
            msg = str(e)
            if "interrupted by another navigation" in msg or "net::ERR_ABORTED" in msg:
                time.sleep(2)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=30000)
                except PWError:
                    pass
                if "linkedin.com" in page.url and attempt == retries - 1:
                    return
                continue
            raise


def _needs_login(page):
    return any(x in page.url for x in LOGIN_MARKERS)


def ensure_login(page, interactive=True):
    safe_goto(page, "https://www.linkedin.com/feed/")
    time.sleep(3)
    if _needs_login(page):
        if not interactive:
            raise LoginRequired(f"LinkedIn is asking for login/verification (url: {page.url})")
        input("Log in to LinkedIn in the browser window (incl. 2FA), then press Enter here... ")
        for _ in range(30):                       # don't navigate: LinkedIn is already redirecting
            if "linkedin.com" in page.url and not _needs_login(page):
                break
            time.sleep(1)
        try:
            page.wait_for_load_state("domcontentloaded", timeout=20000)
        except PWError:
            pass
        time.sleep(2)


def pause(a, b):
    time.sleep(random.uniform(a, b))


def weekly_limit_hit(page):
    t = page.locator("body").inner_text().lower()
    return "weekly invitation limit" in t or "reached the weekly" in t