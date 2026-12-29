# RAAHI

Navigation for Gurugram that warns drivers about closures and delays, and a dashboard where operators verify them.

| Folder | What it is |
|---|---|
| `apps/mobile` | One Android and iPhone app: hospital side and ambulance driver side (React Native, Expo, Mapbox) |
| `apps/dashboard` | The web: hospital side and traffic control side (React). Maps: our own 3D city first (three.js), Google Maps first on Routes, then Mapbox, our own flat map (MapLibre, OpenStreetMap) and Cesium |
| `apps/desktop` | A window onto the running server for Windows and Mac (Electron). It holds no pages of its own |
| `packages/shared` | Rules, types and API client used by all of them |
| `docs/API.md` | Backend calls for routes, road alerts and traffic control |
| `docs/API-HOSPITAL.md` | Backend calls for hospitals and ambulance drivers |

## Who uses what

| Account role | Web | Android and iPhone |
|---|---|---|
| sending hospital, receiving hospital | Yes | Yes |
| driver | Yes | Yes |
| ambulance service, operator, authority | Yes | No |

The account decides which side opens.

## Set up once

1. Install **Node.js 22** or newer from nodejs.org.
2. Open a terminal in this folder and run `npm install`.
3. Copy `.env.example` to a new file named `.env`, and paste your Mapbox **public** token (it starts with `pk.`) after `RAAHI_MAPBOX_TOKEN=`.

After any change to `.env`, stop the app and start it again. Rebuild the phone app too.

## Run it

| To open | Run | Also needed |
|---|---|---|
| Web dashboard | `npm run web`, then open http://localhost:5173 | |
| Desktop app | `npm run desktop` | The backend running. Another server: `RAAHI_SERVER=https://...` |
| Android app | `npm run android` | Android Studio, with an emulator running or a phone plugged in |
| iPhone app | `npm run ios` | A Mac with Xcode |

The phone app does **not** run in Expo Go, because Mapbox needs its own native code. The first Android or iPhone build takes several minutes.

The apps need the backend running. See **Connect the backend** below.

### What it looks like

Test data on our own map. All pictures: `frontend/results/redesign`.

| Simulation | Live map |
|---|---|
| ![Simulated drive with traffic](../results/redesign/pc/simulation-traffic.webp) | ![Live map of the ambulance service](../results/redesign/pc/dispatcher-live.webp) |
| **Patient on the way** | **Road reports** |
| ![The receiving hospital follows the ambulance](../results/redesign/pc/receiver-follow.webp) | ![Road reports](../results/redesign/pc/operator-roads.webp) |

### Inside the dashboard (`apps/dashboard/src`)

| Folder or file | What it holds |
|---|---|
| `App.tsx` | Which tabs an account has, which map is shown, and what the pages share |
| `components` | The bar at the top, the tabs, the map and other parts that several pages use |
| `hospital` | Live map of transfers, Patients, Send a patient |
| `driver` | Voice, warnings, a changed way, reports in own words, practice drives |
| `language` | Hindi and English of the driver's pages |
| `traffic` | Gates, moving ambulances, road reports, decisions, activity log. The camera and signal parts are not shown: no backend data yet |
| `pages` | Overview, ambulances, capacity, routes, driver, account and other tabs |
| `model` | The maps: one file for each provider, and the 3D city |
| `styles.css` | Colours, fonts, the sign-in page and basic parts |
| `glass.css`, `sheets.css` | The frosted panels, and the tabs without a map |

The browser gets the map keys from the server after sign-in. None is built into the pages; the Mapbox token in `.env` is only for the phone app.

## Make installers

- Windows: `npm run desktop:windows` on a Windows computer.
- Mac: `npm run desktop:mac` on a Mac.

The files appear in `apps/desktop/release`. They are not signed, so Windows and Mac show a warning until you add signing certificates.

## Connect the backend

The backend is in `backend/src` of this repository. It serves the built dashboard itself, at http://127.0.0.1:8000/. See `other/docs/FRONTEND_BACKEND_INTEGRATION.md`.

While you change the screens with `npm run web`, the page comes from another address. Then:

1. In `.env` here, set `RAAHI_API_URL=http://127.0.0.1:8000`.
2. In `backend/.env`, set `RAAHI_FRONTEND_ORIGINS=http://localhost:5173`.

All server addresses are in `packages/shared/src/backend.ts`. `httpApi.ts` and `httpCare.ts` translate them. The real calls are listed in `other/docs/API_COMPATIBILITY.md`; `docs/API.md` and `docs/API-HOSPITAL.md` are the first plan.

## Keys

- `.env` is ignored by git. Never commit it.
- Anything in an app can be read by its users, so use only the public Mapbox token. The apps refuse to start with a secret `sk.` token.
- Make separate tokens in Mapbox for web and for the phone and desktop apps. Limit the web token to your website's address. An address limit can block the phone and desktop apps, so leave it off for theirs.

## Roads

The tests check that every route follows the real Gurugram roads in `packages/shared/src/roads.data.ts`, one-way roads included. They come from OpenStreetMap and need no key. To refresh them, run `node packages/shared/scripts/build-roads.mjs`. Speeds are assumed, not measured, and banned turns are not in the data yet. Credit: © OpenStreetMap contributors (ODbL).

## Before real drivers use it

- [ ] Replace the rough city outline in `packages/shared/src/boundary.ts` with the reviewed Municipal Corporation of Gurugram boundary.
- [ ] Get written permission from the traffic authority before showing any signal as green, and use only its own confirmation.
- [ ] Have a lawyer check patient consent, storage and sharing against India's data protection law.
- [ ] Get permission for camera, signal and traffic feeds.
- [ ] Finish Google sign-in: create the client IDs, and have the backend check the token. The desktop app also needs a sign-in page on the backend.
- [ ] Test on real phones, on real roads, with a passenger holding the phone.
- [ ] Use `https` for the backend.

## Checks

`npm test` runs the rules from the project documents. `npm run typecheck` checks the code.
