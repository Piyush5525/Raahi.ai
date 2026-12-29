<p align="center">
  <img src="other/readme/banner.svg" width="100%" alt="Raahi.ai: an ambulance drives through a small 3D city along a way that turns from green to yellow to red">
</p>

<p align="center">
  <b>One patient, two hospitals, one ambulance, and everybody on the same map.</b><br>
  Raahi.ai coordinates the transfer of a patient from one hospital to another in Gurugram, India.
</p>

<p align="center">
  <img alt="Prototype" src="https://img.shields.io/badge/status-prototype-f5b301">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776ab">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688">
  <img alt="React 19" src="https://img.shields.io/badge/web-React_19-565ff0">
  <img alt="three.js" src="https://img.shields.io/badge/3D-three.js-111111">
  <img alt="PostgreSQL and PostGIS" src="https://img.shields.io/badge/data-PostgreSQL_+_PostGIS-336791">
  <img alt="English and Hindi" src="https://img.shields.io/badge/voice-English_+_%E0%A4%B9%E0%A4%BF%E0%A4%A8%E0%A5%8D%E0%A4%A6%E0%A5%80-e5383b">
</p>

<p align="center">
  <a href="#watch-it-drive">Watch it</a> ·
  <a href="#the-problem">Problem</a> ·
  <a href="#one-transfer-from-start-to-end">Workflow</a> ·
  <a href="#who-uses-it">People</a> ·
  <a href="#the-map-and-the-traffic">Map</a> ·
  <a href="#the-screens">Screens</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#start-it">Start it</a> ·
  <a href="#limits">Limits</a>
</p>

> [!WARNING]
> **A prototype. Do not use it for a real patient.** Arrival times are estimates for ordinary cars, and no hospital entrance has been checked on site.

## Watch it drive

<p align="center">
  <a href="other/readme/simulation.mp4"><img src="other/readme/simulation.gif" width="100%" alt="The simulator: a 3D ambulance follows the road, traffic turns the way yellow and red, and the ambulance is sent another way"></a>
</p>

This is the simulator, on the real roads of Gurugram. The ambulance, the traffic and the closure are made up, and the screen says so. Click the picture for the [video](other/readme/simulation.mp4).

**The version you can touch:** [other/showcase/index.html](other/showcase/index.html) explains the same things with a 3D city, cards that turn and layers that lift out. GitHub does not run such pages, so download the project and open the file in a browser.

## The problem

Moving a patient between hospitals is a chain of phone calls. Each call reaches one person, and nobody sees the whole picture.

| Today | With Raahi.ai |
|---|---|
| The ward calls hospital after hospital to find a bed | The request goes to a chosen hospital, which accepts or declines with one tap. A request without an answer is brought up again |
| Nobody knows where the ambulance is | Both hospitals see its real position and an arrival time with a range |
| The driver meets a closed road at the barrier | A checked closure changes the way before the ambulance gets there, on the screen and by voice |
| The receiving team starts when the doors open | Bed, equipment and entry gate are ticked off while the ambulance drives |
| Afterwards nobody can say what happened when | Every step has a time and a name in the record |

## One transfer, from start to end

```mermaid
sequenceDiagram
    autonumber
    actor S as Sending hospital
    actor R as Receiving hospital
    actor A as Ambulance service
    actor D as Driver
    actor O as Traffic operator
    S->>R: Asks for a transfer: urgency, reason, needs
    R-->>S: Accepts, accepts with limits, or declines
    R->>A: Accepted: an ambulance is needed
    A->>D: Sends this ambulance
    D-->>A: Accepts the job and shares the position
    D->>S: Reaches the patient, patient on board
    par on the way
        D-->>R: Real position, estimated arrival
        R->>R: Prepares bed, equipment, entry gate
        O-->>D: Checked closure: another way
    end
    D->>R: Hands the patient over
    R-->>S: Confirms. The record is complete
```

If something goes wrong, there is a next step for it:

```mermaid
flowchart LR
    ask([Request]) --> answer{Answer?}
    answer -->|accepted| send[Ambulance is sent]
    answer -->|declined| other[Ask another hospital]
    answer -->|silence| remind[Brought up again] --> answer
    other --> answer
    send --> drive[Drive]
    drive --> ok{Road ahead?}
    ok -->|clear| arrive([Patient handed over])
    ok -->|closed, checked| way[Another way at once] --> drive
    ok -->|slow| offer[Another way is offered<br>with both times] --> drive
    ok -->|gate may be locked| gate[Warning, or a way around it] --> drive
    drive -->|breakdown, help needed| replace[Service is told,<br>sends another ambulance] --> drive
    classDef good fill:#16b877,color:#04231a,stroke:none
    classDef warn fill:#f5b301,color:#2b1f00,stroke:none
    classDef bad fill:#ef4444,color:#2a0303,stroke:none
    class arrive,send good
    class offer,gate,remind warn
    class way,other,replace bad
```

## Who uses it

One web app for six roles. The account decides what opens, and the server checks every right again.

