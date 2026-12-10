"""Run the custom F1 standings calculator from the terminal."""

from f1standings.calculator import (
    BASE_URL,
    CATEGORIES,
    CHAMPIONSHIP_CHOICES,
    InvalidStandingsSelection,
    StandingsUnavailable,
    calculate_custom_standings,
    fetch_standings,
    rank_standings,
    resolve_end_round,
)
from f1standings.cli import main, print_standings

__all__ = [
    "BASE_URL",
    "CATEGORIES",
    "CHAMPIONSHIP_CHOICES",
    "InvalidStandingsSelection",
    "StandingsUnavailable",
    "calculate_custom_standings",
    "fetch_standings",
    "main",
    "print_standings",
    "rank_standings",
    "resolve_end_round",
]


if __name__ == "__main__":
    main()
