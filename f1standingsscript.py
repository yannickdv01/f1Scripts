
import argparse
import json
from decimal import Decimal
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

BASE_URL = "https://api.jolpi.ca/ergast/f1"


def fetch_standings(year, category="drivers", round_number=None):
    """Fetch cumulative driver or constructor standings."""

    endpoint = {
        "drivers": "driverstandings",
        "constructors": "constructorstandings"
    }[category]

    if round_number is None:
        url = f"{BASE_URL}/{year}/{endpoint}.json?limit=100"
    else:
        url = f"{BASE_URL}/{year}/{round_number}/{endpoint}.json?limit=100"

    with urlopen(url, timeout=15) as response:
        data = json.load(response)

    lists = data["MRData"]["StandingsTable"]["StandingsLists"]

    if not lists:
        raise ValueError(
            f"No {category} standings available for {year}, "
            f"round {round_number or 'latest'}."
        )

    snapshot = lists[0]
    entries = snapshot[
        "DriverStandings" if category == "drivers"
        else "ConstructorStandings"
    ]

    standings = {}

    for entry in entries:
        if category == "drivers":
            entity = entry["Driver"]
            entity_id = entity["driverId"]
            name = f"{entity['givenName']} {entity['familyName']}"
            team = ", ".join(
                c["name"] for c in entry["Constructors"]
            )
        else:
            entity = entry["Constructor"]
            entity_id = entity["constructorId"]
            name = entity["name"]
            team = ""

        standings[entity_id] = {
            "name": name,
            "team": team,
            "points": Decimal(entry["points"]),
            "wins": int(entry["wins"])
        }

    return int(snapshot["round"]), standings


def calculate_custom_standings(year, start_round, end_round, category):
    """Calculate only points earned within the chosen rounds."""

    _, final = fetch_standings(year, category, end_round)

    if start_round == 1:
        previous = {}
    else:
        _, previous = fetch_standings(
            year, category, start_round - 1
        )

    results = []

    for entity_id, entry in final.items():
        old = previous.get(entity_id, {})

        points = entry["points"] - old.get(
            "points", Decimal(0)
        )
        wins = entry["wins"] - old.get("wins", 0)

        results.append({
            "name": entry["name"],
            "team": entry["team"],
            "points": points,
            "wins": wins
        })

    results.sort(
        key=lambda x: (-x["points"], -x["wins"], x["name"])
    )

    return results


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

    last_key = None
    rank = 0

    for index, entry in enumerate(results, 1):
        key = (entry["points"], entry["wins"])

        if key != last_key:
            rank = index

        last_key = key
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
        choices=["drivers", "constructors", "both"],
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

    if args.year < 1950:
        parser.error("F1 seasons start in 1950.")

    if args.start_round < 1:
        parser.error("Starting round must be at least 1.")

    if args.type in ("constructors", "both") and args.year < 1958:
        parser.error(
            "The Constructors' Championship started in 1958."
        )

    try:
        latest, _ = fetch_standings(args.year, "drivers")

        end_round = args.end if args.end is not None else latest

        if end_round < args.start_round:
            parser.error("End round must be >= start round.")

        if end_round > latest:
            parser.error(
                f"Latest completed round for {args.year} is {latest}."
            )

        categories = (
            ["drivers", "constructors"]
            if args.type == "both"
            else [args.type]
        )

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

    except (HTTPError, URLError, ValueError) as error:
        print(f"Error: {error}")

if __name__ == "__main__":
    main()
