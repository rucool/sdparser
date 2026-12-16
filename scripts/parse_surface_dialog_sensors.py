#!/usr/bin/env python3
"""
Parse slocum glider dockserver surface dialog log files and return
parsed sensor metadata and records as a dictionary.

Translated on 12/14/2026 from original perl script written by J. Kerfoot
Last modified: 12/15/2026
"""

import argparse
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import sdparser.common as cf


SENSOR_LINE_RE = re.compile(
    r"^\s*sensor:([^(]+)\(([^)]+)\)=([-\d.e+]+)\s+"
    r"(?:(?:<dockserver\b[^>]*>[\s\S]*?</dockserver>\s*)*)"
    r"([-\d.e+]+)\s+secs ago",
    re.MULTILINE,
)


def parse_paragraph_sensors(filepath):
    """
    Parse dialog paragraphs and extract sensor readings from a slocum glider surface dialog file.
    Returns a list of paragraph dictionaries, each containing 'glider', 'timestamp',
    'timestamp_epoch', 'mission_time', and a list of 'sensors' dicts.
    """
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    raw_blocks = re.split(r"(?=^Vehicle Name:\s*)", content, flags=re.MULTILINE)
    paragraphs = []

    for block in raw_blocks:
        if "Vehicle Name:" not in block:
            continue

        glider = None
        m = re.search(r"^Vehicle Name:\s*(\S+)", block, re.MULTILINE)
        if m:
            glider = m.group(1)

        timestamp_str = None
        timestamp_epoch = None
        mission_time = None
        m = re.search(
            r"^Curr Time:\s*([A-Za-z]{3}\s+[A-Za-z]{3}\s+\d+\s+\d{2}:\d{2}:\d{2}\s+\d{4})\s+MT:\s*(\d+)",
            block,
            re.MULTILINE,
        )
        if m:
            mission_time = int(m.group(2))
            ts = cf.check_timestamp(m.group(1))
            if ts is not None:
                timestamp_str = m.group(1)
                timestamp_epoch = int(ts.timestamp())

        sensors = []
        for sm in SENSOR_LINE_RE.finditer(block):
            s_name = sm.group(1).strip()
            s_units = sm.group(2).strip()
            raw_val = sm.group(3)
            raw_secs = sm.group(4)

            try:
                s_val = float(raw_val)
                if math.isnan(s_val) or math.isinf(s_val):
                    s_val = None
            except (ValueError, TypeError):
                s_val = None

            s_secs = cf.parse_secs_ago(raw_secs)
            s_ts_epoch = None
            s_ts_utc = None
            if (
                s_secs is not None
                and timestamp_epoch is not None
                and not math.isnan(s_secs)
                and not math.isinf(s_secs)
            ):
                s_ts_epoch = round(timestamp_epoch - s_secs, 3)
                s_ts_utc = datetime.fromtimestamp(
                    s_ts_epoch, tz=timezone.utc
                ).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + "Z"

            sensors.append(
                {
                    "sensor_name": s_name,
                    "sensor_units": s_units,
                    "sensor_value": s_val,
                    "sensor_secs_ago": s_secs,
                    "sensor_timestamp_epoch": s_ts_epoch,
                    "sensor_timestamp_utc": s_ts_utc,
                }
            )

        paragraphs.append(
            {
                "glider": glider,
                "timestamp": timestamp_str,
                "timestamp_epoch": timestamp_epoch,
                "mission_time": mission_time,
                "sensors": sensors,
            }
        )

    return paragraphs


def main(args):
    log_files = args.log_files
    if log_files:
            in_files = [f for f in log_files if os.path.isfile(f)]

    if not in_files:
        print("No valid files specified")
        sys.exit(1)

    t0 = time.time()
    sensor_meta = {}
    results = {
        "logs": {},
        "sensor_metadata": sensor_meta,
        "summary": {
            "files_processed": 0,
            "total_paragraphs": 0,
            "total_sensor_reports": 0,
            "unique_sensors": 0,
            "execution_time_seconds": 0.0,
        },
    }

    for log_path in in_files:
        path_obj = Path(log_path)
        file_name = path_obj.name

        paragraphs = parse_paragraph_sensors(log_path)
        p_num = len(paragraphs)

        if not paragraphs:
            continue

        cxn_type, file_timestamp = cf.parse_connection_type(file_name)
        if cxn_type == "unknown":
            print(f"Warning: could not determine cxn_type for {file_name}, set to 'unknown'")

        file_sensor_count = 0
        parsed_paragraphs = []

        for p in paragraphs:
            p_sensors = p["sensors"]
            file_sensor_count += len(p_sensors)

            for s in p_sensors:
                s_name = s["sensor_name"]
                if s_name not in sensor_meta:
                    sensor_meta[s_name] = {
                        "sensor_name": s_name,
                        "sensor_units": s["sensor_units"],
                    }

            parsed_paragraphs.append(
                {
                    "glider": p["glider"],
                    "timestamp": p["timestamp"],
                    "timestamp_epoch": p["timestamp_epoch"],
                    "mission_time": p["mission_time"],
                    "num_sensors": len(p_sensors),
                    "sensors": p_sensors,
                }
            )

        results["logs"][file_name] = {
            "metadata": {
                "glider": paragraphs[0].get("glider"),
                "dsvr_log_name": file_name,
                "file_timestamp": file_timestamp,
                "filesize_bytes": path_obj.stat().st_size,
                "num_paragraphs": p_num,
                "num_sensor_reports": file_sensor_count,
                "cxn_type": cxn_type,
            },
            "paragraphs": parsed_paragraphs,
        }

        results["summary"]["files_processed"] += 1
        results["summary"]["total_paragraphs"] += p_num
        results["summary"]["total_sensor_reports"] += file_sensor_count

    results["summary"]["unique_sensors"] = len(sensor_meta)
    results["summary"]["execution_time_seconds"] = round(time.time() - t0, 4)

    #print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    arg_parser = argparse.ArgumentParser(description='Parse slocum surface dialog files and return sensor metadata and records as a dictionary/JSON.',
                                            formatter_class=argparse.ArgumentDefaultsHelpFormatter)

    arg_parser.add_argument('log_files',
                            nargs='+',
                            help='File paths to slocum surface dialog files')

    parsed_args = arg_parser.parse_args()
    sys.exit(main(parsed_args))
