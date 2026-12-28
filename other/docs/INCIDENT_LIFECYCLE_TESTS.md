# From a road report to a new route

28 December 2026. For the owner. All reports below were made in separate test databases. Your normal database got none.

## The steps

A person reports → an operator sees it → the operator decides (open, partly blocked, closed) → routes are looked at again → everyone who may see it sees the new state → the road is opened again → the old route is back.

| Case | Result |
|---|---|
| Complete closure, from the report to the reopening | nothing changes until an operator closes the road; then routes go around; after reopening the first route is back |
| Small accident, road open | the route stays |
| Partly blocked | the road stays usable, at a lower speed; never treated as closed |
| Closed in one direction | the other side stays open |
| Flyover and the road under it | two different roads; closing one leaves the other |
| Service lane blocked | the main road stays open |
| Old report | runs out, and is not called "clear" |
| The same report twice | counts once, and the person is told |
| Wrong report | rejected by the operator; nothing stays on the map |
| Heavy traffic | neither an accident nor a closure |
| A map service says something else | it is named, and decides nothing |
| No other way, or a service that fails | said plainly; no route is invented |
| Decision made on old information | refused, so that it cannot undo a newer one |
| Somebody without the right tries to close a road | refused by the server |

Automatic tests: `backend/tests/test_lifecycle.py` (13, on the real Gurugram roads; answers of map services in them are made up) and `backend/tests/test_journeys.py` (counts on the overview). In the browser, the main path was done with three people signed in at once: 18 of 18 checks.

## Faults found and repaired

- The overview always showed 0 verified closures, even with a closed road.
- A report that was already decided as "road open" still said that no decision was made.
- "This was already sent" was never shown, on the web and in the phone app.

## Limits

The only incidents RAAHI knows are those that its own users report. No official or city-wide source is connected.
