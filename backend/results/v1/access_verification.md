# Hospital access verification (2026-12-28)

Map data © OpenStreetMap contributors, ODbL 1.0. Supplied file: `Raahi_Access_Review.geojson`, 18 features. The licence asks that this credit stays with the data, and that a changed copy of the data that is passed on is under ODbL too.

**Verified for ambulances: 0 of 18.** All are candidates for a visit. None can be routed to; the database itself refuses it.

| check | result |
|---|---|
| features imported | 18 of 18: 6 outlines, 12 points |
| not valid, not WGS84, or marked as verified or routable | 0 |
| same place in OpenStreetMap today (within 1 m) | 18 of 18 |

| hospital | what | OpenStreetMap | today | tags of it | tags of its road | note from the file |
|---|---|---|---|---|---|---|
| H001 | hospital site | [way/348234206](https://www.openstreetmap.org/way/348234206) | same place | name=Medanta The Medicity, landuse=hospital |  | Hospital area in OSM. Extent requires confirmation. |
| H001 | candidate entry gate | [node/11000957992](https://www.openstreetmap.org/node/11000957992) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private loop off Chowdhury Baktawar Singh Road. Check which gates serve the emergency ward. |
| H001 | candidate exit gate | [node/11000957991](https://www.openstreetmap.org/node/11000957991) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private loop off Chowdhury Baktawar Singh Road. Check which gates serve the emergency ward. |
| H001 | emergency ward entrance | [node/11813042403](https://www.openstreetmap.org/node/11813042403) | same place | entrance=yes, emergency=emergency_ward_entrance | highway=footway | Mapped emergency ward entrance on a footway. Vehicle access unconfirmed. |
| H001 | service road junction | [node/11813042402](https://www.openstreetmap.org/node/11813042402) | same place | no such tags | highway=service, access=private, oneway=yes | Private service road meets the footway to the ward door. No designated drop-off tag. |
| H002 | hospital building | [way/304203996](https://www.openstreetmap.org/way/304203996) | same place | name=Fortis Memorial Research Institute, building=yes |  | Hospital building footprint only. Full campus extent unknown. |
| H002 | candidate entry gate | [node/10976326721](https://www.openstreetmap.org/node/10976326721) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private links between August Kranti Marg and Fortis Hospital Road. Other gates exist. |
| H002 | candidate exit gate | [node/10976326722](https://www.openstreetmap.org/node/10976326722) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private links between August Kranti Marg and Fortis Hospital Road. Other gates exist. |
| H003 | hospital site | [way/343528163](https://www.openstreetmap.org/way/343528163) | same place | name=Artemis Health Institute, amenity=hospital, landuse=commercial |  | Hospital area in OSM. Extent requires confirmation. |
| H003 | candidate entry gate | [node/11009662707](https://www.openstreetmap.org/node/11009662707) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private gate pair off Rao Roopchand Marg. Do not infer gate numbers. |
| H003 | candidate exit gate | [node/11009662708](https://www.openstreetmap.org/node/11009662708) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private gate pair off Rao Roopchand Marg. Do not infer gate numbers. |
| H004 | hospital site | [way/308510856](https://www.openstreetmap.org/way/308510856) | same place | name=Max Hospital, amenity=hospital, emergency=yes |  | Hospital area in OSM. Extent requires confirmation. |
| H004 | nearby gate | [node/728709536](https://www.openstreetmap.org/node/728709536) | same place | barrier=gate, access=permissive | highway=service, access=permissive | Permissive gate near the site. Association with Max and direction unknown. |
| H004 | driveway endpoint | [node/10976594124](https://www.openstreetmap.org/node/10976594124) | same place | no such tags | highway=service, access=private | End of a private driveway. No mapped ambulance access or drop-off designation. |
| H005 | hospital building | [way/44035162](https://www.openstreetmap.org/way/44035162) | same place | name=Paras Hospital, building=yes |  | Hospital building footprint only. Full campus extent unknown. |
| H005 | possible enclosure | [way/44035163](https://www.openstreetmap.org/way/44035163) | same place | landuse=commercial, barrier=wall |  | Commercial wall surrounding Paras. Unnamed and unconfirmed. Do not classify as the hospital property line. |
| H005 | candidate entry gate | [node/4218674835](https://www.openstreetmap.org/node/4218674835) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private one-way loop south of the building. Check northern access too. |
| H005 | candidate exit gate | [node/11001334384](https://www.openstreetmap.org/node/11001334384) | same place | barrier=gate, access=private | highway=service, access=private, oneway=yes | Private one-way loop south of the building. Check northern access too. |

## To check on site

- **H001 Medanta – The Medicity**: which gate serves emergencies, in which direction, height and width limits, opening hours, where to stop.
- **H002 Fortis Memorial Research Institute**: which gate serves emergencies, in which direction, height and width limits, opening hours, where to stop. Not mapped at all: an emergency door, the whole site outline.
- **H003 Artemis Hospital**: which gate serves emergencies, in which direction, height and width limits, opening hours, where to stop. Not mapped at all: an emergency door.
- **H004 Max Hospital, Gurgaon**: which gate serves emergencies, in which direction, height and width limits, opening hours, where to stop. Not mapped at all: a candidate entry gate, a candidate exit gate, an emergency door.
- **H005 Paras Health, Gurugram**: which gate serves emergencies, in which direction, height and width limits, opening hours, where to stop. Not mapped at all: an emergency door, the whole site outline.

The door of the Medanta emergency ward (H001) lies on a footway: for people on foot, never a vehicle destination.
"Nearby gate" at Max (H004) has a class of its own: whether it belongs to the hospital, and its direction, are unknown.
An operator enters checked places on the Gurugram page. Each needs how and when it was checked, and is written to the audit log.
