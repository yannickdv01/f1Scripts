# f1Scripts

Calculate Formula 1 driver and constructor standings for any range of completed rounds in a season.

## Flask app

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app f1standings.web run --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and choose a season, round range, and championship. Leave the end round blank to use the latest completed round. Select **Both** to switch between the two results without recalculating.

The app fetches standings from Jolpica F1. You can also launch it with `python f1standingsui.py`. Use `--port 8001` if port 8000 is in use.

## Command line

```sh
python3 f1standingsscript.py 2025 10 --end 18 --type both
```

## Tests

With the project's dependencies installed, run the suite locally.

```sh
python -m unittest discover -s tests -v
```

The tests use sample Jolpica responses. GitHub Actions runs the suite on pull requests and pushes to `main`.

## Project layout

```text
f1standings/
  calculator.py  Jolpica F1 requests, round validation, and ranking
  cli.py         Command-line arguments and terminal output
  web.py         Flask app and standings API
  templates/     Jinja page
  static/        Browser JavaScript, styles, and artwork
tests/               Calculator and Flask tests
f1standingsscript.py  Command-line entry point
f1standingsui.py      Local Flask entry point
requirements.txt      Flask dependency
```
