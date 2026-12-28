# The Windows app

28 December 2026. For the owner. The app is in `frontend/apps/apps/desktop` (Electron).

**Result:** it starts, signs in and shows the Google map with live traffic. The app is a window onto the running server; it holds no data and no key.

| Part | Status |
|---|---|
| Starts, shows the sign-in page | WORKING AND VERIFIED |
| Sign-in and Google map with ways and traffic | WORKING AND VERIFIED |
| Server not running: says so and tries again every 2 seconds | WORKING AND VERIFIED |
| The page has no rights on the computer and cannot leave the server's address | WORKING AND VERIFIED |
| Installer, 121 MB | IMPLEMENTED BUT UNVERIFIED: built, not installed |
| Signature | REQUIRES MANUAL ACTION: without a paid certificate Windows warns "unknown publisher" |
| Mac app | NOT IMPLEMENTED: needs a Mac |

## Start

The server must run first (`LOCAL_SETUP.md`). Then in PowerShell:

```powershell
cd frontend\apps
npm run desktop                  # opens the window
npm run desktop:windows          # builds the installer: apps\desktop\release\RAAHI Setup 0.1.0.exe
```

If Electron is missing after `npm ci --ignore-scripts`, run `node node_modules\electron\install.js` once.

Another server: set `RAAHI_SERVER`, for example `https://raahi.example.org/`. Addresses outside this computer must use https.

A fault found by this test: the page inside the app always asked port 8000, whatever server it came from. It now asks the server it came from.
