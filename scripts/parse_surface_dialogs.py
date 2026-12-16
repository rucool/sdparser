#!/usr/bin/env python3
"""
Parse slocum glider dockserver surface dialog log files and return
structured metadata and paragraph records as a Python dictionary.

Translated on 12/14/2026 from original perl script written by J. Kerfoot
Last modified: 12/14/2026
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
import sdparser.common as cf


def parse_surface_dialog_file(filepath):
    """
    Parse individual surface dialog paragraphs from a slocum glider surface dialog file.
    """
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    # Split content into dialog blocks whenever 'Vehicle Name:' appears
    raw_blocks = re.split(r"(?=^Vehicle Name:\s*)", content, flags=re.MULTILINE)
    paragraphs = []

    for idx, block in enumerate(raw_blocks):
        if "Vehicle Name:" not in block:
            continue

        # Look backward into the preceding block for header lines that appear
        # right before 'Vehicle Name:' (e.g., 'Glider ... at surface.', 'Because:', 'MissionName:')
        prev_block = raw_blocks[idx - 1] if idx > 0 else ""
        header_context = "\n".join(prev_block.splitlines()[-6:]) + "\n" + block

        record = {
            "glider": None,
            "timestamp": None,
            "timestamp_epoch": None,
            "mission_time": None,
            "status": None,
            "status_code": None,
            "surface_reason": None,
            "mission": None,
            "filename": None,
            "the8x3_filename": None,
            "dr_lat": None,
            "dr_lon": None,
            "dr_secs_ago": None,
            "dr_timestamp_epoch": None,
            "gps_lat": None,
            "gps_lon": None,
            "gps_secs_ago": None,
            "gps_timestamp_epoch": None,
            "gps_invalid_lat": None,
            "gps_invalid_lon": None,
            "gps_invalid_secs_ago": None,
            "gps_invalid_timestamp_epoch": None,
            "gps_toofar_lat": None,
            "gps_toofar_lon": None,
            "gps_toofar_secs_ago": None,
            "gps_toofar_timestamp_epoch": None,
            "waypoint_lat": None,
            "waypoint_lon": None,
            "waypoint_range_meters": None,
            "waypoint_bearing_degrees": None,
            "total_errors": None,
            "mission_errors": None,
            "segment_errors": None,
            "total_warnings": None,
            "mission_warnings": None,
            "segment_warnings": None,
            "total_oddities": None,
            "mission_oddities": None,
            "segment_oddities": None,
            "abort_history": {},
            "sensors": {},
        }

        # 1. Vehicle Name
        m = re.search(r"^Vehicle Name:\s*(\S+)", block, re.MULTILINE)
        if m:
            record["glider"] = m.group(1)

        # 2. Curr Time & MT (e.g., Curr Time: Fri Dec 11 18:08:11 2026 MT: 1550733)
        m = re.search(
            r"^Curr Time:\s*([A-Za-z]{3}\s+[A-Za-z]{3}\s+\d+\s+\d{2}:\d{2}:\d{2}\s+\d{4})\s+MT:\s*(\d+)",
            block,
            re.MULTILINE,
        )
        if m:
            ts = cf.check_timestamp(m.group(1))
            if ts is not None:
                record["timestamp"] = m.group(1)
                record["timestamp_epoch"] = int(ts.timestamp())
            record["mission_time"] = int(m.group(2))

        # 3. Surface status, reason, and mission metadata (from header context)
        m = re.search(r"^Glider\s+\S+\s+(at surface\.|aborting.*)", header_context, re.MULTILINE)
        if m:
            record["status"] = m.group(1).strip()

        m = re.search(r"^Because:\s*(.+)$", header_context, re.MULTILINE)
        if m:
            record["surface_reason"] = m.group(1).strip()

        m = re.search(
            r"^MissionName:\s*(\S+)\s+MissionNum:\s*(\S+)\s*\((\S+)\)",
            header_context,
            re.MULTILINE,
        )
        if m:
            record["mission"] = m.group(1)
            record["filename"] = m.group(2)
            record["the8x3_filename"] = m.group(3)

        # 4. Location lines (DR, GPS Location, GPS Invalid, GPS TooFar)
        loc_patterns = {
            "dr": r"^DR\s+Location:\s*([-\d.]+)\s*[NS]\s+([-\d.]+)\s*[EW]\s+measured\s+([-\d.e+]+)\s+secs ago",
            #"gps": r"^GPS Location:\s*([-\d.]+)\s*[NS]\s+([-\d.]+)\s*[EW]\s+measured\s+([-\d.e+]+)\s+secs ago",
            "gps": r"^GPS Location:\s*([-\d.]+)\s*[NS]\s+([-\d.]+)\s*[EW]\s+measured\s+([-\d.e+]+)\s+(?:<dockserver\b[^>]*>[\s\S]*?</dockserver>\s*)?secs ago",
            "gps_invalid": r"^GPS Invalid\s*:\s*([-\d.]+)\s*[NS]\s+([-\d.]+)\s*[EW]\s+measured\s+([-\d.e+]+)\s+secs ago",
            "gps_toofar": r"^GPS TooFar:\s*([-\d.]+)\s*[NS]\s+([-\d.]+)\s*[EW]\s+measured\s+([-\d.e+]+)\s+secs ago",
        }

        for prefix, pattern in loc_patterns.items():
            m = re.search(pattern, block, re.MULTILINE)
            if m:
                lat = cf.nmea_to_decimal_degrees(m.group(1))
                lon = cf.nmea_to_decimal_degrees(m.group(2))
                secs_ago = cf.parse_secs_ago(m.group(3))

                record[f"{prefix}_lat"] = lat
                record[f"{prefix}_lon"] = lon
                record[f"{prefix}_secs_ago"] = secs_ago
                if (
                    lat is not None
                    and secs_ago is not None
                    and record["timestamp_epoch"] is not None
                ):
                    record[f"{prefix}_timestamp_epoch"] = round(
                        record["timestamp_epoch"] - secs_ago, 3
                    )

        # 5. Devices errors / warnings / oddities
        # Example: devices:(t/m/s) errs:   0/   0/   0 warn:  21/   9/   0 odd: 640/ 481/   2
        m = re.search(
            r"devices:\(t/m/s\)\s+errs:\s*(\d+)/\s*(\d+)/\s*(\d+)\s+"
            r"warn:\s*(\d+)/\s*(\d+)/\s*(\d+)\s+"
            r"odd:\s*(\d+)/\s*(\d+)/\s*(\d+)",
            block,
        )
        if m:
            record["total_errors"] = int(m.group(1))
            record["mission_errors"] = int(m.group(2))
            record["segment_errors"] = int(m.group(3))
            record["total_warnings"] = int(m.group(4))
            record["mission_warnings"] = int(m.group(5))
            record["segment_warnings"] = int(m.group(6))
            record["total_oddities"] = int(m.group(7))
            record["mission_oddities"] = int(m.group(8))
            record["segment_oddities"] = int(m.group(9))

        # 6. Sensor lines
        # Example: sensor:c_wpt_lat(lat)=4059.3464                579.418 secs ago
        for sm in re.finditer(
            r"^\s*sensor:([^(]+)\(([^)]+)\)=([-\d.e+]+)\s+([-\d.e+]+)\s+secs ago",
            block,
            re.MULTILINE,
        ):
            s_name = sm.group(1).strip()
            s_units = sm.group(2).strip()
            s_val = float(sm.group(3))
            s_secs = cf.parse_secs_ago(sm.group(4))

            record["sensors"][s_name] = {
                "value": s_val,
                "units": s_units,
                "secs_ago": s_secs,
            }

            if s_name == "c_wpt_lat":
                record["waypoint_lat"] = cf.nmea_to_decimal_degrees(sm.group(3))
            elif s_name == "c_wpt_lon":
                record["waypoint_lon"] = cf.nmea_to_decimal_degrees(sm.group(3))

        # 7. Abort history lines
        for am in re.finditer(r"^ABORT HISTORY:\s*([^:]+):\s*(.+)$", block, re.MULTILINE):
            key = am.group(1).strip().lower().replace(" ", "_")
            record["abort_history"][key] = am.group(2).strip()

        paragraphs.append(record)

    return paragraphs


def main(args):
    log_files = args.log_files

    if log_files:
        in_files = [f for f in log_files if os.path.isfile(f)]

    if not in_files:
        print("No valid files specified")
        sys.exit(1)

    t0 = time.time()
    results = dict({
        "logs": {},
        "summary": {
            "files_processed": 0,
            "total_paragraphs": 0,
            "execution_time_seconds": 0.0,
        },
    })

    for log_path in in_files:
        path_obj = Path(log_path)
        file_name = path_obj.name

        paragraphs = parse_surface_dialog_file(log_path)
        p_num = len(paragraphs)

        if not paragraphs:
            continue

        cxn_type, file_timestamp = cf.parse_connection_type(file_name)
        if cxn_type == "unknown":
            print(f"Warning: could not determine cxn_type for {file_name}, set to 'unknown'")

        glider_name = paragraphs[0].get("glider")
        f_size = path_obj.stat().st_size

        metadata = {
            "glider": glider_name,
            "dsvr_log_name": file_name,
            "file_timestamp": file_timestamp,
            "log_start_date_epoch": paragraphs[0].get("timestamp_epoch"),
            "log_end_date_epoch": paragraphs[-1].get("timestamp_epoch"),
            "filesize_bytes": f_size,
            "num_paragraphs": p_num,
            "cxn_type": cxn_type,
        }

        results["logs"][file_name] = {
            "metadata": metadata,
            "paragraphs": paragraphs,
        }

        results["summary"]["files_processed"] += 1
        results["summary"]["total_paragraphs"] += p_num

    results["summary"]["execution_time_seconds"] = round(time.time() - t0, 4)

    #print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    arg_parser = argparse.ArgumentParser(description='Parse slocum surface dialog files and return data as a dictionary/JSON.',
                                            formatter_class=argparse.ArgumentDefaultsHelpFormatter)

    arg_parser.add_argument('log_files',
                            nargs='+',
                            help='File paths to slocum surface dialog files')

    parsed_args = arg_parser.parse_args()
    sys.exit(main(parsed_args))
