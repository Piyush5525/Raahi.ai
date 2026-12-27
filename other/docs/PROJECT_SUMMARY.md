# Raahi.ai: project summary

*27 December 2026. A student prototype. It has never been used with a real patient, ambulance or hospital.*

## The problem

When a small hospital cannot treat a patient, the patient must move to a bigger one. Much of the lost time is not driving. It is phone
calls: finding a hospital that has a bed, finding a free ambulance, and preparing the bed only when the patient is already at the gate.

**Our idea:** put everybody on one shared case, so that these things happen at the same time and not one after the other. Google Maps
does the navigation. Raahi.ai does the coordination.

## How it works

1. The sending hospital fills in one short form. AI can fill in parts of it from a typed note in English, Hindi or Hinglish.
2. The receiving hospital and the ambulance service are told at the same moment.
3. The hospital accepts, accepts with limits, or declines. Meanwhile the service assigns an ambulance.
4. The driver taps one large button at each step, from "Accepted" to "Handover done".
5. The hospital prepares from a checklist (ICU bed, blood, gate) while the ambulance is on the way, and is told at 10 and 5 minutes before arrival.
6. For a critical patient the traffic police are told. With their approval, a small area ahead of the ambulance gets an alert.
7. Driver and hospital both confirm the handover. A timeline then shows which step was slowest.

## The five users

| user | what they do |
|---|---|
| Sending hospital | sends the referral, chooses the receiving hospital |
| Ambulance service | assigns an ambulance, answers calls for help |
| Driver | taps the steps, opens Google Maps, can ask for help |
| Receiving hospital | accepts or declines, prepares, confirms the patient |
| Traffic police (authority) | clear the way, approve or stop public alerts |

Each user sees only what they need. The police see no patient details. The app asks for a patient code, never a name, phone number or address.

## What is real and what is simulated

| real (built and working) | simulated or missing |
|---|---|
| The backend: rules, sign in, live updates, reminders, record of every action | All patients, hospitals, beds and ambulances are fictional |
| The AI model, running on our own laptop; no note is sent to the internet | All notes that tested it are made up |
| The road map (OpenStreetMap) and a short recording of Delhi bus speeds, used to estimate arrival | Arrival times are **estimates, never checked with an ambulance** |
| The alert rules: where, when, and only after approval | **Nobody is called or messaged.** Alerts are only shown inside the app |
| The transfer screens, built separately, joined to the backend | |

## Test results

- **1,538 automatic tests pass.** They cover access, wrong order of steps, two people acting at once, lost connection, restart, privacy and bad input.
- Three complete simulated transfers work from start to end: a normal one, one where the hospital forgets to confirm, and one with a basic ambulance.
- With 20 transfers at once no step was lost. The usual answer took about 0.03 seconds. The slowest took 1.1 to 2.0 seconds in four runs; our own limit is 3.
- Not tested: a real phone on the road, a real mobile network, real users.

## AI results, and their limits

The AI only fills in the form. It never diagnoses, sets the priority, chooses a hospital or sends anything. Staff check every field.
Medical needs are always marked "please check". Staff can type while the AI reads, and it never replaces what they typed.

| test notes (all made up) | right fields | dangerous mistakes |
|---|---|---|
| 30 notes, answers checked by a person | 173 of 180 (96%); simple keyword search: 164 | 0 |
| 20 unseen notes, after improving, not checked by a person | 106 of 120 (88%); keywords: 94 | 1: "platelets" not seen as blood |
| 15 new notes about blood, after mending that, not checked by a person | 89 of 90; keywords: 69 | 0 |
| 30 newer practice notes, **used for improving**, not checked by a person | 161 of 180 before, 172 of 180 after | 7 before, 0 after |

A dangerous mistake is a missed ventilator, oxygen, ICU bed or blood, or a wrong ambulance type.

**These numbers are not proof that it is safe.**

- There are too few notes. In the first test, even with no miss, the true miss rate could be as high as about 1 in 7.
- The same AI assistant wrote the notes and the program, so real notes will probably give worse results.
- The 15 notes test one topic only, and most of that result comes from fixed word rules, not from the AI model.
- The newest version was improved on the last 30 notes, so that result is not a fair test. 20 new unseen notes are written but not run yet.
- One reading now takes about 3 seconds; the slowest took about 6. At 20 seconds the app stops and staff fill in the form by hand.

## What is left

1. Test the joined screens with real users.
2. Try it on real phones, with GPS and a weak network.
3. Test the AI on 100 or more notes written by hospital staff, without patient details.
4. Have a person check the Hindi texts.
5. Measure how long transfers take today. **Until then we do not claim that Raahi.ai saves time.**
6. Before any real use: permission from hospitals and police, a legal and privacy review, a safe server, and a real alert service.
