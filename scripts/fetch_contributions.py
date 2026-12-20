"""Read GitHub's public contribution calendar. Never invent counts for missing data."""
import datetime as dt
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USERNAME = os.environ.get("GH_PROFILE_USER", "satyasanatan989")
OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "contributions.json"


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = []
        self.tips = {}
        self.target = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in attrs.get("class", "").split():
            if attrs.get("data-date"):
                self.cells.append(attrs)
        if tag == "tool-tip":
            self.target = attrs.get("for")

    def handle_data(self, text):
        if self.target:
            self.tips[self.target] = self.tips.get(self.target, "") + text

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.target = None


def parse_days(markup):
    calendar = Calendar()
    calendar.feed(markup)
    calendar.close()
    days = []
    for cell in calendar.cells:
        label = calendar.tips.get(cell.get("id"), "") or cell.get("aria-label", "")
        match = re.match(r"\s*(no|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\s+contributions?\b", label, re.I)
        if match:
            value = match.group(1).lower()
            count = 0 if value == "no" else int(value.replace(",", ""))
        elif not label.strip() and cell.get("data-level") == "0":
            count = 0
        else:
            raise ValueError(f"Missing or unreadable count on {cell['data-date']}")
        days.append({"date": cell["data-date"], "count": count})
    days.sort(key=lambda day: day["date"])
    validate(days)
    return days


def validate(days):
    if not days:
        raise ValueError("No contribution days found")
    previous = None
    for day in days:
        date = dt.date.fromisoformat(day["date"])
        if date.isoformat() != day["date"] or (previous and (date - previous).days != 1):
            raise ValueError(f"Expected consecutive, unique calendar dates at {date}")
        if type(day["count"]) is not int or day["count"] < 0:
            raise ValueError(f"Invalid contribution count on {date}")
        previous = date


def fetch_days(username=USERNAME):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", username):
        raise ValueError("Invalid GitHub username")
    request = Request(f"https://github.com/users/{username}/contributions",
                      headers={"User-Agent": "profile-calendar/2", "Accept-Language": "en-US"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                days = parse_days(response.read().decode("utf-8"))
            # GitHub normally returns 52 full weeks plus the current partial week.
            if not 365 <= len(days) <= 371:
                raise ValueError(f"Unexpected annual calendar length: {len(days)} days")
            today = dt.datetime.now(dt.timezone.utc).date()
            if abs((today - dt.date.fromisoformat(days[-1]["date"])).days) > 1:
                raise ValueError("GitHub returned a stale calendar")
            return days
        except (URLError, TimeoutError) as error:
            if attempt == 2 or (isinstance(error, HTTPError) and error.code < 500):
                raise
            time.sleep(2 ** attempt)


def compute_current_streak(days):
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1  # the final day is still in progress
    end = idx
    while idx >= 0 and days[idx]["count"] > 0:
        idx -= 1
    if end == idx:
        return 0, None, None
    return end - idx, days[idx + 1]["date"], days[end]["date"]


def compute_longest_streak(days):
    longest = run = 0
    longest_start = longest_end = None
    run_start_idx = None
    for i, d in enumerate(days):
        if d["count"] > 0:
            if run == 0:
                run_start_idx = i
            run += 1
            if run > longest:
                longest = run
                longest_start = days[run_start_idx]["date"]
                longest_end = days[i]["date"]
        else:
            run = 0
    return longest, longest_start, longest_end


def build_data(days, username=USERNAME):
    validate(days)
    total = sum(d["count"] for d in days)
    active_days = sum(1 for d in days if d["count"] > 0)
    best = max(days, key=lambda d: d["count"])
    cur_len, cur_start, cur_end = compute_current_streak(days)
    long_len, long_start, long_end = compute_longest_streak(days)

    monthly = {}
    for d in days:
        key = d["date"][:7]
        monthly[key] = monthly.get(key, 0) + d["count"]
    monthly_list = [{"month": k, "total": v} for k, v in sorted(monthly.items())]

    return {
        "username": username,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "range": {"start": days[0]["date"], "end": days[-1]["date"]},
        "total_contributions": total,
        "active_days": active_days,
        "avg_per_active_day": round(total / active_days, 1) if active_days else 0,
        "current_streak": {"length": cur_len, "start": cur_start, "end": cur_end},
        "longest_streak": {"length": long_len, "start": long_start, "end": long_end},
        "best_day": {"date": best["date"], "count": best["count"]},
        "monthly": monthly_list,
        "days": days,
    }


if __name__ == "__main__":
    data = build_data(fetch_days())
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = OUT_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(OUT_PATH)
    print(f"Saved {len(data['days'])} days, {data['total_contributions']} contributions")
