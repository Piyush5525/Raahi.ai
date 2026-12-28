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

## Test with a real Android phone

Step by step in [PHONE_TESTING_GUIDE.md](PHONE_TESTING_GUIDE.md).

Never let the driver hold the phone while driving.
