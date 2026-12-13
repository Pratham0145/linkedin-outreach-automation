import argparse, contextlib, os, random, sys, time, traceback
from datetime import datetime
import yaml
import db
from browser import session, LoginRequired
from own_profile import scrape_own_profile
from discover import discover, rescore
from connect import run_connect, in_active_hours
from sync import sync_accepts

ALERT_FILE = "NEEDS_LOGIN.txt"


class Tee:
    """Send everything printed to the console AND to a log file (with time stamps)."""
    def __init__(self, console, logfile):
        self.console, self.f, self.bol = console, logfile, True

    def write(self, s):
        try:
            self.console.write(s)
        except Exception:
            pass
        for part in s.splitlines(True):
            if self.bol and part.strip():
                self.f.write(datetime.now().strftime("%H:%M:%S  "))
            self.f.write(part)
            self.bol = part.endswith("\n")
        self.f.flush()

    def flush(self):
        try:
            self.console.flush()
        except Exception:
            pass
        self.f.flush()


def run_daily(cfg, c, limit=None, no_delay=False, show=False):
    """One unattended daily run: sync -> (discover if queue is low) -> connect. Returns exit code."""
    os.makedirs("logs", exist_ok=True)
    logname = f"logs/daily_{datetime.now():%Y-%m-%d}.log"
    code = 0
    with open(logname, "a", encoding="utf-8") as logf, contextlib.redirect_stdout(Tee(sys.stdout, logf)):
        print(f"=== daily run {datetime.now():%Y-%m-%d %H:%M} ===")
        try:
            if not in_active_hours(cfg):
                print("Outside active_hours - nothing to do.")
                return 0
            delay = cfg.get("random_start_delay_min", 0)
            if delay and not no_delay:
                wait = random.uniform(0, delay * 60)
                print(f"Random start delay: {wait / 60:.1f} min")
                time.sleep(wait)
                if not in_active_hours(cfg):
                    print("Active hours ended while waiting - stopping.")
                    return 0
            queue = c.execute("SELECT COUNT(*) n FROM leads WHERE status='discovered'").fetchone()["n"]
            with session(cfg, headless=not show, interactive=False) as page:
                sync_accepts(page, c)
                if queue < cfg.get("min_queue", 40):
                    print(f"Queue is low ({queue} < {cfg.get('min_queue', 40)}) - running discovery")
                    discover(page, c, cfg)
                run_connect(page, c, cfg, True, limit)
            if os.path.exists(ALERT_FILE):
                os.remove(ALERT_FILE)
            print("Daily run finished OK.")
        except LoginRequired as e:
            msg = f"{datetime.now():%Y-%m-%d %H:%M}  LOGIN REQUIRED: {e}\nRun:  python main.py login\n"
            open(ALERT_FILE, "w", encoding="utf-8").write(msg)
            print(msg)
            code = 2
        except Exception:
            traceback.print_exc()
            code = 1
        finally:
            s, n = db.export_csv(c)
            print(f"CSV updated ({s} sent, {n} leads). Today: {db.sent_today(c)} sent, "
                  f"last 7 days: {db.sent_last_7_days(c)}")
    return code


def main():
    ap = argparse.ArgumentParser(description="LinkedIn outreach system (Playwright)")
    ap.add_argument("cmd", choices=["login", "init-profile", "discover", "connect", "sync", "report",
                                    "export", "rescore", "run", "daily"])
    ap.add_argument("--live", action="store_true", help="actually send requests (default is dry run)")
    ap.add_argument("--headless", action="store_true", help="run the browser without a window")
    ap.add_argument("--show", action="store_true", help="(daily) show the browser window instead of headless")
    ap.add_argument("--no-delay", action="store_true", help="(daily) skip the random start delay")
    ap.add_argument("--limit", type=int, default=None, help="max requests this run (for testing)")
    ap.add_argument("--config", default="config.yaml")
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    c = db.conn(cfg["db_path"])

    if a.cmd == "daily":
        sys.exit(run_daily(cfg, c, a.limit, a.no_delay, a.show))

    if a.cmd == "report":
        for r in db.stats(c):
            print(f"{r['status']:<20}{r['n']}")
        print("sent today:", db.sent_today(c), "| last 7 days:", db.sent_last_7_days(c),
              "| daily cap:", cfg["daily_limit"])
        print("per day:", ", ".join(f"{r['day']}: {r['n']}" for r in db.daily_counts(c)))
        return

    if a.cmd == "export":
        s, n = db.export_csv(c)
        print(f"Wrote {db.SENT_CSV} ({s} sent) and {db.ALL_CSV} ({n} leads). Log: {db.ACTIVITY_CSV}")
        return

    if a.cmd == "rescore":
        rescore(c, cfg)
        return

    if a.cmd == "login":      # visible browser, saves the session used by the headless daily run
        with session(cfg, headless=False, interactive=True):
            print("Logged in - session saved in", cfg["user_data_dir"])
        if os.path.exists(ALERT_FILE):
            os.remove(ALERT_FILE)
        return

    headless = a.headless or cfg.get("headless", False)
    with session(cfg, headless=headless, interactive=not headless) as page:
        if a.cmd == "init-profile":
            d = scrape_own_profile(page)
            print("Saved profile.json - review top_terms and copy useful ones into config.yaml\n", d)
        elif a.cmd == "discover":
            discover(page, c, cfg)
        elif a.cmd == "connect":
            run_connect(page, c, cfg, a.live, a.limit)
        elif a.cmd == "sync":
            sync_accepts(page, c)
        elif a.cmd == "run":
            sync_accepts(page, c)
            discover(page, c, cfg)
            run_connect(page, c, cfg, a.live, a.limit)
    s, n = db.export_csv(c)
    print(f"CSV updated: {db.SENT_CSV} ({s} sent), {db.ALL_CSV} ({n} leads), log: {db.ACTIVITY_CSV}")


if __name__ == "__main__":
    main()