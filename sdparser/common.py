#! /usr/bin/env python

"""
common functions
"""

import math
import re
from datetime import datetime, timezone

# Regexes for parsing dockserver log filenames
# Older format: glider_YYYYmmddTHHMMSS.log or glider_cxn_YYYYmmddTHHMMSS.log
CXN_REGEXP = re.compile(r"_([a-z]+)?_?(\d{8}T\d{6})\.log$")
# Newer format: glider_YYYYmmddTHHMMSS_cxn_....log
CXN_REGEXP_NEW = re.compile(r"_(\d{8}T\d{6})_([a-z]+)_.*\.log$")


def check_timestamp(ts_str):
    """Check if timestamp string is between the year 2000 and the current year, return datetime object or None."""
    try:
        dt = datetime.strptime(ts_str, "%a %b %d %H:%M:%S %Y").replace(tzinfo=timezone.utc)
        if dt.year < 2000 or dt.year > datetime.now(timezone.utc).year:
            return None
        return dt
    except ValueError:
        return None
        

def nmea_to_decimal_degrees(coord_str):
    """
    Convert Slocum NMEA-style DDMM.MMMM coordinate strings to decimal degrees.
    Example: '4101.533' = 41.02555, '-7103.642' = -71.0607
    Returns None for invalid values like 69696969.000.
    """
    try:
        val = float(coord_str)
    except (ValueError, TypeError):
        return None

    if math.isnan(val) or math.isinf(val) or abs(val) >= 69696969.0:
        return None

    sign = -1.0 if val < 0 else 1.0
    abs_val = abs(val)
    degrees = int(abs_val // 100)
    minutes = abs_val - (degrees * 100)
    return round(sign * (degrees + (minutes / 60.0)), 7)
    
    
def parse_secs_ago(secs_str):
    """Parse 'secs ago' float string, returning None for 1e+308 values"""
    try:
        val = float(secs_str)
        if math.isinf(val) or math.isnan(val) or val >= 1e300:
            return None
        return val
    except (ValueError, TypeError):
        return None


def parse_connection_type(log_name):
    """Extract connection type and filename timestamp from the log filename."""
    cxn_type = None
    timestamp = None

    m = CXN_REGEXP.search(log_name)
    if m:
        cxn_type, timestamp = m.group(1), m.group(2)

    if not cxn_type:
        m_new = CXN_REGEXP_NEW.search(log_name)
        if m_new:
            timestamp, cxn_type = m_new.group(1), m_new.group(2)

    if not cxn_type:
        cxn_type = "unknown"

    return cxn_type, timestamp