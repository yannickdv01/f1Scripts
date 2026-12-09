"""Run the custom Formula 1 championship calculator in a terminal."""

import argparse
from urllib.error import HTTPError, URLError

from .calculator import (
    CATEGORIES,
    CHAMPIONSHIP_CHOICES,
    InvalidStandingsSelection,
    calculate_custom_standings,
    rank_standings,
    resolve_end_round,
)


def print_standings(year, start_round, end_round, category, results):
    title = (
        "DRIVERS' CHAMPIONSHIP"
        if category == "drivers"
        else "CONSTRUCTORS' CHAMPIONSHIP"
    )

    print("\n" + "=" * 80)
    print(f"  CUSTOM F1 {title}")
    print(f"  SEASON {year} | ROUNDS {start_round} - {end_round}")
    print("=" * 80)

    if category == "drivers":
        print(
            f"{'POS':<6}{'DRIVER':<26}"
            f"{'TEAM':<25}{'POINTS':>10}{'WINS':>8}"
        )
    else:
        print(
            f"{'POS':<6}{'CONSTRUCTOR':<51}"
            f"{'POINTS':>10}{'WINS':>8}"
        )

    print("-" * 80)

    for rank, entry in rank_standings(results):
        points = f"{entry['points']:g}"

        if category == "drivers":
            print(
                f"{rank:<6}"
                f"{entry['name'][:25]:<26}"
                f"{entry['team'][:24]:<25}"
                f"{points:>10}"
                f"{entry['wins']:>8}"
            )
        else:
            print(
                f"{rank:<6}"
                f"{entry['name'][:50]:<51}"
                f"{points:>10}"
                f"{entry['wins']:>8}"
            )

    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(
        prog="f1standingsscript.py",
        description=(
            "F1 Custom Championship Calculator\n\n"
            "Calculate custom Formula 1 Drivers' and Constructors' "
            "Championship standings from any selected round.\n"
            "All points earned before the starting round are ignored."
        ),
        epilog=(
            "EXAMPLES:\n"
            "  Drivers from round 10 onwards:\n"
            "    python3 f1standingsscript.py 2025 10\n\n"
            "  Constructors from round 10 onwards:\n"
            "    python3 f1standingsscript.py 2025 10 --type constructors\n\n"
            "  Both championships:\n"
            "    python3 f1standingsscript.py 2025 10 --type both\n\n"
            "  Both championships, rounds 10 to 18:\n"
            "    python3 f1standingsscript.py 2025 10 --end 18 --type both\n\n"
            "  Show this help message:\n"
            "    python3 f1standingsscript.py --help\n\n"
            "DATA SOURCE:\n"
            "  Jolpica F1 API (https://api.jolpi.ca)\n"
            "  No API key required."
        ),
        formatter_class=argparse.RawTextHelpFormatter
    )

    parser.add_argument(
        "year",
        type=int,
        metavar="YEAR",
        help="F1 season (e.g. 2025)"
    )

    parser.add_argument(
        "start_round",
        type=int,
        metavar="START_ROUND",
        help="First round included in the custom championship"
    )

    parser.add_argument(
        "--end",
        type=int,
        metavar="ROUND",
        default=None,
        help="Last round to include (default: latest completed)"
    )

    parser.add_argument(
        "--type",
        choices=CHAMPIONSHIP_CHOICES,
        default="drivers",
        metavar="{drivers,constructors,both}",
        help=(
            "Championship to calculate:\n"
            "  drivers      Drivers' Championship (default)\n"
            "  constructors Constructors' Championship\n"
            "  both         Both championships"
        )
    )

    args = parser.parse_args()

    try:
        end_round = resolve_end_round(
            args.year, args.start_round, args.end, args.type
        )
        categories = CATEGORIES if args.type == "both" else (args.type,)

        for category in categories:
            results = calculate_custom_standings(
                args.year,
                args.start_round,
                end_round,
                category
            )

            print_standings(
                args.year,
                args.start_round,
                end_round,
                category,
                results
            )

    except InvalidStandingsSelection as error:
        parser.error(str(error))
    except (HTTPError, URLError, ValueError) as error:
        print(f"Error: {error}")
