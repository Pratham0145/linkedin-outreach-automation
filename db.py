import csv, os, sqlite3
from datetime import datetime, date

ACTIVITY_CSV = "activity_log.csv"      # one row per action, appended live (the 'log')
SENT_CSV = "sent_requests.csv"         # everyone a request was sent to (rewritten after each run)
ALL_CSV = "all_leads.csv"              # every lead with its current status

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT, url TEXT UNIQUE, headline TEXT, card_text TEXT,
  score INTEGER, status TEXT DEFAULT 'discovered',
  query TEXT, found_at TEXT, sent_at TEXT, accepted_at TEXT, note TEXT
);
"""

def conn(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c

def add_lead(c, name, url, headline, card_text, score, query):
    try:
        c.execute(
            "INSERT INTO leads(name,url,headline,card_text,score,query,found_at) VALUES(?,?,?,?,?,?,?)",
            (name, url, headline, card_text, score, query, datetime.now().isoformat(timespec="seconds")),
        )
        c.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def sent_today(c):
    r = c.execute("SELECT COUNT(*) n FROM leads WHERE status IN ('sent','accepted') AND substr(sent_at,1,10)=?",
                  (str(date.today()),)).fetchone()
    return r["n"]

def next_leads(c, limit):
    return c.execute("SELECT * FROM leads WHERE status='discovered' ORDER BY score DESC, id LIMIT ?", (limit,)).fetchall()

def log_activity(lead, status, detail=""):
    new = not os.path.exists(ACTIVITY_CSV)
    with open(ACTIVITY_CSV, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["timestamp", "name", "profile_url", "headline", "score", "status", "detail"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), lead["name"], lead["url"],
                    lead["headline"], lead["score"], status, detail])

def mark(c, lead_id, status, detail=""):
    ts = datetime.now().isoformat(timespec="seconds")
    lead = c.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if lead is not None and status != "discovered":
        log_activity(lead, status, detail)
    if status == "sent":
        c.execute("UPDATE leads SET status=?, sent_at=? WHERE id=?", (status, ts, lead_id))
    elif status == "accepted":
        c.execute("UPDATE leads SET status=?, accepted_at=? WHERE id=?", (status, ts, lead_id))
    else:
        c.execute("UPDATE leads SET status=? WHERE id=?", (status, lead_id))
    c.commit()

def stats(c):
    return c.execute("SELECT status, COUNT(*) n FROM leads GROUP BY status ORDER BY n DESC").fetchall()


def _write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: opens cleanly in Excel
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def export_csv(c):
    """Rewrite sent_requests.csv and all_leads.csv from the database."""
    cols = ["name", "url", "headline", "score", "status", "query", "found_at", "sent_at", "accepted_at"]
    sent = c.execute(f"SELECT {','.join(cols)} FROM leads WHERE sent_at IS NOT NULL ORDER BY sent_at").fetchall()
    _write_csv(SENT_CSV, cols, [tuple(r) for r in sent])
    allr = c.execute(f"SELECT {','.join(cols)} FROM leads ORDER BY score DESC, id").fetchall()
    _write_csv(ALL_CSV, cols, [tuple(r) for r in allr])
    return len(sent), len(allr)

def daily_counts(c):
    return c.execute("SELECT substr(sent_at,1,10) day, COUNT(*) n FROM leads "
                     "WHERE sent_at IS NOT NULL GROUP BY day ORDER BY day DESC LIMIT 14").fetchall()

def sent_last_7_days(c):
    return c.execute("SELECT COUNT(*) n FROM leads WHERE sent_at >= datetime('now','localtime','-7 days')").fetchone()["n"]