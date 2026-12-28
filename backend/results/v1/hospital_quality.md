# Hospital data quality, Gurugram (2026-12-28)

Map data © OpenStreetMap contributors, ODbL 1.0. Supplied files: `Raahi_Gurugram.csv` and `.geojson`.

**No hospital has a verified ambulance entrance. Ambulance routing is off for all five.** Routes here are prototype previews between campus points.

## Records

| check | result |
|---|---|
| hospitals imported | 5 of 5, ids unique, CSV and GeoJSON agree |
| coordinates | WGS84 (SRID 4326), all inside Gurugram |
| routing_enabled = true | 0 |
| bed availability / transfer acceptance known | 0 / 0 |
| entry gate, exit gate, drop-off, approach road verified | 0 of 20 |

## Campus point and road

| hospital | point against the mapped outline | nearest road: distance, kind, access tag | nearest named road | joined to the network | judgement |
|---|---|---|---|---|---|
| H001 Medanta – The Medicity | hospital site, 106,066 m²: inside | 57 m, service, private | none of the 4 nearest has a name | yes | meets a private road |
| H002 Fortis Memorial Research Institute | hospital building, 8,808 m²: inside | 63 m, service, private | none of the 4 nearest has a name | yes | over 60 m from a road; meets a private road |
| H003 Artemis Hospital | hospital site, 33,592 m²: inside | 39 m, service, private | none of the 4 nearest has a name | yes | meets a private road |
| H004 Max Hospital, Gurgaon | hospital site, 2,204 m²: inside | 20 m, service, private | none of the 4 nearest has a name | yes | meets a private road |
| H005 Paras Health, Gurugram | hospital building, 3,022 m²: inside | 44 m, service, private | none of the 4 nearest has a name | yes | meets a private road |

A route starts and ends at the point of the road nearest to the campus point. That can be a private lane, the wrong side of a divided road or the back of the building, so the last metres of every route are not reliable.

## All 20 directions

OSRM found **20 of 20**; the second calculation on the road graph found 20 of 20. Times are for calm roads, by kind of road: **not arrival times**.

| from | to | km by OSRM | minutes | km, shortest by the second calculation | km straight | other ways | note |
|---|---|---|---|---|---|---|---|
| H001 | H002 | 5.2 | 10 | 5.0 | 3.8 | 0 |  |
| H001 | H003 | 5.4 | 9 | 4.7 | 3.2 | 0 |  |
| H001 | H004 | 8.1 | 11 | 5.9 | 4.2 | 1 |  |
| H001 | H005 | 7.6 | 11 | 6.8 | 4.8 | 0 |  |
| H002 | H001 | 5.0 | 9 | 4.8 | 3.8 | 0 |  |
| H002 | H003 | 4.8 | 7 | 3.8 | 2.9 | 1 |  |
| H002 | H004 | 1.4 | 3 | 1.1 | 0.5 | 0 | much longer than straight or shortest |
| H002 | H005 | 2.7 | 5 | 2.7 | 1.6 | 0 |  |
| H003 | H001 | 5.1 | 9 | 4.6 | 3.2 | 0 |  |
| H003 | H002 | 4.4 | 6 | 3.9 | 2.9 | 0 |  |
| H003 | H004 | 5.4 | 7 | 4.6 | 3.4 | 1 |  |
| H003 | H005 | 4.9 | 7 | 3.7 | 2.7 | 1 |  |
| H004 | H001 | 5.5 | 10 | 5.3 | 4.2 | 0 |  |
| H004 | H002 | 1.0 | 2 | 0.9 | 0.5 | 1 |  |
| H004 | H003 | 4.9 | 7 | 4.1 | 3.4 | 1 |  |
| H004 | H005 | 2.6 | 4 | 2.6 | 1.7 | 0 |  |
| H005 | H001 | 6.6 | 11 | 6.7 | 4.8 | 0 |  |
| H005 | H002 | 2.5 | 4 | 3.2 | 1.6 | 0 |  |
| H005 | H003 | 4.1 | 7 | 4.0 | 2.7 | 1 |  |
| H005 | H004 | 3.5 | 5 | 2.8 | 1.7 | 0 |  |

Disconnected or without a route: none.
Much longer than expected: H002-H004.
More than 1 km different by direction (one-way roads and medians): H001-H004 (8.1 and 5.5 km), H001-H005 (7.6 and 6.6 km).

## Not known

- Where an ambulance enters, leaves and stops at any of the five. A person has to check on site or ask the hospital.
- Beds and whether a transfer is accepted: always shown as unknown.
- The campus points come from web pages (see each hospital's source), not from a survey. The phone numbers are as supplied and were not called.
- Real driving time. There is no traffic in these routes.
