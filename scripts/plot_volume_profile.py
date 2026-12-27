"""Plot the hourly volume curve of one edge from demand/volume_profile.json.

A manual check of the profile, not part of the running system: matplotlib is
not a project dependency, so run the script in a throwaway container:

    docker run --rm -v "<repo>:/repo" -w /repo python:3.11-slim-bookworm sh -c \
        "pip install -q matplotlib==3.11.2 && python scripts/plot_volume_profile.py \
        --output /repo/<somewhere outside auris-data>/volume_profile.png"

Without --edge the busiest 07:00-09:00 edge whose range is not estimated is
drawn. One line per day type (all, weekday, weekend); a gap is an hour without
counts, a hollow marker an estimated hour, the shaded band the morning peak.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display in the container
import matplotlib.pyplot as plt  # noqa: E402

DEFAULT_PROFILE = Path("auris-data/demand/volume_profile.json")
STYLES = {"all": ("black", "-"), "weekday": ("tab:blue", "--"), "weekend": ("tab:orange", ":")}


def pick_edge(document: dict) -> str:
    """The busiest morning-peak edge without estimated hours, else the busiest one."""
    peak = document["meta"]["peakSummary"]["edges"]["all"]
    if not peak:
        raise SystemExit("volume_profile.json has no edge with a full morning peak; pass --edge")
    return next((e["edgeId"] for e in peak if not e["estimated"]), peak[0]["edgeId"])


def plot(document: dict, edge_id: str, output: Path) -> None:
    edge = document["edges"].get(edge_id)
    if edge is None:
        raise SystemExit(f"edge {edge_id!r} is not in volume_profile.json")
    peak = document["meta"]["peakSummary"]["range"]
    hours = list(range(24))

    fig, ax = plt.subplots(figsize=(10, 5))
    # Hour h is drawn at x = h, so the band runs half an hour past the first and last hour.
    ax.axvspan(peak["start"] - 0.5, peak["end"] - 0.5, color="0.9", label="morning peak")
    for day_type, (color, line) in STYLES.items():
        profile = edge["profiles"][day_type]
        volumes = [math.nan if v is None else v for v in profile["volume"]]
        if all(math.isnan(v) for v in volumes):
            continue
        ax.plot(hours, volumes, color=color, linestyle=line, marker="o", label=day_type)
        estimated = [h for h in hours if profile["estimated"][h]]
        ax.plot(
            estimated, [volumes[h] for h in estimated], linestyle="none", marker="o",
            markersize=10, markerfacecolor="white", markeredgecolor=color,
        )

    points = ", ".join(f"{p['segmentId']} {p['direction']}" for p in edge["points"])
    ax.set_title(f"Hourly volume, edge {edge_id} (count points: {points})")
    ax.set_xlabel("hour of day (local NYC time)")
    ax.set_ylabel(document["meta"]["unit"])
    ax.set_xticks(hours)
    ax.set_xlim(-0.5, 23.5)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3)
    ax.legend()
    source = document["meta"]["source"]
    fig.text(
        0.01, 0.01,
        f"{source['file']} sha256 {source['sha256'][:12]}, {source['rows']} rows, "
        f"{source['dateRange']['from']} to {source['dateRange']['to']}; hollow = estimated",
        fontsize=7, color="0.4",
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=120)
    print(f"wrote {output} for edge {edge_id}")


def main() -> None:
    p = argparse.ArgumentParser(description="Plot one edge of volume_profile.json.")
    p.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    p.add_argument("--edge", help="edge id (default: busiest non-estimated 07:00-09:00 edge)")
    p.add_argument("--output", type=Path, required=True, help="PNG file to write")
    args = p.parse_args()
    document = json.loads(args.profile.read_text(encoding="utf-8"))
    plot(document, args.edge or pick_edge(document), args.output)


if __name__ == "__main__":
    main()
