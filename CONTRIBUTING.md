# Before you push this to GitHub

## What is and isn't in the repo
- Committed: the Python scripts, `config.yaml`, the CSV exports, the schedule scripts.
- Ignored (local only, never commit): `li_session/` (your logged-in LinkedIn cookies -
  anyone with it is you on LinkedIn), `outreach.db`, `logs/`, `debug/`, `profile.json`.

## Safety check before your first push
```
git status
```
Make sure you do not see `li_session/`, `outreach.db` or any file containing your
LinkedIn password / cookies. If you do, it is covered by `.gitignore`.

Do not put your LinkedIn password, email or session cookies in any file or in a commit
message. They belong in `li_session/` only, and that folder stays out of Git.

## Public repo vs private repo
- `public`: the CSVs contain names, headlines and profile URLs of real people
  (potential contacts). Fine to share; not fine to combine with your own session.
- `private`: recommended if the CSVs will be visible to anyone.

## If you already committed something sensitive
Rotating is the only real fix: log out everywhere / change your LinkedIn password,
then rewrite history or delete the repo and start fresh. Do not just "remove the file
and commit again" - the old blob stays in history.

## Repo name ideas (pick one, short, no spaces)
- `linkedin-outreach-automation`
- `li-outreach-pipeline`
- `linkedin-connect-tracker`
- `ai-recruiter-outreach-bot`
- `playwright-linkedin-outreach`

Avoid putting your own name, phone number, or company/client names in the repo name.

## Optional: stop the repo from being searchable by your data
If you want a clean start without the CSV history:
```
git checkout --orphan clean-history
git add -A
git commit -m "Initial commit"
git branch -D main
git branch -M main
```
