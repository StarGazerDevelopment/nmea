# nmea

Zero-dependency **NMEA 0183 sentence parser** (Python 3.8+ stdlib only):
parse GPS/GLONASS/BeiDou sentences (GGA, RMC, GSA, GSV, VTG, GLL), validate
checksums, convert to decimal degrees, and emit structured dicts. Includes a
CLI that reads from file or stdin and outputs JSON.

## Usage

```bash
python -m nmea parse '$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47'
python -m nmea parse-file track.nmea --json
cat log.nmea | python -m nmea parse-stdin --json
```

```python
from nmea import parse_sentence, parse_stream

fix = parse_sentence("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47")
print(fix["latitude"], fix["longitude"])   # 48.1173, 11.516666...
```

## Supported sentences

- `GGA` — fix data (lat/lon, quality, satellites, HDOP, altitude).
- `RMC` — recommended minimum (lat/lon, speed, course, date, status).
- `GLL` — geographic position (lat/lon, status).
- `VTG` — track and speed over ground.
- `GSA` — DOP and active satellites.
- `GSV` — satellites in view (returns list of satellite dicts).
- `ZDA` — date and time.

Unknown sentence types are returned with `type="unknown"` and the raw fields.

## Honest scope

- No differential correction, no RTK, no multi-constellation fusion.
- Checksum validation is optional (`validate=True`); sentences without a
  checksum are accepted.
- Coordinate conversion assumes degrees-minutes (DDMM.MMMM) format.
- No sentence multiplexing or proprietary sentence support.

## Tests

```bash
python -m unittest discover -s tests -v
```

Tests cover GGA/RMC/GLL/VTG/GSA/GSV/ZDA parsing, checksum validation,
coordinate conversion, invalid sentences, and the CLI.

## License

MIT
