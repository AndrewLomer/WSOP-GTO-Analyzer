import re
import time
import json

import pandas as pd
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0"}
FEED = ("https://www.pokernews.com/reporting-uroborus.json.php"
        "?v2&day_id={day_id}&event_id=5587&filter=%5B%5D&ts_anchor={anchor}&offset=10&page=0")
BASE_URL = "https://www.pokernews.com/tours/wsop/2026-wsop/2026-wsop-main-event/"
DAYS = {9: 15923, 10: 15924, 11: 15925}


def extract_hands(html):
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for post in soup.select("main.event__post__body") or [soup]:
        current = None
        for p in post.find_all("p"):
            if p.find("sub") or "event__tags" in (p.get("class") or []):
                continue
            text = p.get_text(" ", strip=True)
            m = re.match(r"Hand #(\d+):\s*(.*)", text)
            if m:
                current = {"hand": int(m.group(1)), "description": m.group(2)}
                out.append(current)
            elif current is not None:
                current["description"] += " " + text
    return out


def scrape_day(day_id, page_url):
    rows = {}
    anchor = False
    seen = set()

    for _ in range(50):
        r = requests.get(FEED.format(day_id=day_id, anchor=anchor), headers=HEADERS)
        r.raise_for_status()
        j = r.json()

        payload = j["data"]
        html = payload if isinstance(payload, str) else json.dumps(payload)
        html = html.encode().decode("unicode_escape") if "\\u" in html else html
        for h in extract_hands(html):
            rows[h["hand"]] = h

        nxt = j["ts_anchor"]
        if not nxt or nxt in seen:
            break
        seen.add(nxt)
        anchor = nxt
        time.sleep(1)

    page = requests.get(page_url, headers=HEADERS)
    page.raise_for_status()
    for h in extract_hands(page.text):
        rows[h["hand"]] = h

    return pd.DataFrame(rows.values()).sort_values("hand").reset_index(drop=True)


def scrape_all():
    days = [scrape_day(day_id, f"{BASE_URL}day{n}/") for n, day_id in DAYS.items()]
    return (pd.concat(days).drop_duplicates(subset="hand")
              .sort_values("hand").reset_index(drop=True))


if __name__ == "__main__":
    hands = scrape_all()
    hands.to_csv("all_hands.csv", index=False)
    print(len(hands), hands["hand"].min(), hands["hand"].max())