| Role | Does | Does not see |
|---|---|---|
| **Sending hospital** | asks for a transfer, follows it, reads its record | transfers of other hospitals |
| **Receiving hospital** | answers, prepares, tells the entrance, confirms the arrival | transfers of other hospitals |
| **Ambulance service** | chooses the ambulance, watches all of them, helps in trouble | the medical reason |
| **Driver** | goes step by step, follows the way, reports problems | the medical reason |
| **Traffic operator** | decides on road reports and gates | any patient |
| **Traffic authority** | watches the ambulances and the roads on their way | any patient |

How they are connected:

```mermaid
flowchart TB
    subgraph hospitals [Hospitals]
        S[Sending] ~~~ R[Receiving]
    end
    subgraph road [On the road]
        D[Driver] ~~~ A[Ambulance service]
    end
    subgraph traffic [Traffic desk]
        O[Operator] ~~~ T[Authority]
    end
    hospitals <-->|requests, answers, arrival| core((Raahi.ai<br>one live record))
    road <-->|jobs, real position, steps| core
    traffic <-->|reports, decisions, gates| core
    classDef hub fill:#565ff0,color:#ffffff,stroke:none
    class core hub
```

Each change reaches the open pages of the others through one live connection. Nobody has to reload, and important changes are also spoken.

## The map and the traffic

The first map is a 3D city, drawn in the browser with three.js from OpenStreetMap roads, with a 3D ambulance on the road. The buildings and trees are decoration, and the map says so.

| The way ahead | means |
|---|---|
| 🟩 green | clear |
| 🟨 yellow | slow |
| 🟥 red | very slow |
| 🟥⬜ barrier | closed, checked by an operator |
| 🟪 indigo | **no live traffic data.** The app never guesses a colour |

- **Another way:** when traffic makes one clearly faster, the driver sees both times and can keep the old way. A checked closure changes it at once.
- **Voice:** turns, traffic, accidents, closures and gates, in English or Hindi.
- **Warnings:** driving against a one-way road, a gate that may be locked, a lost GPS signal, a lost connection.
- **Own words:** a driver can describe a problem in English, Hindi or a mix. A small AI model on the same computer fills in the form, and a person checks and sends it.
- **Other maps:** Google, Mapbox, OpenStreetMap (MapLibre) and Cesium can be chosen. Each one keeps its own routes and traffic, as its terms ask.

**Simulation and reality never mix.** The simulator is a server of its own, with its own records. The real server refuses every simulated event.

## The screens

Made-up test data on our own map.

<table>
  <tr>
    <td colspan="3"><img src="frontend/results/redesign/pc/simulation-traffic.webp" alt="Simulation with heavy traffic and a comparison of ways"><br><b>Simulation.</b> Start, pause, reset; add traffic, accidents and closures; compare the ways.</td>
  </tr>
  <tr>
    <td width="33%"><img src="frontend/results/redesign/phone/driver-practice.webp" alt="Driver on a phone"><br><b>Driver.</b> The next turn, the way ahead and one large button.</td>
    <td width="33%"><img src="frontend/results/redesign/phone/driver-hindi.webp" alt="Driver in Hindi at night"><br><b>At night, in Hindi.</b></td>
    <td width="33%"><img src="frontend/results/redesign/phone/receiver-live.webp" alt="Receiving hospital on a phone"><br><b>Receiving hospital.</b> What is coming, and what is ready.</td>
  </tr>
  <tr>
    <td colspan="3"><img src="frontend/results/redesign/pc/dispatcher-live.webp" alt="Ambulance service with the running transfers"><br><b>Ambulance service.</b> Every running transfer and every vehicle.</td>
  </tr>
  <tr>
    <td colspan="3"><img src="frontend/results/redesign/pc/operator-roads.webp" alt="Traffic operator with road reports"><br><b>Traffic operator.</b> Who reported what, why it is urgent, and one clear decision.</td>
  </tr>
</table>

More pictures: [on a computer](frontend/results/redesign/pc), [on a phone](frontend/results/redesign/phone).

## Architecture

```mermaid
flowchart TB
    subgraph screens [Screens]
        web["Web app, six roles<br>React, three.js"]
        phone["Phone app<br>React Native, Expo"]
        desk["Desktop window<br>Electron"]
    end
    subgraph server ["Server: FastAPI, Python 3.12"]
        flow["Transfer workflow<br>roles, order, deadlines, audit"]
        route["Route engine<br>closures, gates, turns, traffic"]
        reports["Road reports<br>evidence, priority, decisions"]
        live["Live events<br>WebSocket"]
    end
    subgraph records ["Records, in Docker on this computer"]
        db[("PostgreSQL<br>PostGIS")]
        redis[("Redis")]
        osrm["OSRM"]
    end
    ai["Report and note reader<br>local AI model, optional"]
    out["Google, Mapbox, Mappls<br>daily limits, optional"]
    sim["Simulator<br>a server of its own"]
    screens <--> server
    server --- records
    server -.-> ai
    server -.-> out
    web -.->|practice only| sim
    classDef opt stroke-dasharray:5 4
    class ai,out,sim opt
```

