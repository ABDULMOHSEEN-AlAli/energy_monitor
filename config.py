"""Central configuration for Raspberry Pi 5 energy monitor.

All constants, thresholds, formatting templates, and paths are defined here.
"""

# ===== User-configurable settings =====

INTERVAL_MINUTES = 5
# Source: Spec section 6; reading interval in minutes.

LOG_FILE = "/home/pi/projects/energy_monitor/energy_log.txt"
# Source: Spec section 6; persistent append-only log file path.

ALERT_THRESHOLD_WATTS = 9.0
# Source: Spec section 6/7.2; add [!POWER] when power exceeds this value.

TEMP_WARNING_C = 75.0
# Source: Spec section 6/7.2; add [!TEMP] when temperature exceeds this value.

# ===== Model constants — based on real Pi 5 measurements =====

IDLE_WATTS = 2.7
# Source: Spec section 3.2; idle power from Tom's Hardware measurement.

MAX_CPU_WATTS = 8.8
# Source: Spec section 3.2; full-load CPU power from CNX Software measurement.

WATT_RANGE = MAX_CPU_WATTS - IDLE_WATTS
# Source: Spec section 3.2; linear model range (6.1 W).

MAX_FREQ_MHZ = 2400
# Source: Spec sections 2.1 and 3.3; Pi 5 maximum CPU frequency.

# ===== Hardware read paths / commands =====

CPU_FREQ_SYSFS_PATH = "/sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq"
# Source: Spec section 4.2; preferred sysfs frequency source in kHz.

CPU_TEMP_SYSFS_PATH = "/sys/class/thermal/thermal_zone0/temp"
# Source: Spec section 4.1; preferred sysfs temperature source in millidegrees C.

VCGENCMD_BIN = "vcgencmd"
# Source: Spec section 11.1; command used for throttle and fallback reads.

VCGENCMD_THROTTLED_ARGS = ("get_throttled",)
# Source: Spec section 4.3; returns throttling/undervoltage bitmask.

VCGENCMD_MEASURE_CLOCK_ARGS = ("measure_clock", "arm")
# Source: Spec section 4.2; fallback command for frequency when sysfs fails.

VCGENCMD_MEASURE_TEMP_ARGS = ("measure_temp",)
# Source: Spec section 4.1; fallback command for temperature when sysfs fails.

# ===== CPU sampling behavior =====

CPU_PERCENT_INTERVAL_SECONDS = 1.0
# Source: Spec sections 4.4 and 15; psutil.cpu_percent must use interval=1.

CPU_PERCENT_FALLBACK = -1.0
# Purpose: Sentinel when no previous CPU value is available after read failure.

FREQ_FALLBACK_MHZ = -1.0
# Purpose: Sentinel when no previous frequency value is available after read failure.

TEMP_FALLBACK_C = None
# Purpose: Sentinel when no previous temperature value is available after read failure.

THROTTLED_FALLBACK_MASK = -1
# Purpose: Sentinel when throttle bitmask cannot be read.

# ===== Unit conversion / arithmetic constants =====

PERCENT_DIVISOR = 100.0
# Purpose: Convert percentage value to ratio.

KHZ_PER_MHZ = 1000.0
# Purpose: Convert kHz (sysfs) to MHz.

HZ_PER_MHZ = 1000000.0
# Purpose: Convert Hz (vcgencmd) to MHz.

SECONDS_PER_MINUTE = 60
# Purpose: Convert minutes to seconds.

MINUTES_PER_HOUR = 60.0
# Purpose: Convert minutes to hours.

SECONDS_PER_HOUR = 3600
# Purpose: Convert seconds to hours.

MINUTES_PER_DAY = 1440
# Purpose: Convert minutes to day split for cumulative uptime formatting.

# ===== Common integer flags / indexes =====

INDEX_ZERO = 0
# Purpose: Shared first-element index.

INDEX_ONE = 1
# Purpose: Shared second-element index and split max.

BIT_IS_SET = 1
# Purpose: Bitmask comparison value for active bit.

ONE_DAY_COUNT = 1
# Purpose: Minimum day count to avoid divide-by-zero.

# ===== Formatting strings used by logger =====

HEADER_LINE = "+==============================================================+"
# Source: Spec section 7.1; top/bottom line of file header block.

HEADER_TITLE = "|  Raspberry Pi 5 / 8GB  --  Energy Consumption Monitor       |"
# Source: Spec section 7.1; fixed title line.

HEADER_MODEL = "|  Model           : W = 2.7 + (CPU% / 100) x 6.1             |"
# Source: Spec section 7.1; documented model in header.

HEADER_STARTED_TEMPLATE = "|  Logging started : {started}                       |"
# Source: Spec section 7.1; start timestamp line in header.

