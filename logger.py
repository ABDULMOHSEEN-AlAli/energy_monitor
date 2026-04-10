"""Append-only logging and summary generation for energy monitor."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from config import (
    AVG_POWER_FORMAT_SPEC,
    AVG_TEMP_FORMAT_SPEC,
    BIT_IS_SET,
    BLOCK_FOOTER,
    CPU_FIELD_TEMPLATE,
    CUMULATIVE_KWH_FORMAT_SPEC,
    CUMULATIVE_TITLE,
    CUMULATIVE_WH_FORMAT_SPEC,
    DAILY_AVERAGE_FORMAT_SPEC,
    DAILY_SUMMARY_TITLE_TEMPLATE,
    DATE_FORMAT,
    DATE_SEPARATOR_REGEX,
    DATETIME_FORMAT,
    DAY_ENERGY_FORMAT_SPEC,
    DAY_ENERGY_KWH_FORMAT_SPEC,
    DAY_SEPARATOR_TEMPLATE,
    FREQ_FIELD_TEMPLATE,
    HEADER_LINE,
    HEADER_MODEL,
    HEADER_STARTED_TEMPLATE,
    HEADER_TITLE,
    INDEX_ONE,
    LOGGING_STARTED_REGEX,
    MAX_TEMP_FORMAT_SPEC,
    MINUTES_PER_DAY,
    ONE_DAY_COUNT,
    PEAK_POWER_FORMAT_SPEC,
    POWER_FIELD_TEMPLATE,
    POWER_FLAG,
    POWER_FORMAT_SPEC,
    SECONDS_PER_HOUR,
    TEMP_FIELD_TEMPLATE,
    TEMP_FLAG,
    TEMP_UNAVAILABLE_DISPLAY,
    TIME_FORMAT,
    TIME_HHMM_FORMAT,
    TOTAL_FIELD_TEMPLATE,
    TOTAL_FORMAT_SPEC,
    TOTAL_VALUE_REGEX,
    THROTTLE_FLAG,
)


@dataclass
class DayStats:
    """Constant-memory daily aggregation for summary output."""

    day: date
    sample_count: int
    power_sum: float
    day_energy_wh: float
    peak_power_w: float
    peak_time_hhmm: str
    temp_sum: float
    temp_count: int
    max_temp_c: Optional[float]
    power_alerts: int
    throttle_events: int


class EnergyLogger:
    """Handles file initialization, aligned line writing, and day summaries."""

    def __init__(self, log_file: str, interval_minutes: int) -> None:
        self.log_file = log_file
        self.interval_minutes = interval_minutes
        self._total_regex = re.compile(TOTAL_VALUE_REGEX)
        self._logging_started_regex = re.compile(LOGGING_STARTED_REGEX)
        self._day_separator_regex = re.compile(DATE_SEPARATOR_REGEX)

        self.log_exists = os.path.exists(self.log_file)
        self.logging_started_at, self.cumulative_wh, last_day_in_file = self._load_recovery_state()
        self.current_day = datetime.now().date()
        self.day_stats = self._new_day_stats(self.current_day)

        if not self.log_exists:
            self._write_header_block(self.logging_started_at)
            self._append_lines([DAY_SEPARATOR_TEMPLATE.format(date=self.current_day.isoformat())])
        elif last_day_in_file != self.current_day:
            self._append_lines([DAY_SEPARATOR_TEMPLATE.format(date=self.current_day.isoformat())])

    def _new_day_stats(self, day_value: date) -> DayStats:
        return DayStats(
            day=day_value,
            sample_count=0,
            power_sum=0.0,
            day_energy_wh=0.0,
            peak_power_w=0.0,
            peak_time_hhmm="--:--",
            temp_sum=0.0,
            temp_count=0,
            max_temp_c=None,
            power_alerts=0,
            throttle_events=0,
        )

    def _append_lines(self, lines: list[str]) -> None:
        os.makedirs(os.path.dirname(self.log_file) or ".", exist_ok=True)
        with open(self.log_file, "a", encoding="utf-8") as handle:
            for line in lines:
                handle.write(f"{line}\n")

    def _load_recovery_state(self) -> tuple[datetime, float, Optional[date]]:
        if not os.path.exists(self.log_file):
            return datetime.now(), 0.0, None

        try:
            with open(self.log_file, "r", encoding="utf-8") as handle:
                lines = handle.readlines()
        except Exception as exc:
            print(f"WARNING: Could not read existing log file: {exc}")
            return datetime.now(), 0.0, None

        total_wh = 0.0
        logging_started: Optional[datetime] = None
        last_day_in_file: Optional[date] = None

        for raw_line in lines:
            started_match = self._logging_started_regex.search(raw_line)
            if started_match:
                try:
                    logging_started = datetime.strptime(started_match.group(INDEX_ONE), DATETIME_FORMAT)
                except ValueError:
                    pass

            day_match = self._day_separator_regex.match(raw_line.strip())
            if day_match:
                try:
                    last_day_in_file = datetime.strptime(day_match.group(INDEX_ONE), DATE_FORMAT).date()
                except ValueError:
                    pass

        for raw_line in reversed(lines):
            total_match = self._total_regex.search(raw_line)
            if total_match:
                total_text = total_match.group(INDEX_ONE).replace(",", "")
                try:
                    total_wh = float(total_text)
                    break
                except ValueError:
                    continue

        return logging_started or datetime.now(), total_wh, last_day_in_file

    def _write_header_block(self, started_at: datetime) -> None:
        started_line = HEADER_STARTED_TEMPLATE.format(started=started_at.strftime(DATETIME_FORMAT))
        self._append_lines([
            HEADER_LINE,
            HEADER_TITLE,
            started_line,
            HEADER_MODEL,
            HEADER_LINE,
            "",
        ])

    def _format_temp(self, temp_c: Optional[float]) -> str:
        if temp_c is None:
            return TEMP_FIELD_TEMPLATE.format(value=TEMP_UNAVAILABLE_DISPLAY)
        return TEMP_FIELD_TEMPLATE.format(value=f"{format(temp_c, AVG_TEMP_FORMAT_SPEC)}C")

    def _format_data_line(
        self,
        now: datetime,
        cpu_percent: float,
        cpu_estimated_marker: str,
        freq_mhz: float,
        temp_c: Optional[float],
        power_w: float,
        total_wh: float,
        flags: list[str],
    ) -> str:
        cpu_value = int(round(cpu_percent))
        freq_value = int(round(freq_mhz)) if freq_mhz >= 0.0 else -1
        temp_field = self._format_temp(temp_c)

        fields = [
            f"[{now.strftime(TIME_FORMAT)}]",
            CPU_FIELD_TEMPLATE.format(value=cpu_value, marker=cpu_estimated_marker),
            FREQ_FIELD_TEMPLATE.format(value=freq_value),
            temp_field,
            POWER_FIELD_TEMPLATE.format(value=format(power_w, POWER_FORMAT_SPEC)),
            TOTAL_FIELD_TEMPLATE.format(value=format(total_wh, TOTAL_FORMAT_SPEC)),
        ]
        base_line = " | ".join(fields)

        if flags:
            return f"{base_line}  {' '.join(flags)}"
        return base_line

    def _format_uptime_hhmmss(self) -> str:
        total_minutes = self.day_stats.sample_count * self.interval_minutes
        hours, rem_minutes = divmod(total_minutes, 60)
        return f"{hours:02d}:{rem_minutes:02d}:00"

    def _format_total_uptime(self, full_duration: timedelta) -> str:
        total_minutes = int(full_duration.total_seconds() // 60)
        days, rem_minutes = divmod(total_minutes, MINUTES_PER_DAY)
        hours, minutes = divmod(rem_minutes, 60)
        return f"{days} days / {hours} hours / {minutes} minutes"

    def _write_daily_summary(self, day_end: datetime) -> None:
        if self.day_stats.sample_count == 0:
            return

        avg_power = self.day_stats.power_sum / float(self.day_stats.sample_count)
        avg_temp_text = TEMP_UNAVAILABLE_DISPLAY
        max_temp_text = TEMP_UNAVAILABLE_DISPLAY
        if self.day_stats.temp_count > 0:
            avg_temp_value = self.day_stats.temp_sum / float(self.day_stats.temp_count)
            avg_temp_text = f"{format(avg_temp_value, AVG_TEMP_FORMAT_SPEC)}C"
            max_temp_value = self.day_stats.max_temp_c if self.day_stats.max_temp_c is not None else 0.0
            max_temp_text = f"{format(max_temp_value, MAX_TEMP_FORMAT_SPEC)}C"

        summary_lines = [
            DAILY_SUMMARY_TITLE_TEMPLATE.format(date=self.day_stats.day.isoformat()),
            f"  Uptime today       : {self._format_uptime_hhmmss()}",
            f"  Average power      : {format(avg_power, AVG_POWER_FORMAT_SPEC)} W",
            f"  Total energy today : {format(self.day_stats.day_energy_wh, DAY_ENERGY_FORMAT_SPEC)} Wh  ({format(self.day_stats.day_energy_wh / 1000.0, DAY_ENERGY_KWH_FORMAT_SPEC)} kWh)",
            f"  Peak power         : {format(self.day_stats.peak_power_w, PEAK_POWER_FORMAT_SPEC)} W  at {self.day_stats.peak_time_hhmm}",
            f"  Avg temperature    : {avg_temp_text}  |  Max temperature: {max_temp_text}",
            f"  Power alerts       : {self.day_stats.power_alerts}",
            f"  Throttle events    : {self.day_stats.throttle_events}",
            BLOCK_FOOTER,
            "",
        ]

        full_uptime = day_end - self.logging_started_at
        days_since_start = max(ONE_DAY_COUNT, (day_end.date() - self.logging_started_at.date()).days + ONE_DAY_COUNT)
        cumulative_lines = [
            CUMULATIVE_TITLE,
            f"  Logging started  : {self.logging_started_at.strftime(DATETIME_FORMAT)}",
            f"  Total uptime     : {self._format_total_uptime(full_uptime)}",
            f"  Total energy     : {format(self.cumulative_wh, CUMULATIVE_WH_FORMAT_SPEC)} Wh  ({format(self.cumulative_wh / 1000.0, CUMULATIVE_KWH_FORMAT_SPEC)} kWh)",
            f"  Daily average    : {format(self.cumulative_wh / float(days_since_start), DAILY_AVERAGE_FORMAT_SPEC)} Wh/day",
            BLOCK_FOOTER,
            "",
        ]

        self._append_lines(summary_lines + cumulative_lines)

    def rollover_if_needed(self, now: datetime) -> None:
        if now.date() == self.current_day:
            return

        self._write_daily_summary(now)
        self.current_day = now.date()
        self.day_stats = self._new_day_stats(self.current_day)
        self._append_lines([DAY_SEPARATOR_TEMPLATE.format(date=self.current_day.isoformat())])

    def log_reading(
        self,
        now: datetime,
        cpu_percent: float,
        cpu_estimated_marker: str,
        freq_mhz: float,
        temp_c: Optional[float],
        power_w: float,
        wh_this_interval: float,
        power_alert: bool,
        temp_alert: bool,
        throttle_alert: bool,
    ) -> None:
        self.cumulative_wh += wh_this_interval

        flags: list[str] = []
        if power_alert:
            flags.append(POWER_FLAG)
        if temp_alert:
            flags.append(TEMP_FLAG)
        if throttle_alert:
            flags.append(THROTTLE_FLAG)

        line = self._format_data_line(
            now=now,
            cpu_percent=cpu_percent,
            cpu_estimated_marker=cpu_estimated_marker,
            freq_mhz=freq_mhz,
            temp_c=temp_c,
            power_w=power_w,
            total_wh=self.cumulative_wh,
            flags=flags,
        )
        self._append_lines([line])

        self.day_stats.sample_count += BIT_IS_SET
        self.day_stats.power_sum += power_w
        self.day_stats.day_energy_wh += wh_this_interval

        if power_w >= self.day_stats.peak_power_w:
            self.day_stats.peak_power_w = power_w
            self.day_stats.peak_time_hhmm = now.strftime(TIME_HHMM_FORMAT)

        if temp_c is not None:
            self.day_stats.temp_sum += temp_c
            self.day_stats.temp_count += BIT_IS_SET
            if self.day_stats.max_temp_c is None or temp_c > self.day_stats.max_temp_c:
                self.day_stats.max_temp_c = temp_c

        if power_alert:
            self.day_stats.power_alerts += BIT_IS_SET
        if throttle_alert:
            self.day_stats.throttle_events += BIT_IS_SET
