import json, re
from collections import Counter
from browser import pause, safe_goto

STOP = set("""the and for with that this from your you are our their has have was were will can not but all any
into over more most than then them they who what when where how why its it's a an of in on at to by as is be or
i we my me us he she his her about experience skills years work working help building build using use also
connections followers contact info show more less see""".split())

def scrape_own_profile(page, out="profile.json"):
    safe_goto(page, "https://www.linkedin.com/in/me/")
    pause(4, 6)
    page.mouse.wheel(0, 2500)
    pause(2, 3)
    name = page.locator("h1").first.inner_text().strip() if page.locator("h1").count() else ""
    headline = ""
    if page.locator("div.text-body-medium").count():
        headline = page.locator("div.text-body-medium").first.inner_text().strip()
    text = page.locator("main").inner_text() if page.locator("main").count() else page.locator("body").inner_text()
    words = [w for w in re.findall(r"[a-zA-Z][a-zA-Z+#.]{2,}", text.lower()) if w not in STOP]
    top = [w for w, _ in Counter(words).most_common(25)]
    data = {"name": name, "headline": headline, "top_terms": top, "url": page.url}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return data