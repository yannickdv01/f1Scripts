import json
import unittest
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from f1standings import calculator
from f1standings.web import app


DRIVER = {"driverId": "example", "givenName": "Example", "familyName": "Driver"}
TEAM = {"constructorId": "example_team", "name": "Example Team"}


def api_page(table, group_key, groups, total):
    payload = {"MRData": {"total": str(total), table: {group_key: groups}}}
    return BytesIO(json.dumps(payload).encode("utf-8"))


def standings_page(round_number, entries_key, entries, total=None):
    return api_page(
        "StandingsTable",
        "StandingsLists",
        [{"round": str(round_number), entries_key: entries}],
        len(entries) if total is None else total,
    )


def driver_standing(driver=DRIVER, points="0"):
    return {"Driver": driver, "Constructors": [TEAM], "points": points, "wins": "0"}


def constructor_snapshot(round_number, points, constructor=TEAM):
    return standings_page(round_number, "ConstructorStandings", [
        {"Constructor": constructor, "points": points, "wins": "0"},
    ])


def race_result(points, position, driver=DRIVER, constructor=TEAM):
    return {
        "Driver": driver,
        "Constructor": constructor,
        "points": str(points),
        "position": str(position),
    }


def race(round_number, name, results, season=2025, entries_key="Results"):
    return {
        "season": str(season),
        "round": str(round_number),
        "raceName": name,
        entries_key: results,
    }


class FetchStandingsTests(unittest.TestCase):
    def test_fetches_all_pages_using_the_number_of_entries_read(self):
        drivers = [{**DRIVER, "driverId": str(index)} for index in range(5)]
        entries = [driver_standing(driver, "12.5") for driver in drivers]
        responses = [
            standings_page(10, "DriverStandings", entries[:2], total=5),
            standings_page(10, "DriverStandings", entries[2:3], total=5),
            standings_page(10, "DriverStandings", entries[3:], total=5),
        ]

        with patch.object(calculator, "urlopen", side_effect=responses) as open_url:
            round_number, standings = calculator.fetch_standings(2025, round_number=10)

        base = f"{calculator.BASE_URL}/2025/10/driverstandings.json?limit=100"
        self.assertEqual(open_url.call_count, 3)
        self.assertEqual([call.args[0] for call in open_url.call_args_list], [
            base, f"{base}&offset=2", f"{base}&offset=3",
        ])
        self.assertEqual(round_number, 10)
        self.assertEqual(list(standings), ["0", "1", "2", "3", "4"])
        self.assertEqual(standings["4"]["points"], Decimal("12.5"))

    def test_rejects_incomplete_standings_at_the_page_limit(self):
        second_driver = {**DRIVER, "driverId": "teammate"}
        responses = [
            standings_page(10, "DriverStandings", [driver_standing()], total=3),
            standings_page(10, "DriverStandings", [driver_standing(second_driver)], total=3),
        ]

        with patch.object(calculator, "MAX_PAGES_PER_LOOKUP", 2):
            with patch.object(calculator, "urlopen", side_effect=responses) as open_url:
                with self.assertRaisesRegex(ValueError, "lookup exceeded 2 pages"):
                    calculator.fetch_standings(2025, round_number=10)

        self.assertEqual(open_url.call_count, 2)


class ScoringTests(unittest.TestCase):
    def test_racing_point_deduction_only_counts_in_styria(self):
        racing_point = {"constructorId": "racing_point", "name": "Racing Point"}
        cases = (
            (1, "Austrian Grand Prix", 8, None, "0", 8),
            (2, "Styrian Grand Prix", 14, "0", "7", -1),
            (3, "Hungarian Grand Prix", 18, "7", "25", 18),
        )
        for round_number, name, points, prior, final, expected in cases:
            with self.subTest(round_number=round_number):
                results = [race_result(points, 6, constructor=racing_point)]
                responses = [
                    api_page("RaceTable", "Races", [race(round_number, name, results, 2020)], 1),
                    constructor_snapshot(round_number, final, racing_point),
                ]
                if prior is not None:
                    responses.append(constructor_snapshot(round_number - 1, prior, racing_point))

                with patch.object(calculator, "urlopen", side_effect=responses):
                    [team] = calculator.calculate_custom_standings(
                        2020, round_number, round_number, "constructors"
                    )

                self.assertEqual(team["points"], Decimal(expected))

    def test_dropped_score_season_counts_only_the_best_car(self):
        second_driver = {**DRIVER, "driverId": "teammate"}
        results = [race_result(9, 1), race_result(6, 2, second_driver)]
        responses = [
            api_page("RaceTable", "Races", [race(1, "Argentine Grand Prix", results, 1978)], 2),
            constructor_snapshot(1, "0"),
        ]

        with patch.object(calculator, "urlopen", side_effect=responses):
            [team] = calculator.calculate_custom_standings(1978, 1, 1, "constructors")

        self.assertEqual(team["points"], Decimal(9))
        self.assertEqual(team["wins"], 1)

    def test_equal_points_and_wins_share_a_rank(self):
        results = [
            {"points": Decimal(25), "wins": 2},
            {"points": Decimal(25), "wins": 1},
            {"points": Decimal(25), "wins": 1},
            {"points": Decimal(18), "wins": 0},
        ]

        self.assertEqual([rank for rank, _ in calculator.rank_standings(results)], [1, 2, 2, 4])


class StandingsWebTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_form_explains_start_round_inclusion(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Results include the start round.", response.get_data(as_text=True))

    def test_api_identifies_the_first_race_and_counts_its_race_and_sprint(self):
        races = [
            race(1, "Australian Grand Prix", [race_result(25, 1)]),
            race(2, "Chinese Grand Prix", [race_result(18, 2)]),
            race(3, "Japanese Grand Prix", [race_result(25, 1)]),
        ]
        sprint = race(2, "Chinese Grand Prix", [race_result(7, 2)], entries_key="SprintResults")
        driver_at_end = driver_standing(points="75")
        responses = {
            "driverstandings.json": standings_page(3, "DriverStandings", [driver_at_end]),
            "results.json": api_page("RaceTable", "Races", races, 3),
            "sprint.json": api_page("RaceTable", "Races", [sprint], 1),
            "3/driverstandings.json": standings_page(3, "DriverStandings", [driver_at_end]),
            "3/constructorstandings.json": constructor_snapshot(3, "70"),
            "1/constructorstandings.json": constructor_snapshot(1, "25"),
        }

        def open_response(url, timeout):
            path = url.removeprefix(f"{calculator.BASE_URL}/2025/").split("?", 1)[0]
            return responses.pop(path)

        with patch.object(calculator, "urlopen", side_effect=open_response):
            response = self.client.get("/api/standings?year=2025&start=2&type=both")

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["start_round"], 2)
        self.assertEqual(data["start_race_name"], "Chinese Grand Prix")
        self.assertEqual(data["end_round"], 3)
        self.assertEqual(data["standings"]["drivers"][0]["points"], "50")
        self.assertEqual(data["standings"]["drivers"][0]["wins"], 1)
        self.assertEqual(data["standings"]["constructors"][0]["points"], "45")
        self.assertEqual(responses, {})

    def test_api_rejects_a_reversed_range_before_fetching_data(self):
        with patch.object(calculator, "urlopen") as open_url:
            response = self.client.get("/api/standings?year=2025&start=10&end=9")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "End round must be at least the start round.")
        open_url.assert_not_called()
