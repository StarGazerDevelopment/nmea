"""NMEA 0183 sentence parser."""
from __future__ import annotations

import json
import sys


class NmeaError(ValueError):
    pass


def _checksum(sentence):
    # sentence without leading $ and trailing *XX
    cs = 0
    for ch in sentence:
        cs ^= ord(ch)
    return cs


def _split(sentence):
    sentence = sentence.strip()
    if not sentence:
        raise NmeaError("empty sentence")
    # strip leading $
    if sentence.startswith("$") or sentence.startswith("!"):
        sentence = sentence[1:]
    # checksum
    provided = None
    if "*" in sentence:
        body, csum = sentence.rsplit("*", 1)
        try:
            provided = int(csum, 16)
        except ValueError:
            raise NmeaError(f"bad checksum field: {csum!r}")
    else:
        body = sentence
    computed = _checksum(body)
    fields = body.split(",")
    return fields, provided, computed


def _to_decimal(raw, hemi):
    if raw == "" or hemi == "":
        return None
    try:
        val = float(raw)
    except ValueError:
        raise NmeaError(f"bad coordinate: {raw!r}")
    # DDMM.MMMM
    deg = int(val // 100)
    minutes = val - deg * 100
    dec = deg + minutes / 60.0
    if hemi in ("S", "W"):
        dec = -dec
    return dec


def _safe_float(s):
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _safe_int(s):
    if s == "":
        return None
    try:
        return int(s)
    except ValueError:
        try:
            return int(float(s))
        except ValueError:
            return None


def parse_sentence(sentence, validate=False):
    fields, provided, computed = _split(sentence)
    if not fields or not fields[0]:
        raise NmeaError("missing sentence type")
    talker = fields[0][:2]
    stype = fields[0][2:]
    if validate and provided is not None and provided != computed:
        raise NmeaError(f"checksum mismatch: expected {computed:02X}, got {provided:02X}")
    result = {"raw": sentence.strip(), "talker": talker, "type": stype,
              "checksum_ok": (provided is None or provided == computed)}
    if stype == "GGA":
        # $..GGA,time,lat,N/S,lon,E/W,quality,sats,hdop,alt,M,geoid,M,...
        result.update({
            "time": fields[1] if len(fields) > 1 else "",
            "latitude": _to_decimal(fields[2], fields[3]) if len(fields) > 3 else None,
            "longitude": _to_decimal(fields[4], fields[5]) if len(fields) > 5 else None,
            "fix_quality": _safe_int(fields[6]) if len(fields) > 6 else None,
            "satellites": _safe_int(fields[7]) if len(fields) > 7 else None,
            "hdop": _safe_float(fields[8]) if len(fields) > 8 else None,
            "altitude_m": _safe_float(fields[9]) if len(fields) > 9 else None,
        })
    elif stype == "RMC":
        result.update({
            "time": fields[1] if len(fields) > 1 else "",
            "status": fields[2] if len(fields) > 2 else "",
            "latitude": _to_decimal(fields[3], fields[4]) if len(fields) > 4 else None,
            "longitude": _to_decimal(fields[5], fields[6]) if len(fields) > 6 else None,
            "speed_knots": _safe_float(fields[7]) if len(fields) > 7 else None,
            "course": _safe_float(fields[8]) if len(fields) > 8 else None,
            "date": fields[9] if len(fields) > 9 else "",
        })
    elif stype == "GLL":
        result.update({
            "latitude": _to_decimal(fields[1], fields[2]) if len(fields) > 2 else None,
            "longitude": _to_decimal(fields[3], fields[4]) if len(fields) > 4 else None,
            "time": fields[5] if len(fields) > 5 else "",
            "status": fields[6] if len(fields) > 6 else "",
        })
    elif stype == "VTG":
        result.update({
            "course_true": _safe_float(fields[1]) if len(fields) > 1 else None,
            "course_mag": _safe_float(fields[3]) if len(fields) > 3 else None,
            "speed_knots": _safe_float(fields[5]) if len(fields) > 5 else None,
            "speed_kmh": _safe_float(fields[7]) if len(fields) > 7 else None,
        })
    elif stype == "GSA":
        sats = []
        for f in fields[3:15]:
            if f:
                sats.append(_safe_int(f))
        result.update({
            "mode": fields[1] if len(fields) > 1 else "",
            "fix_type": _safe_int(fields[2]) if len(fields) > 2 else None,
            "satellites": [s for s in sats if s is not None],
            "pdop": _safe_float(fields[15]) if len(fields) > 15 else None,
            "hdop": _safe_float(fields[16]) if len(fields) > 16 else None,
            "vdop": _safe_float(fields[17]) if len(fields) > 17 else None,
        })
    elif stype == "GSV":
        sats = []
        # fields: total msgs, msg num, total sats, then groups of 4
        i = 4
        while i + 3 < len(fields):
            sat = {
                "id": _safe_int(fields[i]),
                "elevation": _safe_int(fields[i + 1]),
                "azimuth": _safe_int(fields[i + 2]),
                "snr": _safe_int(fields[i + 3]),
            }
            if sat["id"] is not None:
                sats.append(sat)
            i += 4
        result.update({
            "total_messages": _safe_int(fields[1]) if len(fields) > 1 else None,
            "message_number": _safe_int(fields[2]) if len(fields) > 2 else None,
            "total_satellites": _safe_int(fields[3]) if len(fields) > 3 else None,
            "satellites": sats,
        })
    elif stype == "ZDA":
        result.update({
            "time": fields[1] if len(fields) > 1 else "",
            "day": _safe_int(fields[2]) if len(fields) > 2 else None,
            "month": _safe_int(fields[3]) if len(fields) > 3 else None,
            "year": _safe_int(fields[4]) if len(fields) > 4 else None,
        })
    else:
        result["fields"] = fields[1:]
    return result


def parse_stream(text, validate=False):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(parse_sentence(line, validate=validate))
        except NmeaError:
            continue
    return out


def build_parser():
    import argparse
    parser = argparse.ArgumentParser(prog="nmea", description="NMEA 0183 parser.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("parse", help="Parse one sentence")
    p.add_argument("sentence")
    p.add_argument("--validate", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("parse-file", help="Parse a file")
    p.add_argument("path")
    p.add_argument("--validate", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("parse-stdin", help="Parse stdin")
    p.add_argument("--validate", action="store_true")
    p.add_argument("--json", action="store_true")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "parse":
            r = parse_sentence(args.sentence, validate=args.validate)
            if args.json:
                print(json.dumps(r, indent=2))
            else:
                print(r)
            return 0
        if args.command in ("parse-file", "parse-stdin"):
            if args.command == "parse-file":
                with open(args.path, "r", encoding="utf-8") as fh:
                    text = fh.read()
            else:
                text = sys.stdin.read()
            results = parse_stream(text, validate=args.validate)
            if args.json:
                print(json.dumps(results, indent=2))
            else:
                for r in results:
                    print(r)
            return 0
    except (NmeaError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
