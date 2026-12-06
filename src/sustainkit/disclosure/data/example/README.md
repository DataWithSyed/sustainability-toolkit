# Fictional example - Example Manufacturing Co.

`status.csv` is a **fictional** DR status register for a made-up company, "Example Manufacturing Co.".
It is not based on any real undertaking or report. Locations such as "Sustainability statement, section 3.4" are
invented section numbers.

The material topical standards (E1, S1, S2, E5) are the ones the fictional `sustainkit.materiality`
example marks as material, so the two examples can be run together:

    sustainkit disclosure index status.csv --material E1,S1,S2,E5 --entity "Example Manufacturing Co."

The register deliberately contains problems the tool reports: a DR mandatory irrespective of materiality
marked `not_material` (G1.IRO-1), a `reported` DR without a location (S1-16), open and partial DRs, and two
first-year phase-in omissions (E1-9, E5-6) whose eligibility the user, not the tool, has to confirm.

Columns: `dr_id` (as in `sustainkit disclosure drs`), `status` (reported, partial, not_reported,
omitted_phase_in, not_material), `location`, `owner`, `note`. DRs missing from the register count as
`not_reported`.
