# ERCOT conservation and emergency periods (DS-09)

`ercot_conservation_emergency.csv` lists the periods used by the emergency-operations stress
indicator for 2018–2026, compiled from ERCOT's own publications:

- dates of conservation requests from ERCOT's fact sheet *Use of Energy Conservation* (January
  2024 edition), which lists every request through 16 January 2024;
- hours where an ERCOT news release title states them (2023 and 2024 requests);
- the February 2021 emergency (conservation request on 14 February, rotating outages from 15
  February, end of emergency conditions on 19 February) as whole days, since the release titles
  give no times.

Requests without stated hours use a default window: 15:00–21:00 local from April to October
and 06:00–10:00 local from November to March, matching the windows ERCOT stated in 2023–2024.
ERCOT's release listings for 2024–2026 show no further conservation requests or energy
emergency alerts; Weather Watches (multi-day advisories without hours) are not included.
The 2026 listing was checked as published through October 2026.
