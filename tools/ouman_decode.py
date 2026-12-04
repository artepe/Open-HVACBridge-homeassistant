#!/usr/bin/env python3
"""Offline Ouflex alarm/weekly schedule decoding (YM0105 pp. 13, 15).
No networking, no commands sent to controllers.
"""
import argparse
import json

def u16(value):
    if type(value) is not int or not 0 <= value <= 65535:
        raise ValueError("Expected unsigned 16-bit word")
    return value

def decode_alarm(value):
    word = u16(value)
    return {
        "raw": word, "active": bool(word & 1),
        "unacknowledged": bool(word & 2),
        "priority_raw": (word >> 2) & 7,
        "group_bits_raw": (word >> 5) & 7,
        "upper_bits_raw": word >> 8,
    }

def decode_weekly(words):
    """Exactly 120 words from a confirmed weekly block, no inferred state enums."""
    if len(words) != 120:
        raise ValueError("Expected 30 x 4 words")
    result = []
    for i in range(0, 120, 4):
        mask, hour, minute, value = map(u16, words[i:i+4])
        if mask == 0:
            continue
        if mask > 127 or hour > 23 or minute > 59:
            raise ValueError(f"Invalid weekly entry {i // 4 + 1}")
        result.append({"slot": i // 4 + 1, "days": [
            day for bit, day in enumerate(("Mon","Tue","Wed","Thu","Fri","Sat","Sun"))
            if mask & (1 << bit)], "hour": hour, "minute": minute, "state_raw": value})
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    alarm = sub.add_parser("alarm")
    alarm.add_argument("word", type=lambda x: int(x, 0))
    week = sub.add_parser("weekly")
    week.add_argument("json_file", help="JSON array of 120 unsigned register words")
    args = parser.parse_args()
    if args.mode == "alarm":
        data = decode_alarm(args.word)
    else:
        with open(args.json_file, encoding="utf-8") as handle:
            data = decode_weekly(json.load(handle))
    print(json.dumps(data, indent=2))

if __name__ == "__main__":
    main()
