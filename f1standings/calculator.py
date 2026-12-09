"""Fetch and calculate custom Formula 1 championship standings."""

import json
from decimal import Decimal
from urllib.request import urlopen


BASE_URL = "https://api.jolpi.ca/ergast/f1"
CATEGORIES = ("drivers", "constructors")
CHAMPIONSHIP_CHOICES = (*CATEGORIES, "both")


class InvalidStandingsSelection(ValueError):
    """The selected season or round range cannot be calculated."""


class StandingsUnavailable(ValueError):
    """The data source has no standings for the selected round."""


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
        raise StandingsUnavailable(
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


def resolve_end_round(year, start_round, end_round, championship):
    """Validate the selection and resolve a blank end round to the latest."""
    if year < 1950:
        raise InvalidStandingsSelection("F1 seasons start in 1950.")

    if start_round < 1:
        raise InvalidStandingsSelection("Starting round must be at least 1.")

    if championship in ("constructors", "both") and year < 1958:
        raise InvalidStandingsSelection(
            "The Constructors' Championship started in 1958."
        )

    if end_round is not None and end_round < start_round:
        raise InvalidStandingsSelection("End round must be at least the start round.")

    latest, _ = fetch_standings(year, "drivers")
    if start_round > latest or (end_round is not None and end_round > latest):
        raise InvalidStandingsSelection(
            f"Latest completed round for {year} is {latest}."
        )

    return latest if end_round is None else end_round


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


def rank_standings(results):
    """Yield the position and entry for each result, sharing ranks for ties."""
    last_key = None
    rank = 0

    for index, entry in enumerate(results, 1):
        key = (entry["points"], entry["wins"])

        if key != last_key:
            rank = index

        last_key = key
        yield rank, entry
