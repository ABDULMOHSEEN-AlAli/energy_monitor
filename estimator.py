"""Power estimation formulas for Raspberry Pi 5 energy monitor."""

from config import IDLE_WATTS, MAX_FREQ_MHZ, PERCENT_DIVISOR, WATT_RANGE


def estimate_power_base(cpu_percent: float) -> float:
    """Estimate watts using the base linear CPU model.

    Inputs:
        cpu_percent: CPU utilization percentage in the range 0..100.

    Output:
        Estimated instantaneous power in watts.

    Formula:
        W = IDLE_WATTS + (cpu_percent / PERCENT_DIVISOR) * WATT_RANGE
    """

    return IDLE_WATTS + (cpu_percent / PERCENT_DIVISOR) * WATT_RANGE


def estimate_power_freq_adjusted(cpu_percent: float, current_freq_mhz: float) -> float:
    """Estimate watts using CPU model adjusted by current frequency ratio.

    Inputs:
        cpu_percent: CPU utilization percentage in the range 0..100.
        current_freq_mhz: Current CPU frequency in MHz.

    Output:
        Estimated instantaneous power in watts.

    Formula:
        W = IDLE_WATTS + (cpu_percent / PERCENT_DIVISOR) * WATT_RANGE * (current_freq_mhz / MAX_FREQ_MHZ)
    """

    freq_ratio = current_freq_mhz / float(MAX_FREQ_MHZ)
    return IDLE_WATTS + (cpu_percent / PERCENT_DIVISOR) * WATT_RANGE * freq_ratio
