"""Standalone export: python scripts/generate_streak_svg.py [username] [output.svg]."""
import argparse
import json
from pathlib import Path
from urllib.error import URLError

from fetch_contributions import USERNAME, OUT_PATH, build_data, fetch_days
from render_heatmap_svg import render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username", nargs="?", default=USERNAME)
    parser.add_argument("output", nargs="?", type=Path, default=Path("streak.svg"))
    args = parser.parse_args()
    try:
        data = build_data(fetch_days(args.username), args.username)
    except (URLError, TimeoutError, ValueError):
        if not OUT_PATH.exists():
            raise
        data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        if data["username"].lower() != args.username.lower():
            raise
        print(f"Live calendar unavailable. Using snapshot from {data['generated_at']}.")
    args.output.write_text(render(data), encoding="utf-8")


if __name__ == "__main__":
    main()
