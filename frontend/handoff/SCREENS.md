# Screens

What each user needs. The look is up to you. Every case has `next_action`: the one thing this user should do now, or
`null` when it is somebody else's turn. Show that first.

All users: sign in with `POST /api/login`, then `GET /api/me`, `GET /api/options`, and connect to `/api/live`.

Beside every field that a person types in, show the text from `text_help` in `/api/options`:
"Do not type the patient's name, phone number or address." (`form` and `field` say where it belongs.)

Everywhere:

- **Never show an old position as live.** `position.stale` = true: grey, with its age ("last seen 5 minutes ago"), and the arrival
  time marked "not live" (`eta.live_position` = false).
- After a lost connection: say so, connect again with `after`, load the open case again. Events with `missed: true` get one sound
  at most, all together.

## 1. Sending hospital (user `sender`, computer)

| screen | main button | calls |
|---|---|---|
| New referral: a short form | **Send** | `POST /api/hospitals/shortlist` for the hospital list, then `POST /api/cases` |
| ... optional "Fill from note" | Fill | `POST /api/referrals/note-readings`, then `GET /api/referrals/note-readings/{reading_id}` each second |
| Case, waiting for the answer | none: show who is waited for | `GET /api/cases/{case_id}` |
| Case, `next_action` = `choose_another_hospital` | **Choose another hospital** | shortlist with `case_id`, then `POST /api/cases/{case_id}/hospital` |
| Case, under way: driver's step, arrival, what the hospital still misses | none | the case and live events |
| Case, `check_not_arrived`: the hospital says that the patient is not there | none: show it large, with the ambulance | the case; Cancel ends it by hand |
| Case, `waiting_for_confirmation` | none: "Waiting for the hospital to confirm" | the case |
| Finished: timeline, both handover times, slowest step | none | `GET /api/cases/{case_id}/timeline` |
| Averages | none | `GET /api/times` |

**While the AI reads** (mostly 3 to 5 seconds, at most 45). The form stays open: never cover it or lock it.

1. "Fill" sends the note, with the fields that staff have already touched as `typed`. The answer `reading` comes at once.
2. Show "AI is reading the note... 6 s" (`seconds`) beside the note. Ask again every second, with all touched fields in `typed`.
3. A field is touched from the first key or click in it, and stays touched, also if it is emptied again.
4. On `ready`, fill in `fields`, but look once more at the touched ones, because staff may have typed since your last question:

   ```ts
   for (const [name, f] of Object.entries(reading.fields ?? {}))
     if (!touched.has(name) && f.known) setField(name, f.value);   // never over what a person typed
   ```

5. Show `not_filled` beside the field that staff typed in, such as "The AI also found: Ventilator", with a small Add button. Never add it by itself.
6. On `off`, or no answer after 45 seconds: "AI could not read this note", and staff go on by hand. Sending the form never waits for the AI.

**What is needed: taking one away must be easy.** The AI may list one need too many. Show each need as a chip with a large **×** (at least 44 px): one tap, no
question, and an "Undo" for a few seconds. When `other` goes, empty `other_need` too. After a change ask for the hospital list again. What you send in `needs` is
exactly what the hospital sees; an empty list is allowed. Once the referral is sent, needs cannot be changed: cancel it and send a new one.

**Fields filled by AI.** Beside each one show "Filled by AI" and its `check`:

- `please_check`: a clear mark, "Please check", and the cause from `why`: `medical` "Medical need: always check", `not_found` "The AI
  found nothing. Read the note", `not_in_note` "The AI's words are not in the note, so it was left empty", `unclear` "The note is not clear here",
  `orders_in_note` "Check everything: this note has unusual sentences".
- `sure`: a quiet mark, "Found in the note". Do not write "correct" or show a percentage: it was tested on very few notes, and "sure" was sometimes wrong.
- What is needed (`needs`) stays marked also when it is empty: a missed ventilator, oxygen, ICU bed or blood is the worst mistake.
- Keep the note visible beside the form. Never send by itself, and never tick "I have checked this" for the user (`staff_confirmed`).

Small button on an open case: Cancel, with a reason (`POST /api/cases/{case_id}/cancel`).
On `hospital_no_answer`, show a warning with "Wait" and "Choose another hospital" (that needs a `reason`).

## 2. Ambulance service (user `dispatcher`, computer)

| screen | main button | calls |
|---|---|---|
| List of open cases, new ones first | open the case | `GET /api/cases?status=open` |
| Case, `assign_ambulance` | **Assign** on one ambulance | `GET /api/cases/{case_id}/ambulances`, `POST /api/cases/{case_id}/assign` |
| ... the chosen one has `right_type: false` | **Confirm basic ambulance**, with a short reason; show `missing_equipment` | `assign` with `basic_reason` |
| Case, `check_not_arrived` | none: show it large, call the crew | the case |
| Case, `answer_help` | **I have seen it** | `POST /api/cases/{case_id}/help/seen` |
| Case, `free_ambulance`: the hospital has the patient, the driver has not tapped | **Free the ambulance**, with a short reason. Above it: "Call the crew first. They may still be busy." | `POST .../free-ambulance` |
| Case, under way: map, step, arrival | none; small: Replace ambulance | live `position`; `assign` with a `reason` |
| Handed over, not yet confirmed | none | `GET /api/cases?status=waiting_for_confirmation` |
| All ambulances | none | `GET /api/ambulances` |

