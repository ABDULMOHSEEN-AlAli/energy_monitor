# Project Specification: Raspberry Pi 5 Energy Consumption Monitor
> **Spec Version:** 1.0 | **Level:** Personal / Hobby Project

---

## 1. Project Overview

**Goal:** A lightweight Python tool that runs continuously (24/7) on a Raspberry Pi 5, estimates power consumption programmatically without any external hardware sensors, and logs data to a human-readable `.txt` file.

**Core Constraints:**
- No external measurement hardware
- Must be extremely lightweight (negligible impact on device performance)
- Single output: a `.txt` log file readable directly by a human

---

## 2. Target Device Specifications — Raspberry Pi 5 (8GB)

### 2.1 Processor & Memory

| Component | Details |
|---|---|
| **SoC** | Broadcom BCM2712 |
| **CPU Architecture** | Quad-core ARM Cortex-A76, 64-bit |
| **Manufacturing Node** | 16nm |
| **Default CPU Frequency** | Up to 2400 MHz (2.4 GHz) |
| **DVFS Frequency Steps** | 600 / 750 / 1000 / 1500 / 2400 MHz |
| **L2 Cache** | 512 KB per core |
| **Shared L3 Cache** | 2 MB |
| **GPU** | VideoCore VII, 12 cores |
| **RAM** | 8 GB LPDDR4X |
| **Memory Bandwidth** | Up to 17 GB/s |
| **I/O Controller** | Raspberry Pi RP1 (in-house design) |
| **PMIC** | DA9091 (8 separate switch-mode power supplies) |

### 2.2 Power Supply Requirements

| Parameter | Value |
|---|---|
| **Operating Voltage** | 5.1V |
| **Official PSU** | 5.1V / 5A (27W) — USB-C PD |
| **USB port current (5A PSU)** | Up to 1.6A for external USB ports |
| **USB port current (3A PSU)** | Limited to 600mA only |

### 2.3 Actual Power Consumption — Real Measurements

> **Sources:** Tom's Hardware, CNX Software, bret.dk — all measured with physical USB-C inline power meters

| State | Measured Consumption |
|---|---|
| **Idle with active cooler** | ~2.6W |
| **Idle without cooling** | ~2.7W |
| **Light to moderate use** | 4.0 – 5.5W |
| **Stress test (all 4 cores)** | ~8.8W |
| **Peak (USB devices + heavy load)** | 12W – 16.8W |

> **Important note:** `vcgencmd pmic_read_adc` underestimates actual consumption by ~30% because it does not directly measure the external 5V input rail. The estimation model therefore relies on CPU% rather than direct PMIC readings.

### 2.4 Thermal Management & Throttling

| Threshold | Event |
|---|---|
| **60 C** | Official active cooler fan starts |
| **67.5 C** | Fan speed increases |
| **75 C** | Fan runs at full speed |
| **80 C** | Soft throttle — ARM cores progressively throttled |
| **85 C** | Hard throttle — ARM cores AND GPU throttled |
| **> 85 C** | Outside safe operating range |

> **Official source:** https://www.raspberrypi.com/news/heating-and-cooling-raspberry-pi-5/

---

## 3. Power Estimation Model

### 3.1 Principle

Since no direct power sensor is available, the system uses a linear model based on:
- **CPU usage percentage (CPU%)** — primary input
- **Current CPU frequency** — improves accuracy (detects throttling)
- **Temperature** — used for warning flags only, not for the core calculation

### 3.2 Base Formula

```
W_estimated = W_idle + (cpu_percent / 100) * W_range
```

