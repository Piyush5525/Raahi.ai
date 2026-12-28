# Positions of ambulances

28 December 2026. For the owner and the person who tests with a phone.

**Result:** the whole path from a phone's position to every map works in a browser with set positions. It has not been tried with a phone in a moving vehicle: REQUIRES MANUAL ACTION.

| Part | Status |
|---|---|
| Driver switches sharing on and off, on the web page | WORKING AND VERIFIED (browser with a set position) |
| The same in the phone app | IMPLEMENTED BUT UNVERIFIED |
| A position reaches the hospital, dispatcher and operator maps | WORKING AND VERIFIED |
| A phone that stands still does not move on the map | WORKING AND VERIFIED |
| Older than 30 seconds: shown as old, with its age | WORKING AND VERIFIED |
| Permission refused, no GPS, server not reachable: said plainly, nothing is sent | WORKING AND VERIFIED for permission and connection |
| Sharing off: the place is gone from the maps | WORKING AND VERIFIED |
| Arrival by itself when the phone is inside the hospital grounds | the driver is only asked, and only if a person has checked the outline of the grounds. Today: 0 of 5 are checked |

No code moves an ambulance along a way or invents a place. The track of a transfer is deleted when it ends.

## Test with a real Android phone, on this computer only

Nothing is put on the internet and the firewall is not changed. The phone uses the USB cable.

1. Download "SDK Platform-Tools for Windows" from Google (about 10 MB) and unpack it on drive E:, for example `E:\platform-tools`.
2. On the phone switch on Developer options, then USB debugging. Connect the cable and accept the question on the phone.
3. In PowerShell:
   ```powershell
   E:\platform-tools\adb.exe devices
   E:\platform-tools\adb.exe reverse tcp:8000 tcp:8000
   ```
4. Open `http://localhost:8000` in Chrome on the phone, sign in as `driver`, open "My job" and switch on "Share my place". Allow the location.
5. On the computer sign in as `dispatcher` in another browser. The phone should appear at your real place. Walk outside as far as the cable and computer can go with you, or drive as a passenger with a laptop.
6. At the end: `adb reverse --remove-all`, and switch USB debugging off.

This works because a phone gives its place only to secure pages, and `localhost` counts as one. An address such as `http://192.168.x.x` does not, and the server does not listen there on purpose. An iPhone has no such way over the cable: it needs the app, or a secure address on the internet, which needs your permission first.

Never let the driver hold the phone while driving.
