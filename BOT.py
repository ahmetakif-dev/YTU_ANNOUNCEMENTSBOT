"""CLI entry point for the Tech News & Creator Tracker Bot."""

from __future__ import annotations

import argparse

from dotenv import load_dotenv

from tracker.runner import run_tracker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tech News & Creator Tracker Bot (Telegram Notifier)"
    )
    parser.add_argument(
        "--targets",
        default="targets.json",
        help="Path to targets configuration JSON file (default: targets.json)",
    )
    parser.add_argument(
        "--state",
        default="state.json",
        help="Path to persistent state JSON file (default: state.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run without sending Telegram messages or saving state.json",
    )
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()
    summary = run_tracker(
        targets_path=args.targets,
        state_path=args.state,
        dry_run=args.dry_run,
    )
    print(
        f"Run complete: checked={summary['checked']}, "
        f"seeded={summary['seeded']}, "
        f"notified={summary['notified']}, "
        f"errors={summary['errors']}"
    )


if __name__ == "__main__":
    main()