Where:
- `W_idle = 2.7` — watts at idle (Tom's Hardware measurement)
- `W_max_cpu = 8.8` — watts at 100% CPU (CNX Software stress -c 4 measurement)
- `W_range = W_max_cpu - W_idle = 6.1`

**Full equation:**
```python
W_estimated = 2.7 + (cpu_percent / 100.0) * 6.1
```

### 3.3 Frequency-Adjusted Formula

When the CPU is running below its maximum frequency (due to DVFS or thermal throttling):

```python
freq_ratio = current_freq_mhz / 2400.0
W_estimated = 2.7 + (cpu_percent / 100.0) * 6.1 * freq_ratio
```

### 3.4 Model Limitations

- **Expected accuracy:** +-15 to 25% of real consumption (acceptable without hardware)
- **Does NOT account for:** USB device draw, HATs, external SSD power
- **Assumes:** Pi 5 8GB with no high-draw peripherals attached
- **Best suited for:** typical server / IoT headless use cases

---

## 4. System Commands Used to Read Data

### 4.1 CPU Temperature

```bash
# Official method — most accurate (reads directly from GPU)
vcgencmd measure_temp
# Output: temp=52.5'C

# Alternative via sysfs (faster, no subprocess overhead)
cat /sys/class/thermal/thermal_zone0/temp
# Output: 52500  (divide by 1000 to get Celsius)
```

### 4.2 CPU Frequency

```bash
# Via vcgencmd
vcgencmd measure_clock arm
# Output: frequency(48)=2400000000

# Via sysfs (preferred — faster, lower overhead)
cat /sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq
# Output: 2400000  (in kHz, divide by 1000 to get MHz)
```

### 4.3 Throttle Status

```bash
vcgencmd get_throttled
# throttled=0x0     -> no issues
# throttled=0x4     -> currently throttled
# throttled=0x50005 -> history of under-voltage and throttling
```

| Bit | Meaning |
|---|---|
| 0 | Under-voltage currently detected |
| 1 | Frequency currently capped |
| 2 | Currently throttled |
| 3 | Soft temperature limit currently active |
| 16 | Under-voltage has occurred (history) |
| 17 | Frequency cap has occurred (history) |
| 18 | Throttling has occurred (history) |
| 19 | Soft temperature limit has occurred (history) |

### 4.4 CPU Percentage via Python

```python
import psutil
cpu_percent = psutil.cpu_percent(interval=1)  # 1-second blocking measurement
```

---

## 5. System Architecture

```
+--------------------------------------------------------------+
|                       energy_monitor.py                      |
|                                                              |
|   +-----------+    +------------+    +--------------------+  |
|   |  Reader   |--->|  Estimator |--->|      Logger        |  |
|   |           |    |            |    |                    |  |
|   |  CPU%     |    | W = 2.7 +  |    |  energy_log.txt    |  |
|   |  Freq     |    | (cpu/100)  |    |  (append mode)     |  |
|   |  Temp     |    |  * 6.1     |    |                    |  |
|   |  Throttle |    |  * freq_r  |    +--------------------+  |
|   +-----------+    +------------+             |              |
|                                       +-------------------+  |
|                                       |  Daily Summary    |  |
|                                       |  (at midnight)    |  |
|                                       +-------------------+  |
+--------------------------------------------------------------+
```

---

## 6. Configuration File (config.py)

```python
# ===== User-configurable settings =====

# Time between each reading (in minutes)
INTERVAL_MINUTES = 5

# Path to the log file
LOG_FILE = "/home/pi/energy_log.txt"

# Power alert threshold in watts — adds a warning flag to the log line
ALERT_THRESHOLD_WATTS = 9.0

# Temperature warning threshold in Celsius
TEMP_WARNING_C = 75.0

# ===== Model constants — based on real Pi 5 measurements =====

# Idle power consumption (watts) — source: Tom's Hardware
IDLE_WATTS = 2.7

# Max CPU-only power consumption (watts) — source: CNX Software stress -c 4
MAX_CPU_WATTS = 8.8

# Power range = MAX - IDLE
WATT_RANGE = MAX_CPU_WATTS - IDLE_WATTS  # = 6.1

# Maximum CPU frequency in MHz
MAX_FREQ_MHZ = 2400
```

---

## 7. Log File Format (energy_log.txt)

### 7.1 Full Format Example

```
+==============================================================+
|  Raspberry Pi 5 / 8GB  --  Energy Consumption Monitor       |
|  Logging started : 2025-01-01 08:00:00                       |
|  Model           : W = 2.7 + (CPU% / 100) x 6.1             |
+==============================================================+

----------------------- 2025-04-10 ----------------------------
[08:00:00] CPU:  8% | Freq: 1500 MHz | Temp: 42.1C | Power: 3.19W | Total:    3.19 Wh
[08:05:00] CPU: 15% | Freq: 2400 MHz | Temp: 44.3C | Power: 3.62W | Total:    3.52 Wh
[08:10:00] CPU: 73% | Freq: 2400 MHz | Temp: 61.2C | Power: 7.15W | Total:    4.11 Wh
[08:15:00] CPU: 91% | Freq: 2400 MHz | Temp: 67.8C | Power: 8.25W | Total:    4.79 Wh  [!TEMP]
[08:20:00] CPU: 97% | Freq: 1000 MHz | Temp: 81.0C | Power: 6.52W | Total:    5.34 Wh  [!THROTTLE]
[08:25:00] CPU: 99% | Freq: 2400 MHz | Temp: 69.5C | Power: 8.74W | Total:    5.94 Wh  [!POWER]
...
-- Daily Summary: 2025-04-10 -----------------------------------
  Uptime today       : 24:00:00
  Average power      : 4.23 W
  Total energy today : 101.52 Wh  (0.102 kWh)
  Peak power         : 8.80 W  at 14:35
  Avg temperature    : 53.4C  |  Max temperature: 82.1C
  Power alerts       : 3
  Throttle events    : 2
----------------------------------------------------------------

----------------------- 2025-04-11 ----------------------------
...

-- Cumulative Total (since log start) --------------------------
  Logging started  : 2025-01-01 08:00:00
  Total uptime     : 99 days / 4 hours / 25 minutes
  Total energy     : 10,234.5 Wh  (10.23 kWh)
  Daily average    : 103.4 Wh/day
----------------------------------------------------------------
```

### 7.2 Warning Flags in Log Lines

| Flag | Meaning | Condition |
|---|---|---|
| `[!POWER]` | High power draw | Power > ALERT_THRESHOLD_WATTS (9.0W) |
| `[!TEMP]` | High temperature | Temp > TEMP_WARNING_C (75C) |
| `[!THROTTLE]` | CPU below max frequency | Current freq < 2400 MHz due to thermal throttling |

---

## 8. Full Program Logic

### 8.1 Program Lifecycle

```
START
  |
  v
Does energy_log.txt exist?
  |
  +-- YES --> Read last "Total" value from file -> resume from that Wh value
  |
  +-- NO  --> Create file -> write full header (device name, start timestamp, model info)
  |
  v
Enter infinite monitoring loop
  |
  v
Sleep for INTERVAL_MINUTES * 60 seconds
  |
  v
Read: CPU% + Freq + Temp + Throttle status
  |
  v
Calculate: estimated watts + add to cumulative Wh
  |
  v
Build log line + append warning flags if thresholds exceeded
  |
  v
Append line to file (open in 'a' mode, then close)
  |
  v
Is it a new day (past midnight)?
  +-- YES --> Write daily summary block + separator line
  +-- NO  --> (continue)
  |
  +------------------------------------------------------------> (repeat)
```

### 8.2 Cumulative Total Logic

```python
# Behavior rules:
# - File does not exist: start from 0.0 Wh, create the file
# - File exists: read the last "Total:" value from the file and continue from it
# - NO automatic reset ever -- reset only happens when the user manually deletes the file

def load_cumulative_wh(log_file: str) -> float:
    """Read the last recorded cumulative Wh from the log file."""
    if not os.path.exists(log_file):
        return 0.0
    # Scan file in reverse, find last line containing "Total:"
    # Extract and return the float value
    ...
```

### 8.3 Energy Accumulation Calculation

```python
# Each reading interval = INTERVAL_MINUTES minutes = INTERVAL_MINUTES/60 hours
# Energy in this interval = instantaneous watts * duration in hours

interval_hours = INTERVAL_MINUTES / 60.0
wh_this_interval = estimated_watts * interval_hours
cumulative_wh += wh_this_interval
```

---

## 9. File & Folder Structure

```
energy_monitor/
|
+-- energy_monitor.py      # Main entry point -- runs the infinite loop
+-- config.py              # All settings and model constants
+-- reader.py              # System data reading (CPU%, freq, temp, throttle)
+-- estimator.py           # Power estimation model
+-- logger.py              # Log file writing and formatting
|
+-- energy_log.txt         # Generated output file (created automatically)
```

---

## 10. Systemd Service — Auto-start on Boot

### Service file: /etc/systemd/system/energy-monitor.service

```ini
[Unit]
Description=Raspberry Pi 5 Energy Monitor
After=network.target
StartLimitIntervalSec=0

[Service]
Type=simple
Restart=always
RestartSec=10
User=pi
WorkingDirectory=/home/pi/energy_monitor
ExecStart=/usr/bin/python3 /home/pi/energy_monitor/energy_monitor.py
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

### Setup Commands

```bash
sudo systemctl daemon-reload
sudo systemctl enable energy-monitor
sudo systemctl start energy-monitor

# Check status
sudo systemctl status energy-monitor

# Watch live logs
journalctl -u energy-monitor -f
```

---

## 11. Dependencies & Requirements

### 11.1 Required Packages

| Dependency | Version | Notes |
|---|---|---|
| **Python** | 3.9+ | Pre-installed on Raspberry Pi OS |
| **psutil** | Any | pip install psutil |
| **vcgencmd** | -- | Pre-installed on Raspberry Pi OS |

### 11.2 External Commands Used

```python
# Temperature (via subprocess)
subprocess.run(['vcgencmd', 'measure_temp'])

# Throttle status
subprocess.run(['vcgencmd', 'get_throttled'])

# CPU frequency (preferred -- sysfs is faster, lower overhead)
open('/sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq').read()

# Temperature (preferred -- sysfs alternative)
open('/sys/class/thermal/thermal_zone0/temp').read()
```

### 11.3 Implementation Notes

- **File write mode:** Always append ('a') -- the program never deletes or truncates the log file
- **Error handling:** Every sensor read wrapped in try/except -- if a read fails, write N/A or last known value and continue
- **Threading:** Not needed -- single-threaded with time.sleep() is sufficient
- **Memory:** Constant memory footprint, no RAM accumulation over time
- **Estimated log file size:**
  - Each line ~100 characters
  - 288 lines/day (every 5 minutes)
  - ~20 lines/day for daily summary
  - Approximately 30 KB/day = ~11 MB/year (completely manageable)

---

## 12. Edge Case Behavior

| Situation | Required Behavior |
|---|---|
| CPU% read fails | Use previous reading, append `(est)` to the log line |
| Temperature read fails | Write `--.-C` in the line, continue logging |
| File write fails | Log error to systemd journal, wait for next interval and retry |
| Device reboots | systemd restarts the process automatically; reads last Total from file and resumes |
| Log file missing on startup | Create new file, write full header, start from 0.0 Wh |

---

## 13. Out of Scope

The following features are explicitly excluded from this version:

- Web interface or dashboard
- Notifications (email, Telegram, etc.)
- Database storage (SQLite or otherwise)
- Measuring power draw of USB-connected peripherals
- Support for other Raspberry Pi models (designed specifically for Pi 5)
- Log file compression or archiving (can be added as a future enhancement)

---

## 14. Sample Log Lines

```
# Normal idle line
[09:00:00] CPU:  8% | Freq: 1500 MHz | Temp: 42.1C | Power: 3.19W | Total:   124.50 Wh

# High power draw
[14:30:00] CPU: 95% | Freq: 2400 MHz | Temp: 68.1C | Power: 8.50W | Total:   892.30 Wh  [!POWER]

# Thermal throttling active
[15:45:00] CPU: 98% | Freq: 1000 MHz | Temp: 82.5C | Power: 6.68W | Total:   901.15 Wh  [!THROTTLE]

# High temperature warning
[16:00:00] CPU: 78% | Freq: 2400 MHz | Temp: 76.3C | Power: 7.46W | Total:   907.85 Wh  [!TEMP]

# Failed temperature read
[03:05:00] CPU: 10% | Freq: 1500 MHz | Temp: --.-C  | Power: 3.31W | Total: 2,045.10 Wh
```

---

## 15. Notes for the AI Implementing This Project

1. **Prefer sysfs over vcgencmd subprocess** for frequency and temperature reads -- significantly faster and lower CPU overhead.
2. **`psutil.cpu_percent(interval=1)`** -- the `interval=1` parameter is required for an accurate non-zero reading. Do not use `interval=0`.
3. **Validate vcgencmd availability** at startup and print a clear error message if it is not found.
4. **Always use `with open(file, 'a', encoding='utf-8') as f`** for file writes -- never `'w'` mode.
5. **Track cumulative Wh in memory** during runtime. Write the running total on every single line. Do not recalculate by summing lines in the file.
6. **Midnight detection** -- compare `datetime.now().date()` with the date of the last written line to detect day rollover.
7. **No threading required** -- `time.sleep(INTERVAL_MINUTES * 60)` is the correct and sufficient approach.
8. **systemd service** -- must include `Restart=always` and `RestartSec=10` to ensure recovery from crashes.
9. **The log file is the only persistent state** -- all runtime state (cumulative Wh, last date, start timestamp) must be fully recoverable from the log file alone.
10. **Column alignment in the log** -- pad all values so columns are visually aligned when read in a terminal or text editor. Use fixed-width formatting, for example `CPU: {cpu:3d}%`.
