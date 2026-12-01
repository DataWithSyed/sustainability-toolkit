# Energy example data (fictional)

`meter_monthly.csv` and `measures.csv` describe Plant North of the **invented** "Example
Manufacturing Co." (the same fictional company as the other examples). Degree days are shaped
like a temperate climate but are **not measured weather data**; monthly gas and electricity use
is generated from a stated model plus seeded noise by `examples/make_energy_example.py`
(gas: 26,000 kWh + 395 kWh/HDD + 0.35 kWh/unit, with a fictional 8.5 % saving from boiler
controls from January 2025). Measure costs, savings, lifetimes and the example prices
(electricity 0.22, natural gas 0.055 EUR/kWh) are made up. Only the emission factors are real
(UK Government GHG Conversion Factors 2025, OGL v3.0, via `sustainkit.ghg`).