| Part | Where |
|---|---|
| Transfer workflow and its API | [backend/src/workflow.py](backend/src/workflow.py), [workflow_api.py](backend/src/workflow_api.py) |
| Route engine | [backend/src/route_engine.py](backend/src/route_engine.py) |
| Road reports and decisions | [backend/src/incidents.py](backend/src/incidents.py), [api_service.py](backend/src/api_service.py) |
| Hospitals, map services, limits | [backend/src/v1](backend/src/v1) |
| Web app | [frontend/apps/apps/dashboard](frontend/apps/apps/dashboard) |
| Client shared by all apps | [frontend/apps/packages/shared](frontend/apps/packages/shared) |
| AI readers, and earlier work on traffic video | [ML](ML) |

Read more: [server](other/docs/V1_ARCHITECTURE.md), [routes and reports](other/docs/architecture.md), [API table](other/docs/API_COMPATIBILITY.md), [technical notes on each part](other/docs/TECHNICAL_NOTES.md).

## How it was built

```mermaid
flowchart LR
    a[Rules and roads<br>routing, reports] --> b[Transfer workflow<br>six roles, audit] --> c[Gurugram<br>hospitals, real roads,<br>PostgreSQL] --> d[Live screens<br>real positions,<br>no made-up data] --> e[3D city<br>simulator, voice,<br>Hindi] --> f[Checks<br>in a real browser,<br>phone to desk]
```

Four rules shaped it:

1. **Nothing is made up.** Without data the screen says "not known", never 0 or "clear".
2. **People decide.** AI only fills in forms. It does not diagnose, set the priority or choose a hospital.
3. **As little as possible about the patient.** A code and an age group. No name, phone number or address.
4. **Every decision can be explained** by fixed rules and is written down.

Decisions and their reasons are in [other/DECISIONS.md](other/DECISIONS.md).

## Start it

You need Windows, Python 3.12, Node.js 24 and Docker Desktop. The first setup, with keys, roads and hospital files, is in [LOCAL_SETUP.md](other/docs/LOCAL_SETUP.md). After that:

```powershell
# the database, then the server
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 services
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 backend
```

Open <http://127.0.0.1:8000/>. It starts empty, because nothing is made up. [START_HERE.md](START_HERE.md) leads you through a first transfer.

| To | run `dev.ps1` with |
|---|---|
| look around with SIMULATED ambulances and patients | `demo` |
| open the simulator at <http://127.0.0.1:8100/> | `simulator` |
| run all tests except those in a browser | `test` |
| run the browser tests | `browser` |

No key for a paid service is needed: without one, Raahi.ai uses its own map and routes. How to keep the cost at zero: [ZERO_COST_AUDIT.md](other/docs/ZERO_COST_AUDIT.md).

### The folders

| Folder | What is in it |
|---|---|
| [frontend](frontend) | `apps` (web, phone, desktop, shared client), `e2e` (browser tests), `results` (pictures), `handoff` (notes for the design) |
| [backend](backend) | `src` (server, rules, roads), `config`, `migrations`, `scripts`, `tests` |
| [ML](ML) | AI readers, traffic video, their tests and results |
| [other](other) | documents, decisions, progress, this page's pictures, the showcase |

## Tests

Results of 29 December 2026, on the code of this page:

| Tests | Passed |
|---|---|
| Server, rules, roads and ML | 1,861 of 1,861 |
| The transfer rules once more on PostgreSQL | 669 of 669 |
| Shared client of web and phone | 67 of 67 |
| Screens in a browser: six roles, a whole transfer, driving, maps, simulation, four screen sizes, day and night | 161 of 163. The two that fail are one fault, by day and by night: in the Hindi practice drive on a phone, the time sign lies partly under the small word "Clear" |

The tests use made-up patients and a database that is thrown away. They ask no paid service. Passing tests show that the program does what it should; they say nothing about travel times on real roads. More: [BROWSER_TEST_REPORT.md](other/docs/BROWSER_TEST_REPORT.md).

## Limits

- It has not been used for a real transfer, and arrival times have not been compared with real ambulances.
- No entrance of a hospital has been checked on site. Routes are previews and do not guide an ambulance to a gate.
- On our own map there are no live speeds for Gurugram, so the way is indigo in real use. Colours are seen in practice and simulation, and on the maps of Google and Mapbox.
- It does not control traffic signals and uses no street cameras.
- The Hindi texts have not been checked by a person who speaks Hindi.
- The phone layout was tested in a browser of phone size, not yet on a real phone during a drive.

What a person still has to do: [REMAINING_MANUAL_WORK.md](other/docs/REMAINING_MANUAL_WORK.md).

## Credits

Roads and places © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL. Route checks: [OSRM](https://project-osrm.org). Traffic video work: UVH-26 by AIM @ IISc (CC BY 4.0) and Ultralytics YOLO (AGPL-3.0). All of them are listed in the [technical notes](other/docs/TECHNICAL_NOTES.md#credits-and-licences).
