"""Launch the local Flask standings app."""

from f1standings.web import app, main

__all__ = ["app", "main"]


if __name__ == "__main__":
    main()
