"""
Power & Energy Calculations

Common formulas used for energy monitoring.
"""

from typing import Optional

from app.config import settings


def calculate_power(current: float, voltage: Optional[float] = None) -> float:
    """
    Calculate power (watts) from current and voltage.
    P = V × I
    """
    v = voltage or settings.VOLTAGE
    return round(v * current, 2)


def calculate_energy_kwh(power_watts: float, hours: float) -> float:
    """
    Calculate energy in kWh.
    E = P × t / 1000
    """
    return round((power_watts * hours) / 1000, 4)


def calculate_cost(energy_kwh: float, tariff: Optional[float] = None) -> float:
    """
    Calculate cost in INR.
    Cost = Energy × Tariff
    """
    rate = tariff or settings.TARIFF_RATE
    return round(energy_kwh * rate, 2)


def calculate_rms_current(samples: list, calibration: float = 1.0) -> float:
    """
    Calculate RMS current from ADC samples.
    Used for SCT-013 sensor calibration.

    I_rms = sqrt(mean(I²)) × calibration_factor
    """
    if not samples:
        return 0.0

    # Remove DC offset (midpoint = 1.65V for 3.3V system)
    midpoint = sum(samples) / len(samples)
    squared = [(s - midpoint) ** 2 for s in samples]
    mean_squared = sum(squared) / len(squared)
    rms = mean_squared**0.5

    return round(rms * calibration, 4)
