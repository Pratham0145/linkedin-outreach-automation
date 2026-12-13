# LinkedIn Outreach System (Playwright)

Pipeline: init-profile -> discover (search + score) -> connect (send) -> sync (track accepts) -> report.
State lives in SQLite (outreach.db).

## Setup
    pip install -r requirements.txt
    playwright install chromium

## Workflow
    python main.py init-profile      # scrapes YOUR profile -> profile.json (keywords for targeting)
    # edit config.yaml: queries, keywords, locations, limits
    python main.py discover          # finds + scores new personas, stores in DB
    python main.py connect           # DRY RUN: shows who would be contacted
    python main.py connect --live    # sends (daily cap, active hours, random delays)
    python main.py sync              # marks accepted connections
    python main.py report            # funnel counts
    python main.py run --live        # sync + discover + connect in one go

## Daily automation (your own machine)
cron (Linux/Mac), 10:30 every weekday:
    30 10 * * 1-5 cd /path/to/li_outreach && python main.py run --live >> run.log 2>&1
Windows: Task Scheduler running the same command.

## Notes
- First run opens a browser; log in manually once. Session persists in ./li_session.
- Keep daily_limit low (10-20). LinkedIn's terms restrict automation; accounts can be limited.
- LinkedIn's markup changes often: if discovery finds 0 cards or Connect isn't clicked,
  adjust the selectors in discover.py / connect.py.
