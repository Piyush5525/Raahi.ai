# Testing with a real Android phone

28 December 2026. For the owner. Everything goes over the USB cable. Nothing is put on the internet, and the firewall is not changed.

**Status:** no phone was connected during this work, so nothing here is confirmed on a real phone.

## Already prepared

- The tool that talks to the phone (adb) is on this computer.
- `dev.ps1 phone` checks the server and the phone, and connects them.
- The web page for drivers works at phone sizes, with positions set by the test: tracking on and off, permission refused, connection lost and back, old position shown as old.

## Test A: in the phone's Chrome (15 minutes, start here)

1. On the phone: Settings, About phone, tap **Build number** seven times. Then Developer options, switch on **USB debugging**.
2. Connect the cable. On the phone, allow this computer.
3. On the computer, in two PowerShell windows in the project folder:
   ```powershell
   powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 backend
   powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 phone
   ```
4. In Chrome on the phone open `http://localhost:8000` and sign in as `driver`.
5. **My job**, switch on **GPS tracking**, allow the location.
6. On the computer sign in as `dispatcher` and open **Ambulances**.

| Check | Should be |
|---|---|
| Position | your real place, not another one |
| Accuracy, on the phone | outdoors usually under 20 m |
| "Last sent" | under about 10 seconds |
| Stand still for one minute | the mark does not wander far |
| Walk 100 m outside | the mark follows |
| Pull the cable for one minute | the computer shows "GPS signal lost" after 30 seconds |
| Cable in again, `dev.ps1 phone` again | "GPS active" by itself |
| Lock the phone | nothing is sent; this is how it is meant to be |
| Switch GPS tracking off | the position is gone from the maps |
| Location refused in Chrome | the page says so and sends nothing |

7. At the end: `adb reverse --remove-all`, and switch USB debugging off.

## Test B: the RAAHI phone app

It needs the Android SDK to build (about 5 GB; put it on drive E:, because drive C: has about 9 GB free). Java 21 and adb are already here. Do Test A first.

```powershell
cd frontend\apps
npm run android
```

Set `RAAHI_API_URL=http://localhost:8000` in `frontend/apps/.env`, and run `dev.ps1 phone` first. The app now has the same Test journeys as the web page. In zero-cost mode it shows RAAHI's own roads instead of Mapbox.

## What was checked in the app without a phone

- The code has no type errors, and the whole Android program part is put together without an error.
- **Security warnings: from 7 to 0.** All seven came from two small helper packages. They were raised to repaired versions only where the phone app uses them; Expo and React Native were not changed. Not confirmed on a phone yet. Tools that only build the Windows app still have warnings; they are not part of any app.

## iPhone

Not possible over the cable: an iPhone gives its position only to a secure address or an installed app, and that needs a Mac or your permission for a secure internet address.
