# Checking the travel times with real drives

28 December 2026. For the people who drive and note.

**Never with a patient, never with the siren, and never while driving:** a passenger holds the phone. Follow the road signs, not RAAHI.

## One journey

1. Start the server and connect the phone (`PHONE_TESTING_GUIDE.md`). Sign in as `driver`.
2. Open **My account**, **Test journeys**.
3. Choose the hospital, tick that no patient is on board and that you agree, and press **Start journey**.
4. Drive normally. Keep the page open and the screen on.
5. At the hospital press **End journey**. If you stopped on the way for another reason, press **Stop, do not compare**.

## What is kept

Start, end, duration, RAAHI's estimated time, GPS accuracy, breaks in the GPS, and the largest distance from the route. **Not kept:** where you were, which hospital, any patient. Times of Google and Mapbox may not be stored under their terms, and in zero-cost mode they are not asked for at all. You can remove each of your journeys.

## When a journey counts

It was ended, the phone saw the destination, it was not very short, and the GPS was there for most of the time. The others stay in the list with the reason, and count in no average.

| Number | Meaning |
|---|---|
| Error | difference between estimated and real time, in minutes and in % of the real time |
| Mean and median error | over all valid journeys |
| GPS | share of the time with a position, and its accuracy |

Averages appear from **10 valid journeys**. "Which is better" needs two services with enough journeys each. In zero-cost mode there is only RAAHI's own time, so no winner can be named.

## A useful plan

Ten or more journeys: different hospitals, both directions, morning (9 to 11), noon and evening (18 to 20), on weekdays and once at a weekend. Ten journeys give a first idea, not proof.

**Real journeys recorded so far: 0.** The test journeys that were used to try the program were made up and are not in your database.
