import random, re
from datetime import datetime
from browser import pause, weekly_limit_hit, safe_goto
from discover import dump_debug
import db

def in_active_hours(cfg):
    lo, hi = cfg["active_hours"]
    return lo <= datetime.now().hour < hi

def _profile_name(page, fallback):
    try:
        h1 = page.locator("h1").first
        if h1.count():
            t = h1.inner_text().strip()
            if t:
                return t
    except Exception:
        pass
    return fallback

def _find_connect(page, name):
    """Return the clickable Connect control for THIS person only, else None.
    - the aria-label must name the profile owner (sidebar 'More profiles' cards have their own)
    - it must be visible and not inside an [inert] container (LinkedIn keeps hidden duplicates,
      e.g. a sticky header copy, that cannot be clicked)
    - no digging in the 'More' menu: Follow/Message-only profiles are skipped on purpose."""
    want = name.lower()
    for _ in range(3):                      # give late-rendering buttons a moment
        cands = page.locator("[aria-label^='Invite'][aria-label*='to connect']")
        for i in range(cands.count()):
            el = cands.nth(i)
            try:
                label = (el.get_attribute("aria-label") or "").lower()
                if want not in label or not el.is_visible():
                    continue
                if el.evaluate("e => !!e.closest('[inert]')"):
                    continue
                return el
            except Exception:
                continue
        pause(1, 2)
    return None

def _profile_reach(page):
    """Return max(followers, connections) shown on the profile top card, or None if not found.
    LinkedIn shows e.g. '1,460 followers' and '500+ connections' (500 is its display cap)."""
    try:
        txt = page.locator("main").inner_text()[:4000]
    except Exception:
        return None
    nums = []
    for m in re.finditer(r"([\d,]+)\+?\s+(followers|connections)", txt, re.I):
        try:
            nums.append(int(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return max(nums) if nums else None

def _finish_modal(page, cfg, first_name):
    pause(1, 2)
    dlg = page.locator("div[role='dialog']").first
    if dlg.count() and re.search(r"email", dlg.inner_text(), re.I):
        page.keyboard.press("Escape")
        return "skipped"
    if cfg["send_note"]:
        add = page.get_by_role("button", name=re.compile(r"Add a note", re.I))
        if add.count():
            add.first.click()
            pause(0.6, 1.2)
            page.locator("textarea").first.fill(cfg["note_template"].format(first_name=first_name)[:290])
            pause(0.6, 1.2)
            page.get_by_role("button", name=re.compile(r"^Send$", re.I)).first.click()
            return "sent"
    send = page.get_by_role("button", name=re.compile(r"^(Send without a note|Send)$", re.I))
    if send.count():
        send.first.click()
        return "sent"
    return "failed"

def run_connect(page, c, cfg, live, limit=None):
    if live and not in_active_hours(cfg):
        print("Outside active_hours - not sending.")
        return
    remaining = cfg["daily_limit"] - db.sent_today(c)
    if limit is not None:
        remaining = min(remaining, limit)
    print(f"Mode: {'LIVE' if live else 'DRY RUN'} | remaining today: {remaining}")
    if remaining <= 0:
        return
    sent = 0
    # fetch plenty: leads without a Connect button are skipped and don't use up the quota
    for lead in db.next_leads(c, 500):
        if sent >= remaining:
            break
        first = lead["name"].split()[0]
        if not live:
            print(f"  [dry] {lead['name']} (score {lead['score']}) {lead['url']}")
            sent += 1
            continue
        safe_goto(page, lead["url"])
        pause(3, 6)
        page.mouse.wheel(0, random.randint(200, 500))
        pause(1, 2)
        name = _profile_name(page, lead["name"])
        min_reach = cfg.get("min_reach", 0)
        if min_reach:
            reach = _profile_reach(page)
            if reach is not None and reach < min_reach:
                db.mark(c, lead["id"], "low_profile", f"reach={reach}<{min_reach}")
                print(f"  skip (small profile, {reach} < {min_reach}): {name}")
                continue
        btn = _find_connect(page, name)
        if btn is None:
            db.mark(c, lead["id"], "no_connect_button")
            print(f"  skip (no Connect button - Follow/Message/Pending only): {name}")
            continue
        try:
            btn.scroll_into_view_if_needed(timeout=8000)
            btn.click(timeout=8000)
            status = _finish_modal(page, cfg, first)
        except Exception as e:
            print(f"  click error on {name}: {str(e).splitlines()[0][:120]}")
            status = "failed"
        if status == "failed":
            dump_debug(page, f"fail_{lead['id']}")
            page.keyboard.press("Escape")
        db.mark(c, lead["id"], status)
        print(f"  {status}: {name}")
        if status == "sent":
            sent += 1
        if weekly_limit_hit(page):
            print("Weekly limit reached - stopping.")
            return
        pause(cfg["min_delay_sec"], cfg["max_delay_sec"])