Two people can assign at once: on 409, load the free ambulances again.

## 3. Driver (user `driver`, phone, very large buttons)

One main button at a time. Its name comes from `next_step`; its label from `driver_steps` in `/api/options`.

| `next_step` | main button | calls |
|---|---|---|
| `accepted` | **Accept** (sound and voice when `job_assigned` comes) | `POST /api/cases/{case_id}/steps` |
| `started` | **Start**. Beside it the equipment check, which never blocks | `steps`; `POST .../equipment-check` |
| `reached_patient` | **Reached patient**; second: Navigate | `steps`; `GET .../navigation`, then open the link |
| `patient_on_board` | **Patient on board** | `steps` |
| `on_the_way` | **Navigate**: does both | `steps` with `on_the_way`, then `GET .../navigation` and open the link |
| `reached_hospital` | **Reached hospital**; second: Navigate again. Show the gate and what is missing | `steps` |
| `handover_done` | **Handover done**. Then the trip is over: stop sending the position, go back to waiting for a job | `steps` |

The driver does not wait for the hospital's confirmation. For the job list use `GET /api/cases?status=open`.

- Always there: **Need help**, one tap (`POST .../help` with `{}`).
- `next_action` = `wait_for_hospital`: the hospital declined. No button; say so by voice. `hospital_changed` ends it.
- `driver_handover_reminder`: speak it and show **Handover done** large. `ambulance_freed`: the trip is over, go back to waiting for a job.
- No typing. While driving, send the position every 3 to 5 seconds (`navigator.geolocation.watchPosition`),
  with `age_s` = `(Date.now() - position.timestamp) / 1000` and `seq` = `position.timestamp`. A phone
  browser may stop doing so while Google Maps is in front: when your page comes back, send the newest
  one at once, and only that one.
- Browsers open a link only directly after a tap: open the window first (`const w = window.open()`), then set
  `w.location` when the answer comes.

## 4. Receiving hospital (users `receiver`, `receiver2`, computer)

| screen | main button | calls |
|---|---|---|
| Case, `answer_referral` | **Accept**; also: Accept with limits, Decline | `POST /api/cases/{case_id}/answer` |
| Case, `get_ready`: checklist | next state of each item: Arranging, Ready | `POST .../checklist/{item_id}`, `POST .../gate` |
| Ambulance on a map, arrival estimate | none | live `position`, `ambulance_left`, `ambulance_near`, `ambulance_arrived` |
| Case, `confirm_received`, after the driver's "Handover done". Also before it, if the ambulance came before this hospital had answered | **Patient received**; also, only once `status` is `waiting_for_confirmation`: Patient has not arrived | `POST .../received`; `POST .../not-arrived` |
| Case, `closed_unconfirmed` | small: Patient received (adds it to the record), Patient has not arrived | the same two |

`basic_ambulance_assigned`: show the hospital which equipment the ambulance does not have (`basic_for_advanced` on the case).

## 5. Authority, traffic police (user `authority`, computer)

| screen | main button | calls |
|---|---|---|
| Running emergencies | open one | `GET /api/alerts` |
| Emergency, `state` = `informed` | **Acknowledge** | `POST /api/alerts/{alert_id}/action` `acknowledge` |
| ... `acknowledged` | **We are clearing the way** | `clearing` |
| `public_approval.state` = `not_approved` | **Approve public alerts for this trip** | `approve_public` |
| ... `needs_approval`: the destination changed | **Approve again** | `approve_public` |
| ... `approved` | **Pause**; second: Stop. Show the `active` area on the map and move it on `public_alert_moved`; none yet: "waiting until the ambulance drives" | `pause_public`, `stop_public` |
| ... `paused` | **Go on**; second: Stop | `resume_public`, `stop_public` |
| ... `stopped` | small: Approve again | `approve_public` |
| Phone preview: how the call and message would look and sound for the `active` area | none | `public[].text`, with the label SIMULATED |

## Trying it alone

Sign in as `sender` in one window and `dispatcher` in another (use separate browser profiles or keep the token in
`sessionStorage`). Send a referral, assign AMB-01, then call
`POST /api/demo/cases/{case_id}/drive` with `{"action": "start", "speed": 15, "auto_steps": true}` as `dispatcher`:
the ambulance drives and the driver's buttons press themselves. At the end, tap "Patient received" as `receiver`.
