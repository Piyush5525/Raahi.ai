# The phone app

28 December 2026. For the owner and the friend who builds the screens. The app is in `frontend/apps/apps/mobile` (Expo).

**Result:** the app now talks to the real server, and it can be packed. It has not run on a phone, because no phone or Android tools are connected to this computer. Its status is IMPLEMENTED BUT UNVERIFIED.

| Part | Status |
|---|---|
| Sign-in with user name and password | IMPLEMENTED BUT UNVERIFIED |
| Driver: job, steps, handover, asking for help, reporting a road | IMPLEMENTED BUT UNVERIFIED |
| Driver: sharing the real place, only while the app is open and switched on | IMPLEMENTED BUT UNVERIFIED |
| Driver: test journeys without a patient | IMPLEMENTED BUT UNVERIFIED |
| Map: RAAHI's own OpenStreetMap roads; Mapbox only when approved | IMPLEMENTED BUT UNVERIFIED |
| Security warnings of the packages in the app: 0 (before: 7) | WORKING AND VERIFIED (`npm audit --omit=dev`) |
| Hospital: transfers, answer, preparing, sending a patient | IMPLEMENTED BUT UNVERIFIED |
| Type check, and the Android bundle (2.4 MB) | WORKING AND VERIFIED |
| Turn-by-turn voice guidance | DISABLED FOR SAFETY |
| Google sign-in, codes by text message, patient documents, photos | NOT IMPLEMENTED. They were invented or not allowed by the server, so they were taken out |
| Sharing the place while the phone is locked | NOT IMPLEMENTED |

**The web page works on a phone today** and does the same work. Its phone layout was tested in a browser at 360 and 390 wide and turned sideways. That is a browser imitating a phone, not a phone.

## Try it on a phone

The quickest real test is the web page over the USB cable: see `PHONE_TESTING_GUIDE.md`.

For the app itself you need the Android SDK (about 5 GB; put it on drive E:, not C:), a phone with USB debugging, and then:

```powershell
cd frontend\apps
npm run android          # builds the app and puts it on the phone
cd ..\..
powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 phone
```

`RAAHI_API_URL` in `frontend/apps/.env` must be `http://localhost:8000`, and the server must run. An iPhone needs a Mac to build.

## Files that are no longer used

`NavScreen`, `HomeScreen`, `PreviewScreen`, `IncomingScreen`, `PrepareScreen`, `PatientsScreen`, `JobScreens` and `common`. They are your friend's work, so they were left in place.
