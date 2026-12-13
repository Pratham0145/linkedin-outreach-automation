from browser import pause, safe_goto
import db

def sync_accepts(page, c):
    """Marks sent leads as accepted if they appear in your recent connections."""
    safe_goto(page, "https://www.linkedin.com/mynetwork/invite-connect/connections/")
    pause(4, 6)
    for _ in range(6):
        page.mouse.wheel(0, 2500)
        pause(1.5, 2.5)
    text = page.locator("body").inner_text().lower()
    hits = 0
    for lead in c.execute("SELECT * FROM leads WHERE status='sent'").fetchall():
        if lead["name"].lower() in text:
            db.mark(c, lead["id"], "accepted")
            hits += 1
            print(f"  accepted: {lead['name']}")
    print(f"Sync done: {hits} newly accepted")