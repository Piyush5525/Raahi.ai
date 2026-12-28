# Bringing in government data later

28 December 2026. For the owner, and for the person who will import a file.

**Result:** the import is ready and tested with made-up files, and it is switched off. It needs a file and a permission.

## What to ask GMDA for

Write to the address on GMDA's site and keep the answer. Ask for:

1. Permission in writing to store and show the data in RAAHI, and whether it may be passed on.
2. The road network with class, owner, and **which area and classes the 5,670 km cover**.
3. The road survey with the date of each record, and roads under construction with start and end dates.
4. The outline of the GMDA area and the health layer.
5. The file format (GeoPackage or GeoJSON is best), the coordinate system, and how often it changes.
6. The words they want as the source line.

## Import a file

1. Write a small file about the data, for example `gmda-roads.yaml`:
   ```yaml
   name: GMDA road network
   publisher: Gurugram Metropolitan Development Authority
   kind: roads                 # roads, road_condition, hospitals or boundary
   source_url: https://…       # where it came from
   attribution: …              # the words GMDA wants
   observed_on: 2026-12-01     # the day of the data, not of the download
   permission_ref: …           # number and date of the letter; or licence and licence_url
   crs: EPSG:32643             # only if the file does not say it
   fields:                     # our word: the column in the file
     owner: ROAD_OWNER
     surface: SURFACE
   ```
2. Look first. This writes nothing:
   ```powershell
   .venv\Scripts\python.exe backend\src\v1\gov.py check FILE gmda-roads.yaml
   ```
3. If it looks right, set `enabled: true` in `backend/config/gov_data.yaml` and use `import` instead of `check`, with `--by yourname`.
4. To take it back: `gov.py list`, then `gov.py undo NUMBER --why "..."`. The records stay, marked as withdrawn.

For hospitals, `gov.py hospitals FILE NOTE.yaml` lists how far their places are from ours and which records look like twins. It changes nothing.

## What the import does

| | |
|---|---|
| Formats | GeoJSON, CSV, Shapefile, GeoPackage; an official map service only if its address is on our list and a written permission is named |
| Checks | permission, coordinate system, broken shapes, wrong place, swapped coordinates, twins. Every record left out is counted with its reason |
| Compares | how much of each road runs along an OpenStreetMap road |
| Keeps | source, licence, date, file fingerprint, who imported it, checked or not |
| Road facts it can hold | owner, surface, condition, construction, maintenance, access, diversion, structure, closure |

## What it never does

- It changes no way, closure, hospital or entrance. The database itself refuses it.
- A survey is never a closure. A new one is "to be checked by an operator"; an old one is history.
- It never finds an entrance from the middle or outline of a hospital.
- It does not go around a sign-in. A refusal ends the request.

**Status:** import WORKING AND VERIFIED with made-up files (20 tests). Data from GMDA: REQUIRES MANUAL ACTION.
