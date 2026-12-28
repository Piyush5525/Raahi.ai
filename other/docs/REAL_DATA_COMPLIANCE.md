# Do we keep the rules about real data?

28 December 2026. For the owner. The source of each value is in `REAL_DATA_AUDIT.md`.

| Rule | Status | How it was checked |
|---|---|---|
| No made-up traffic, ambulances, patients, beds or events in live operation | WORKING AND VERIFIED | tests in `backend/tests/test_live.py`; browser run on an empty database |
| No simulation when a provider fails | WORKING AND VERIFIED | Google, Mapbox and the internet were cut off in the browser: a reason is shown, or our own map with the words "without live traffic" |
| An ambulance moves only with real positions | WORKING AND VERIFIED | a phone that stood still for the whole test never moved on the map |
| Unknown is not zero | WORKING AND VERIFIED | overview, beds, traffic share |
| No message says "sent" when nothing was sent | WORKING AND VERIFIED | public alerts answer 403 |
| Traffic colours of one provider stay on its own map | WORKING AND VERIFIED | Google's layer exists only in the Google map |
| Google and Mapbox lines are not stored | WORKING AND VERIFIED | they live in memory only and there is no table for them |
| Slow traffic is not called an accident | WORKING AND VERIFIED | no code makes a report out of traffic |
| Only an operator or the authority can close a road | WORKING AND VERIFIED | a driver gets 403 |
| No gate is used that nobody checked | DISABLED FOR SAFETY | 0 of 20 are checked; `routing_enabled` is false for all five hospitals |
| Real emergency dispatch | DISABLED FOR SAFETY | no call, SMS or alert leaves this computer |

This shows that the program keeps the rules. It does not show that a provider's times are right for an ambulance: nobody compared them with a drive.