DAY_SEPARATOR_TEMPLATE = "----------------------- {date} ----------------------------"
# Source: Spec section 7.1; daily separator block line.

DAILY_SUMMARY_TITLE_TEMPLATE = "-- Daily Summary: {date} -----------------------------------"
# Source: Spec section 7.1; daily summary title line.

BLOCK_FOOTER = "----------------------------------------------------------------"
# Source: Spec section 7.1; footer line for summary/cumulative blocks.

CUMULATIVE_TITLE = "-- Cumulative Total (since log start) --------------------------"
# Source: Spec section 7.1; cumulative totals section heading.

# ===== Data-line fixed-width formatting =====

CPU_FIELD_TEMPLATE = "CPU: {value:>3d}%{marker:<5}"
# Purpose: Fixed-width CPU column with optional (est) marker.

FREQ_FIELD_TEMPLATE = "Freq: {value:>4d} MHz"
# Purpose: Fixed-width frequency column.

TEMP_FIELD_TEMPLATE = "Temp: {value:>5}"
# Purpose: Fixed-width temperature column.

POWER_FIELD_TEMPLATE = "Power: {value:>5}W"
# Purpose: Fixed-width power column.

TOTAL_FIELD_TEMPLATE = "Total: {value:>8} Wh"
# Purpose: Fixed-width cumulative energy column.

POWER_FORMAT_SPEC = ".2f"
# Source: Spec line examples; power shown with two decimals.

TOTAL_FORMAT_SPEC = ",.2f"
# Source: Spec line examples; total Wh shown with grouping and two decimals.

AVG_POWER_FORMAT_SPEC = ".2f"
# Source: Spec daily summary example.

DAY_ENERGY_FORMAT_SPEC = ".2f"
# Source: Spec daily summary example.

DAY_ENERGY_KWH_FORMAT_SPEC = ".3f"
# Source: Spec daily summary example.

PEAK_POWER_FORMAT_SPEC = ".2f"
# Source: Spec daily summary example.

AVG_TEMP_FORMAT_SPEC = ".1f"
# Source: Spec daily summary example.

MAX_TEMP_FORMAT_SPEC = ".1f"
# Source: Spec daily summary example.

CUMULATIVE_WH_FORMAT_SPEC = ",.1f"
# Source: Spec cumulative example uses grouped Wh with one decimal.

CUMULATIVE_KWH_FORMAT_SPEC = ".2f"
# Source: Spec cumulative example.

DAILY_AVERAGE_FORMAT_SPEC = ".1f"
# Source: Spec cumulative example.

# ===== Parsing patterns =====

TOTAL_VALUE_REGEX = r"Total:\s*([0-9,]+(?:\\.[0-9]+)?)\s*Wh"
# Purpose: Extract most recent cumulative Wh from existing log lines.

LOGGING_STARTED_REGEX = r"Logging started\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2})"
# Purpose: Recover original logging start timestamp from existing header/cumulative blocks.

DATE_SEPARATOR_REGEX = r"^-+\s+([0-9]{4}-[0-9]{2}-[0-9]{2})\s+-+"
# Purpose: Recover the latest written day separator for reboot-resume behavior.

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# Purpose: Consistent datetime persistence/recovery format.

DATE_FORMAT = "%Y-%m-%d"
# Purpose: Consistent date parsing format.

TIME_FORMAT = "%H:%M:%S"
# Purpose: Data line time display format.

TIME_HHMM_FORMAT = "%H:%M"
# Purpose: Peak time display format in daily summary.

# ===== Runtime behavior controls =====

FIRST_LOOP_SLEEP = True
# Source: Spec section 8.1; lifecycle indicates sleeping before each reading.

THROTTLE_CURRENT_BITS = (2, 3)
# Source: Spec section 4.3; current throttled and soft temp limit active bits.

THROTTLE_ANY_EVENT_BITS = (0, 1, 2, 3, 16, 17, 18, 19)
# Source: Spec section 4.3; full documented bitmask meaning set.

# ===== Output markers =====

ESTIMATED_CPU_MARKER = "(est)"
# Source: Spec section 12; append marker when CPU read falls back to previous value.

TEMP_UNAVAILABLE_DISPLAY = "--.-C"
# Source: Spec sections 12 and 14; exact display for missing temperature.

THROTTLE_FLAG = "[!THROTTLE]"
# Source: Spec section 7.2; throttling warning marker.

POWER_FLAG = "[!POWER]"
# Source: Spec section 7.2; high-power warning marker.

TEMP_FLAG = "[!TEMP]"
# Source: Spec section 7.2; high-temperature warning marker.
