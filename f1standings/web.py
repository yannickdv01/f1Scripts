"""Flask app for the custom F1 championship calculator."""

import argparse
from http import HTTPStatus
from http.client import HTTPException

from flask import Flask, render_template, request

from .calculator import (
    CATEGORIES,
    CHAMPIONSHIP_CHOICES,
    InvalidStandingsSelection,
    StandingsUnavailable,
    calculate_standings_window,
    rank_standings,
    resolve_end_round,
)

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


def standings_response(data, status=HTTPStatus.OK):
    return data, status, {"Cache-Control": "no-store"}


@app.get("/api/standings")
def get_standings():
    try:
        year = int(request.args.get("year", ""))
        start_round = int(request.args.get("start", ""))
        end = request.args.get("end", "")
        end_round = int(end) if end else None
    except ValueError:
        return standings_response({
            "error": "Enter a season and round numbers as whole numbers."
        }, HTTPStatus.BAD_REQUEST)

    championship = request.args.get("type", "drivers")
    if championship not in CHAMPIONSHIP_CHOICES:
        return standings_response({
            "error": "Choose Drivers, Constructors, or Both."
        }, HTTPStatus.BAD_REQUEST)

    try:
        end_round = resolve_end_round(year, start_round, end_round, championship)
        categories = CATEGORIES if championship == "both" else (championship,)
        standings = {}

        start_race_name, championships = calculate_standings_window(
            year, start_round, end_round, categories
        )
        for category, results in championships:
            standings[category] = [
                {**entry, "rank": rank, "points": f"{entry['points']:g}"}
                for rank, entry in rank_standings(results)
            ]
    except InvalidStandingsSelection as error:
        return standings_response({"error": str(error)}, HTTPStatus.BAD_REQUEST)
    except StandingsUnavailable as error:
        return standings_response({"error": str(error)}, HTTPStatus.NOT_FOUND)
    except (OSError, HTTPException, ValueError, KeyError, TypeError, ArithmeticError):
        return standings_response({
            "error": "Could not load standings from Jolpica F1. Try again in a moment."
        }, HTTPStatus.BAD_GATEWAY)

    return standings_response({
        "year": year,
        "start_round": start_round,
        "start_race_name": start_race_name,
        "end_round": end_round,
        "standings": standings,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="Local port (default: 8000)")
    args = parser.parse_args()

    app.run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
