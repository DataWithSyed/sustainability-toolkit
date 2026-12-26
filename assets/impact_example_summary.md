# Environmental impact screening

*FICTIONAL example: Example Manufacturing Co., Plant North*

- Aspects: 20 (7 inputs, 13 outputs); scored 19, incomplete 1
- Significant aspects: 11 (threshold 18; 1 by legal override)
- Legal / permit requirements: 13; non-compliant 2, compliance unknown 1
- Mean significance score (scored aspects): 26.4

## By aspect category

| Category | Aspects | Scored | Significant | Max score | Mean score |
|---|---|---|---|---|---|
| Waste generation | 4 | 4 | 4 | 32.0 | 20.5 |
| Energy use | 3 | 3 | 2 | 80.0 | 47.0 |
| Greenhouse gas emissions | 1 | 1 | 1 | 100.0 | 100.0 |
| Emissions to air | 2 | 1 | 1 | 32.0 | 32.0 |
| Material and resource use | 2 | 2 | 1 | 30.0 | 19.0 |
| Discharges to water | 1 | 1 | 1 | 30.0 | 30.0 |
| Water use | 1 | 1 | 1 | 20.0 | 20.0 |
| Hazardous substances and spills | 3 | 3 | 0 | 15.0 | 12.0 |
| Noise, vibration, odour, light | 1 | 1 | 0 | 10.0 | 10.0 |
| Products and end of life | 1 | 1 | 0 | 8.0 | 8.0 |
| Land use, soil and biodiversity | 1 | 1 | 0 | 5.0 | 5.0 |

## Improvement priorities

| Rank | ID | Activity | Aspect | Impact | Score | Band | Significant because | Improvement |
|---|---|---|---|---|---|---|---|---|
| 1 | E03 | Heat treatment | CO2 from furnace flue gas | Climate change | 100.0 | very high | score | - |
| 2 | E02 | Heat treatment | Natural gas combustion in furnaces | GHG emissions and fossil resource use | 80.0 | very high | score | Heat recovery and furnace insulation |
| 3 | E01 | Machining | Electricity use by machine tools | Resource depletion and upstream GHG emissions | 45.0 | very high | score | Variable-speed drives and idle shutdown |
| 4 | E06 | Surface coating | Spent solvent and paint sludge | Hazardous waste generation | 32.0 | high | score + legal override | Close labelling non-conformity and reduce solvent use |
| 5 | E04 | Surface coating | Solvent VOC emissions from spray booths | Local air quality and ozone formation | 32.0 | high | score | Switch to water-based coatings |
| 6 | E14 | Packaging | Cardboard and plastic packaging | Resource use and packaging waste | 30.0 | high | score + legal override | Returnable packaging with key customers |
| 7 | E08 | Parts washing | Wash water discharge to sewer | Water pollution from oils and metals | 30.0 | high | score | Upgrade separator |
| 8 | E07 | Parts washing | Mains water for wash lines | Water resource use | 20.0 | high | score | Closed-loop rinse water |
| 9 | E09 | Machining | Metal swarf and offcuts | Resource loss; recyclable waste | 20.0 | high | score | Increase swarf briquetting |
| 10 | E20 | Wastewater treatment | Sludge from oil separator | Hazardous waste generation | 18.0 | high | score | Reduce oil ingress to separator |
| 11 | E18 | Maintenance | Waste electrical and electronic equipment | Hazardous components in waste | 12.0 | medium | legal override | - |

## Inputs / outputs inventory (quantities as reported, units not converted)

| Flow | Category | Unit | Aspects with quantity | Total quantity |
|---|---|---|---|---|
| input | Energy use | MWh/yr | 2 | 22,700.0 |
| input | Hazardous substances and spills | t/yr | 1 | 48.0 |
| input | Material and resource use | t/yr | 1 | 140.0 |
| input | Water use | m3/yr | 1 | 31,000.0 |
| output | Emissions to air | t/yr | 1 | 12.5 |
| output | Greenhouse gas emissions | t CO2e/yr | 1 | 3,700.0 |
| output | Waste generation | t/yr | 3 | 655.0 |
| output | Discharges to water | m3/yr | 1 | 26,500.0 |

Incomplete (missing rating, not scored): E17

## Warnings

- extent blank for E15: treated as 1 (local) and flagged
- incomplete aspects (severity or likelihood missing, not scored): E17
- legal requirement with unknown compliance status: E14
- significant aspects without a recorded improvement: E03, E18

Screening only: scores use user ratings and tool-choice criteria; this is not a life-cycle assessment and not a compliance determination.
