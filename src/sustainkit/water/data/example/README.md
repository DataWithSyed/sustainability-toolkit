# Water example data (FICTIONAL)

Example Manufacturing Co. is a fictional company. All volumes, revenues and production figures are invented to exercise the water module. The water-stress categories are example inputs. For real sites, look them up in WRI Aqueduct (baseline water stress).

- `flows.csv`: one row per flow (withdrawal, discharge, recycled, storage_start, storage_end, loss), with source/destination category, quality (freshwater / other) and data basis (measured / estimated / modelled).
- `sites.csv`: site register with the Aqueduct baseline water stress category and an optional `at_water_risk` flag.
- `revenue.csv`: net revenue (EUR m) and production per year, for intensity metrics.
