"""Entry point for ``python -m nmea``."""
import sys

from .nmea import main

if __name__ == "__main__":
    sys.exit(main() or 0)
