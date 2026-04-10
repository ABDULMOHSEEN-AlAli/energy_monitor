"""Main entry point for Raspberry Pi 5 energy consumption monitor."""

from __future__ import annotations

import time
from datetime import datetime

from config import (
    ALERT_THRESHOLD_WATTS,
    FIRST_LOOP_SLEEP,
    INTERVAL_MINUTES,
    LOG_FILE,
    MAX_FREQ_MHZ,
    MINUTES_PER_HOUR,
    SECONDS_PER_MINUTE,
    TEMP_WARNING_C,
)
from estimator import estimate_power_base, estimate_power_freq_adjusted
from logger import EnergyLogger
from reader import SensorReader, cpu_estimate_marker


def run_monitor() -> None:
    """Run the single-threaded monitoring loop indefinitely."""

    interval_seconds = INTERVAL_MINUTES * SECONDS_PER_MINUTE
    interval_hours = INTERVAL_MINUTES / MINUTES_PER_HOUR

    reader = SensorReader()
    logger = EnergyLogger(LOG_FILE, INTERVAL_MINUTES)

    while True:
        if FIRST_LOOP_SLEEP:
            time.sleep(interval_seconds)

        now = datetime.now()

        try:
            logger.rollover_if_needed(now)
        except OSError as exc:
            print(f"ERROR: Log rollover write failed: {exc}")
            continue

        snapshot = reader.read_snapshot()

        if snapshot.freq_mhz > 0.0:
            estimated_watts = estimate_power_freq_adjusted(snapshot.cpu_percent, snapshot.freq_mhz)
        else:
            estimated_watts = estimate_power_base(snapshot.cpu_percent)

        wh_this_interval = estimated_watts * interval_hours

        power_alert = estimated_watts > ALERT_THRESHOLD_WATTS
        temp_alert = snapshot.temp_c is not None and snapshot.temp_c > TEMP_WARNING_C
        throttle_alert = snapshot.throttle_active or (
            snapshot.freq_mhz >= 0.0 and snapshot.freq_mhz < float(MAX_FREQ_MHZ)
        )

        try:
            logger.log_reading(
                now=now,
                cpu_percent=snapshot.cpu_percent,
                cpu_estimated_marker=cpu_estimate_marker(snapshot.cpu_percent_estimated),
                freq_mhz=snapshot.freq_mhz,
                temp_c=snapshot.temp_c,
                power_w=estimated_watts,
                wh_this_interval=wh_this_interval,
                power_alert=power_alert,
                temp_alert=temp_alert,
                throttle_alert=throttle_alert,
            )
        except OSError as exc:
            print(f"ERROR: Log write failed, will retry next interval: {exc}")


def main() -> None:
    """CLI entrypoint with graceful stop behavior."""

    try:
        run_monitor()
    except KeyboardInterrupt:
        print("Energy monitor stopped cleanly.")
    except Exception as exc:
        print(f"ERROR: Unhandled monitor exception: {exc}")
        raise


if __name__ == "__main__":
    main()
