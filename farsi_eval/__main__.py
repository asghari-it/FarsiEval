"""Allow ``python -m farsi_eval`` as an alias for the ``farsi-eval`` CLI."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
