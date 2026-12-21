"""Zero-dependency NMEA 0183 sentence parser (stdlib only)."""
from .nmea import (  # noqa: F401
    NmeaError,
    parse_sentence,
    parse_stream,
)

__version__ = "1.0.0"
