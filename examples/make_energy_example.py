"""Build the FICTIONAL energy example data (Example Manufacturing Co., Plant North).

Everything here is invented and labelled FICTIONAL: degree days are shaped like a temperate
climate but are not measured weather data, and the consumption is generated from a stated
model plus seeded noise so the baseline regression has something realistic to fit.

    python examples/make_energy_example.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "src" / "sustainkit" / "energy" / "data" / "example"
HDD_SHAPE = [380, 330, 290, 200, 110, 40, 15, 20, 60, 160, 270, 350]  # FICTIONAL, base 15.5 degC
PROD_SHAPE = [46, 48, 52, 50, 51, 49, 40, 38, 52, 54, 53, 44]  # FICTIONAL thousand units / month


def main() -> None:
    rng = np.random.default_rng(20261201)
    rows = []
    for year in (2023, 2024, 2025):
        for m in range(12):
            hdd = max(0.0, HDD_SHAPE[m] * rng.normal(1.0, 0.08))
            prod = PROD_SHAPE[m] * 1000 * rng.normal(1.0, 0.03)
            gas = 26_000 + 395 * hdd + 0.35 * prod
            elec = 58_000 + 2.30 * prod + 12 * hdd
            if year == 2025:  # FICTIONAL: boiler controls + pipe insulation from January 2025
                gas *= 0.915
            gas *= rng.normal(1.0, 0.025)
            elec *= rng.normal(1.0, 0.02)
            per = f"{year}-{m + 1:02d}"
            note = "FICTIONAL example data"
            rows.append({"site": "Plant North", "carrier": "natural_gas", "period": per, "kwh": round(gas),
                         "hdd": round(hdd, 1), "production_units": round(prod), "note": note})
            rows.append({"site": "Plant North", "carrier": "electricity", "period": per, "kwh": round(elec),
                         "hdd": round(hdd, 1), "production_units": round(prod), "note": note})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "meter_monthly.csv", index=False)

    measures = [
        ("M1", "LED lighting retrofit with presence control", 95_000, -1_500, 12, 180_000, 0),
        ("M2", "Compressed-air leak detection and repair", 12_000, 2_000, 5, 120_000, 0),
        ("M3", "Variable-speed drives on pumps and fans", 70_000, 0, 15, 210_000, 0),
        ("M4", "Boiler controls and pipe insulation (done 2025)", 40_000, 500, 15, 0, 110_000),
        ("M5", "Compressor heat recovery to process water", 60_000, 800, 15, -5_000, 150_000),
        ("M6", "Rooftop PV 250 kWp (self-consumed)", 230_000, 2_500, 25, 220_000, 0),
        ("M7", "Air-source heat pump for space heating", 280_000, 1_500, 20, -130_000, 400_000),
    ]
    df = pd.DataFrame(measures, columns=["id", "name", "capex", "annual_om_change", "lifetime_years",
                                         "saving_electricity_kwh", "saving_natural_gas_kwh"])
    df.insert(2, "site", "Plant North")
    df["note"] = "FICTIONAL example measure"
    df.to_csv(OUT / "measures.csv", index=False)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
