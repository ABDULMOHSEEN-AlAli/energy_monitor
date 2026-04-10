"""Hardware/system data readers for Raspberry Pi 5 energy monitor."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

import psutil

from config import (
    BIT_IS_SET,
    CPU_FREQ_SYSFS_PATH,
    CPU_PERCENT_FALLBACK,
    CPU_PERCENT_INTERVAL_SECONDS,
    CPU_TEMP_SYSFS_PATH,
    ESTIMATED_CPU_MARKER,
    FREQ_FALLBACK_MHZ,
    HZ_PER_MHZ,
    INDEX_ONE,
    KHZ_PER_MHZ,
    TEMP_FALLBACK_C,
    THROTTLE_ANY_EVENT_BITS,
    THROTTLE_CURRENT_BITS,
    THROTTLED_FALLBACK_MASK,
    VCGENCMD_BIN,
    VCGENCMD_MEASURE_CLOCK_ARGS,
    VCGENCMD_MEASURE_TEMP_ARGS,
    VCGENCMD_THROTTLED_ARGS,
)


@dataclass
class SensorSnapshot:
    """Container for one monitoring cycle's raw readings."""

    cpu_percent: float
    cpu_percent_estimated: bool
    freq_mhz: float
    temp_c: Optional[float]
    throttled_mask: int
    throttle_active: bool


class SensorReader:
    """Reads CPU%, frequency, temperature, and throttle status safely."""

    def __init__(self) -> None:
        self._last_cpu_percent: Optional[float] = None
        self._last_freq_mhz: Optional[float] = None
        self._last_temp_c: Optional[float] = None
        self._last_throttled_mask: Optional[int] = None

        self.vcgencmd_available = shutil.which(VCGENCMD_BIN) is not None
        if not self.vcgencmd_available:
            print(
                "WARNING: vcgencmd is not available. "
                "Throttle and vcgencmd fallback reads will be unavailable."
            )

    def read_snapshot(self) -> SensorSnapshot:
        """Read one complete set of sensor values with fallback safety."""

        cpu_percent, cpu_percent_estimated = self._read_cpu_percent()
        freq_mhz = self._read_frequency_mhz()
        temp_c = self._read_temperature_c()
        throttled_mask = self._read_throttled_mask()

        throttle_active = False
        if throttled_mask >= 0:
            throttle_active = any(
                ((throttled_mask >> bit_index) & BIT_IS_SET) == BIT_IS_SET
                for bit_index in THROTTLE_CURRENT_BITS
            )

        return SensorSnapshot(
            cpu_percent=cpu_percent,
            cpu_percent_estimated=cpu_percent_estimated,
            freq_mhz=freq_mhz,
            temp_c=temp_c,
            throttled_mask=throttled_mask,
            throttle_active=throttle_active,
        )

    def _read_cpu_percent(self) -> tuple[float, bool]:
        """Read CPU usage using psutil; fall back to last known value on failure."""

        try:
            value = float(psutil.cpu_percent(interval=CPU_PERCENT_INTERVAL_SECONDS))
            self._last_cpu_percent = value
            return value, False
        except Exception as exc:
            print(f"WARNING: CPU percent read failed: {exc}")
            if self._last_cpu_percent is not None:
                return self._last_cpu_percent, True
            return CPU_PERCENT_FALLBACK, True

    def _read_frequency_mhz(self) -> float:
        """Read CPU frequency in MHz, preferring sysfs over subprocess."""

        try:
            with open(CPU_FREQ_SYSFS_PATH, "r", encoding="utf-8") as handle:
                raw_khz = handle.read().strip()
            value = float(raw_khz) / KHZ_PER_MHZ
            self._last_freq_mhz = value
            return value
        except Exception as exc:
            print(f"WARNING: CPU frequency sysfs read failed: {exc}")

        if self.vcgencmd_available:
            try:
                result = subprocess.run(
                    [VCGENCMD_BIN, *VCGENCMD_MEASURE_CLOCK_ARGS],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                output = result.stdout.strip()
                hz_text = output.split("=", maxsplit=INDEX_ONE)[INDEX_ONE]
                value = float(hz_text) / HZ_PER_MHZ
                self._last_freq_mhz = value
                return value
            except Exception as exc:
                print(f"WARNING: CPU frequency vcgencmd read failed: {exc}")

        if self._last_freq_mhz is not None:
            return self._last_freq_mhz
        return FREQ_FALLBACK_MHZ

    def _read_temperature_c(self) -> Optional[float]:
        """Read CPU temperature in Celsius, preferring sysfs over subprocess."""

        try:
            with open(CPU_TEMP_SYSFS_PATH, "r", encoding="utf-8") as handle:
                raw_milli = handle.read().strip()
            value = float(raw_milli) / KHZ_PER_MHZ
            self._last_temp_c = value
            return value
        except Exception as exc:
            print(f"WARNING: Temperature sysfs read failed: {exc}")

        if self.vcgencmd_available:
            try:
                result = subprocess.run(
                    [VCGENCMD_BIN, *VCGENCMD_MEASURE_TEMP_ARGS],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                output = result.stdout.strip()
                value_text = output.split("=", maxsplit=INDEX_ONE)[INDEX_ONE].replace("'C", "")
                value = float(value_text)
                self._last_temp_c = value
                return value
            except Exception as exc:
                print(f"WARNING: Temperature vcgencmd read failed: {exc}")

        if self._last_temp_c is not None:
            return self._last_temp_c
        return TEMP_FALLBACK_C

    def _read_throttled_mask(self) -> int:
        """Read vcgencmd throttled bitmask; return fallback on failure."""

        if not self.vcgencmd_available:
            if self._last_throttled_mask is not None:
                return self._last_throttled_mask
            return THROTTLED_FALLBACK_MASK

        try:
            result = subprocess.run(
                [VCGENCMD_BIN, *VCGENCMD_THROTTLED_ARGS],
                check=True,
                capture_output=True,
                text=True,
            )
            output = result.stdout.strip()
            mask_text = output.split("=", maxsplit=INDEX_ONE)[INDEX_ONE]
            value = int(mask_text, 16)
            self._last_throttled_mask = value
            return value
        except Exception as exc:
            print(f"WARNING: Throttle status read failed: {exc}")
            if self._last_throttled_mask is not None:
                return self._last_throttled_mask
            return THROTTLED_FALLBACK_MASK

    @staticmethod
    def has_any_throttle_history(throttled_mask: int) -> bool:
        """Return True when any documented throttle/undervoltage bit is set."""

        if throttled_mask < 0:
            return False
        return any(((throttled_mask >> bit_index) & BIT_IS_SET) == BIT_IS_SET for bit_index in THROTTLE_ANY_EVENT_BITS)


def cpu_estimate_marker(estimated: bool) -> str:
    """Return the required marker text when CPU% came from fallback data."""

    return ESTIMATED_CPU_MARKER if estimated else ""
