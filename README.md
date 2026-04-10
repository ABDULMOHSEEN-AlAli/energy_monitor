# Raspberry Pi 5 Energy Consumption Monitor

This project runs a lightweight, single-threaded energy monitor on Raspberry Pi 5 and writes aligned, human-readable entries to a text log.

## Install dependency

```bash
pip install psutil
```

## Project files

```text
energy_monitor/
|-- config.py
|-- reader.py
|-- estimator.py
|-- logger.py
|-- energy_monitor.py
|-- energy-monitor.service
|-- README.md
```

## Run manually

```bash
cd /home/pi/energy_monitor
python3 energy_monitor.py
```

## Deploy as a systemd service

1. Copy the service file into systemd:

```bash
sudo cp /home/pi/energy_monitor/energy-monitor.service /etc/systemd/system/energy-monitor.service
```

2. Reload units and enable/start service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable energy-monitor
sudo systemctl start energy-monitor
```

3. Check service status:

```bash
sudo systemctl status energy-monitor
```

4. Watch live logs:

```bash
journalctl -u energy-monitor -f
```

## Change reading interval or alert thresholds

Edit `config.py`:

- `INTERVAL_MINUTES` controls monitor loop period.
- `ALERT_THRESHOLD_WATTS` controls `[!POWER]` warning threshold.
- `TEMP_WARNING_C` controls `[!TEMP]` warning threshold.

After changes, restart the service:

```bash
sudo systemctl restart energy-monitor
```

## Reset cumulative energy total

The cumulative total is recovered from the log file. To reset it, delete the log file:

```bash
rm /home/pi/energy_log.txt
```

On next start, a new header is written and totals restart from `0.0 Wh`.

## Log file location

By default, the log is saved at:

```text
/home/pi/energy_log.txt
```

This path is configured in `config.py` as `LOG_FILE`.
# energy_monitor
