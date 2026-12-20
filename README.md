# My GitHub activity

An animated contribution calendar for [@satyasanatan989](https://github.com/satyasanatan989). Each square represents one date in the [saved GitHub calendar](data/contributions.json).

![Daily contributions, active days and streaks](contrib-heatmap.svg)

## Run locally

Use Python 3.11 or newer from the repository root. The calendar and tests use the standard library. Rendering from the saved snapshot works offline.

```sh
python -m unittest discover -s scripts -v
python scripts/render_heatmap_svg.py
python scripts/make_info_card.py
```

To update the snapshot, run `python scripts/fetch_contributions.py` and then render the heatmap again. Set `GH_PROFILE_USER` to select a different public account. To export a standalone SVG without changing the snapshot, use `python scripts/generate_streak_svg.py satyasanatan989 streak.svg`.

## How the numbers work

- The date range matches the weeks GitHub returns, including the current partial week. These are contributions, which can include more than commits.
- An active day has at least one contribution. A current streak may end today or yesterday. The longest streak is limited to the displayed dates.
- The last 30 days include the final date shown. The earliest date wins a tie for the best day.
- The graph uses five fixed ranges so a square has the same meaning across updates. It stays visible when animations are disabled.

[Update profile art](.github/workflows/update-profile-art.yml) runs daily at 06:17 UTC, on relevant script pushes to main, or manually from Actions. GitHub may delay scheduled runs. It reads the repository owner's public calendar and checks the snapshot before publishing. If the response is incomplete or unreadable, the previous graph stays in place. Check the [workflow history](https://github.com/satyasanatan989/my-github-activity/actions) and inspect GitHub's calendar markup before changing the parser.

## Optional portrait

The [profile overview](.github/README.md) also uses an ASCII portrait and a separate information card. Install Pillow to rebuild the portrait from the existing preprocessed image with `python scripts/make_ascii_svg.py`. To prepare a different photo, install `scripts/requirements-portrait.txt` with pip and run `python scripts/prep_photo.py path/to/photo.jpg` first. Background removal may download a model. Keep private source photos outside the repository.
