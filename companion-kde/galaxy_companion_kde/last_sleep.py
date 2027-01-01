# SPDX-License-Identifier: MIT
"""What the last system sleep took from the battery.  The fuel gauge's driver
in linux-gts9p notes its exact level before and after each sleep."""
from pathlib import Path

GAUGE = Path("/sys/class/power_supply/sm5714-battery/device")
# The gauge counts in steps of 1/256 %: over a short sleep a rate per hour
# would be mostly rounding.
RATE_FROM_HOURS = 1.0


def read(gauge=GAUGE):
    """(hours, percent of the battery used; negative when it was charged), or
    None without a sleep since the start or without that driver."""
    try:
        ms, before, after = (int(word) for word in
                             (gauge / "last_sleep").read_text().split()[:3])
        # The raw level that counts as 100 %, in tenths of a percent.
        full = int((gauge / "capacity_max").read_text())
    except (OSError, ValueError):
        return None
    if ms <= 0 or full <= 0:
        return None
    return ms / 3600000, (before - after) / 256 * 1000 / full


def duration(hours):
    minutes = round(hours * 60)
    if minutes < 1:
        return "Less than a minute"
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def view(sleep):
    """{"value", "note"} as the pages show it."""
    if sleep is None:
        return {"value": "", "note": ""}
    hours, used = sleep
    if used < -0.05:
        note = f"Charged by {-used:.1f} %"
    else:
        used = max(0.0, used)
        note = f"Battery used: {used:.1f} %"
        if hours >= RATE_FROM_HOURS:
            note += f" ({used / hours:.2f} % per hour)"
    return {"value": duration(hours), "note": note}
