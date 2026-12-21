"""Allow ``python -m goftarnegar`` to launch the app."""
from goftarnegar.main import main

if __name__ == "__main__":
    raise SystemExit(main())
