"""Fetch and calculate custom Formula 1 championship standings."""

import json
from collections import defaultdict
from decimal import Decimal
from urllib.request import urlopen


BASE_URL = "https://api.jolpi.ca/ergast/f1"
MAX_PAGES_PER_LOOKUP = 20
CATEGORIES = ("drivers", "constructors")
CHAMPIONSHIP_CHOICES = (*CATEGORIES, "both")


class InvalidStandingsSelection(ValueError):
    """The selected season or round range cannot be calculated."""


class StandingsUnavailable(ValueError):
    """The data source has no standings for the selected round."""


def _fetch_groups(url, table_key, groups_key, entries_key):
    """Yield groups from pages whose offsets count individual results."""
    offset = 0
    total = None

    for _ in range(MAX_PAGES_PER_LOOKUP):
        page_url = f"{url}&offset={offset}" if offset else url
        with urlopen(page_url, timeout=15) as response:
            data = json.load(response)["MRData"]

        if total is None:
            total = int(data["total"])

        groups = data[table_key][groups_key]
        page_size = sum(len(group[entries_key]) for group in groups)
        if not page_size and offset < total:
            raise ValueError(
                f"Jolpica returned an empty {entries_key} page at offset {offset}."
            )

        yield from groups
        offset += page_size
        if offset >= total:
            return

    raise ValueError(f"Jolpica lookup exceeded {MAX_PAGES_PER_LOOKUP} pages.")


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

    entries_key = "DriverStandings" if category == "drivers" else "ConstructorStandings"
    snapshots = _fetch_groups(url, "StandingsTable", "StandingsLists", entries_key)
    snapshot = next(snapshots, None)
    if snapshot is None:
        raise StandingsUnavailable(
            f"No {category} standings available for {year}, "
            f"round {round_number or 'latest'}."
        )

    entries = snapshot[entries_key]
    for page in snapshots:
        if page["round"] != snapshot["round"]:
            raise ValueError("The standings round changed during pagination. Try again.")
        entries.extend(page[entries_key])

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


def _constructor_race_points(season, position, points):
    """Apply early constructor scoring where it differed from driver scoring."""
    if season in (1958, 1959):
        # Fastest laps scored for drivers only in these seasons.
        finishing_points = {"1": 8, "2": 6, "3": 4, "4": 3, "5": 2}
        return min(points, Decimal(finishing_points.get(position, 0)))
    if season == 1961 and position == "1":
        return min(points, Decimal(8))
    return points


def _event_totals(year, start_round, end_round, categories):
    points = {category: defaultdict(Decimal) for category in categories}
    wins = {category: defaultdict(int) for category in categories}
    best_constructor_scores = {}
    sessions = [("results", "Results")]
    if year == "current" or int(year) >= 2021:
        sessions.append(("sprint", "SprintResults"))

    season_url = f"{BASE_URL}/{year}"
    if start_round == end_round:
        season_url = f"{season_url}/{start_round}"

    for endpoint, entries_key in sessions:
        url = f"{season_url}/{endpoint}.json?limit=100"
        for race in _fetch_groups(url, "RaceTable", "Races", entries_key):
            race_round = int(race["round"])
            if not start_round <= race_round <= end_round:
                continue

            season = int(race["season"])
            for entry in race[entries_key]:
                score = Decimal(entry["points"])
                position = entry.get("positionText") or entry["position"]
                won = endpoint == "results" and position == "1"

                if "drivers" in points:
                    driver_id = entry["Driver"]["driverId"]
                    points["drivers"][driver_id] += score
                    wins["drivers"][driver_id] += won

                constructor = entry.get("Constructor")
                if "constructors" not in points or not constructor:
                    continue
                if season <= 1960 and race["Circuit"]["circuitId"] == "indianapolis":
                    continue

                constructor_id = constructor["constructorId"]
                wins["constructors"][constructor_id] += won
                if season < 1979:
                    # The best car scored for each constructor, even across a page boundary.
                    key = (race_round, constructor_id)
                    team_score = _constructor_race_points(season, position, score)
                    best_constructor_scores[key] = max(
                        team_score, best_constructor_scores.get(key, Decimal(0))
                    )
                else:
                    points["constructors"][constructor_id] += score

    for (_, constructor_id), score in best_constructor_scores.items():
        points["constructors"][constructor_id] += score

    return points, wins


def iter_custom_standings(year, start_round, end_round, categories):
    """Calculate each requested championship from the same race and sprint results."""
    categories = tuple(categories)
    points, wins = _event_totals(year, start_round, end_round, categories)

    for category in categories:
        _, snapshot = fetch_standings(year, category, end_round)
        category_points = points[category]
        if category == "constructors" and (year == "current" or int(year) > 1979):
            # A constructor can register race results without receiving championship points.
            for constructor_id, entry in snapshot.items():
                if entry["points"] == 0:
                    category_points[constructor_id] = Decimal(0)

        results = [
            {
                **entry,
                "points": category_points[entity_id],
                "wins": wins[category][entity_id],
            }
            for entity_id, entry in snapshot.items()
        ]
        results.sort(key=lambda entry: (-entry["points"], -entry["wins"], entry["name"]))
        yield category, results


def calculate_custom_standings(year, start_round, end_round, category):
    """Calculate points earned in one championship over the chosen rounds."""
    _, results = next(iter_custom_standings(year, start_round, end_round, (category,)))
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
