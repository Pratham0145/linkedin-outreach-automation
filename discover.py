import json, os, re
from urllib.parse import quote
from browser import pause, safe_goto
import db

# Runs in the page. Finds every /in/ profile link, then walks UP from each link to the
# largest ancestor that still contains links to only ONE distinct profile -> that is the card.
# Independent of LinkedIn's (obfuscated, changing) class names and of <li> structure.
EXTRACT_JS = r"""
() => {
  const slug = h => { const m = (h||'').match(/linkedin\.com\/in\/([^\/?#]+)/) || (h||'').match(/^\/in\/([^\/?#]+)/); return m ? m[1] : null; };
  const anchors = [...document.querySelectorAll('a[href*="/in/"]')].filter(a => slug(a.getAttribute('href')));
  const seen = new Map();
  for (const a of anchors) {
    const s = slug(a.getAttribute('href'));
    if (seen.has(s)) continue;
    let node = a, best = a;
    while (node.parentElement && node.parentElement !== document.body) {
      const p = node.parentElement;
      const slugs = new Set([...p.querySelectorAll('a[href*="/in/"]')]
        .map(x => slug(x.getAttribute('href'))).filter(Boolean));
      if (slugs.size > 1) break;
      node = p; best = p;
    }
    const text = (best.innerText || '').trim();
    const hasConnect = !!best.querySelector('[aria-label^="Invite"][aria-label*="to connect"]')
                       || /(^|\n)\s*Connect\s*(\n|$)/.test(text);
    seen.set(s, {slug: s, url: 'https://www.linkedin.com/in/' + s, text, hasConnect});
  }
  return [...seen.values()];
}
"""

def _has(text, term):
    """Whole-word / whole-phrase match. Plain substring matching was wrong: 'ai' matched
    'Jaiprakash', 'email', 'maintain'..."""
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text) is not None

def _count(text, terms):
    return sum(_has(text, t) for t in terms or [])

def score_card(text, cfg):
    t = text.lower()
    if _count(t, cfg.get("exclude_keywords")):
        return -1
    # every group in require_groups must have at least one hit (e.g. [AI topic] AND [senior/hiring])
    for group in cfg.get("require_groups") or []:
        if not _count(t, group):
            return -1
    s = 2 * _count(t, cfg.get("keywords"))
    s += 3 * _count(t, cfg.get("title_keywords"))
    s += 4 * _count(t, cfg.get("seniority_keywords"))
    s += 4 * _count(t, cfg.get("hiring_keywords"))
    s += 1 * _count(t, cfg.get("locations"))
    return s

def build_queries(cfg):
    qs = list(cfg.get("search_queries") or [])
    if not qs and os.path.exists("profile.json"):
        p = json.load(open("profile.json", encoding="utf-8"))
        if p.get("headline"):
            qs.append(p["headline"][:60])
        qs += [" ".join(p["top_terms"][i:i + 2]) for i in range(0, 6, 2)]
    return qs

def parse_card(text):
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    degree = re.compile(r"^[•·]?\s*(1st|2nd|3rd\+?)$", re.I)
    junk = re.compile(r"^(connect|follow|message|pending|view .*profile|status is .*|\d+ (mutual )?connections?.*)$", re.I)
    lines = [l for l in lines if not degree.match(l) and not junk.match(l)]
    name = re.sub(r"\s*[•·].*$", "", lines[0]).strip() if lines else "Unknown"
    headline = lines[1] if len(lines) > 1 else ""
    return name, headline

def dump_debug(page, tag):
    os.makedirs("debug", exist_ok=True)
    try:
        page.screenshot(path=f"debug/{tag}.png", full_page=False)
        open(f"debug/{tag}.html", "w", encoding="utf-8").write(page.content())
        print(f"  (debug saved: debug/{tag}.png / .html)  url={page.url}  title={page.title()!r}")
    except Exception as e:
        print("  debug dump failed:", e)

def discover(page, c, cfg):
    network = quote('["' + '","'.join(cfg["network"]) + '"]')
    new = 0
    for qi, q in enumerate(build_queries(cfg)):
        for pg in range(1, cfg["max_pages_per_query"] + 1):
            url = ("https://www.linkedin.com/search/results/people/"
                   f"?keywords={quote(q)}&network={network}&origin=GLOBAL_SEARCH_HEADER&page={pg}")
            safe_goto(page, url)
            try:
                page.wait_for_selector('a[href*="/in/"]', timeout=15000)
            except Exception:
                pass
            pause(2, 4)
            for _ in range(4):                       # trigger lazy loading
                page.mouse.wheel(0, 900)
                pause(0.8, 1.6)
            cards = page.evaluate(EXTRACT_JS)
            # drop your own profile / nav links
            cards = [c_ for c_ in cards if len(c_["text"]) > 20]
            print(f"[{q}] page {pg}: {len(cards)} cards")
            if not cards:
                dump_debug(page, f"q{qi}_p{pg}")
                break
            skipped_nc = 0
            for card in cards:
                if not card.get("hasConnect"):
                    skipped_nc += 1          # Follow / Message / Pending only -> not connectable
                    continue
                text = card["text"]
                name, headline = parse_card(text)
                sc = score_card(text, cfg)
                if sc < cfg["min_score"]:
                    continue
                if db.add_lead(c, name, card["url"], headline, text, sc, q):
                    new += 1
                    print(f"  + {name} (score {sc}) {headline[:70]}")
            if skipped_nc:
                print(f"  (skipped {skipped_nc} without a Connect button)")
            pause(4, 8)
    print(f"Discovery done: {new} new leads")
    return new


def rescore(c, cfg):
    """Re-parse headlines and re-apply scoring/excludes to leads not yet contacted."""
    rows = c.execute("SELECT id, card_text FROM leads WHERE status IN ('discovered','filtered','failed')").fetchall()
    kept = dropped = 0
    for r in rows:
        name, headline = parse_card(r["card_text"] or "")
        sc = score_card(r["card_text"] or "", cfg)
        status = "discovered" if sc >= cfg["min_score"] else "filtered"
        c.execute("UPDATE leads SET name=?, headline=?, score=?, status=? WHERE id=?",
                  (name, headline, sc, status, r["id"]))
        kept += status == "discovered"
        dropped += status == "filtered"
    c.commit()
    print(f"Rescored {len(rows)} leads: {kept} kept, {dropped} filtered out")