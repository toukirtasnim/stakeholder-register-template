"""Allow running the validator as: python3 -m stakeholder_register <csv>"""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
