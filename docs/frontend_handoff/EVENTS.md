# Live events

Made by `scripts/make_handoff.py`. Examples are from one SIMULATED run.

## Connect

```ts
const ws = new WebSocket("ws://127.0.0.1:8000/api/live");
ws.onopen = () => ws.send(JSON.stringify({ token, after: lastId })); // lastId: the newest event id you have; leave it out the first time
ws.onmessage = (m) => { const e: LiveMessage = JSON.parse(m.data); /* ... */ };
```

1. The first answer is `hello`. Then only new events come (or all after `after`).
2. A `ping` comes every 5 seconds. Nothing for 12 seconds means that the connection is lost: say so on the screen and connect again with `after`.
3. If the server closes with code 1008, the token is no longer good: go to sign in.
4. **After any event with a `case_id`, load the case again** (`GET /api/cases/{case_id}`). Events say that something changed; the case says how things are now. A 404 means that the case is no longer yours.
5. `urgent: true` needs a sound. Speak `text.en` or `text.hi` with the browser's own voice (`speechSynthesis`).
6. Events for the authority have no `case_id`, only `data.alert_id`: load `GET /api/alerts/{alert_id}`.

## All events

| event | who gets it | when | urgent |
|---|---|---|---|
| `referral_received` | sending_hospital, receiving_hospital, ambulance_service | a referral is sent. After a hospital change, only the new hospital gets it | yes |
| `hospital_reminder` | receiving_hospital | the hospital has not answered in 2 minutes (setting), and again every 2 minutes, at most 5 times | yes |
| `hospital_no_answer` | sending_hospital | together with each reminder | yes |
| `hospital_accepted` | sending_hospital, ambulance_service, driver | the hospital accepts |  |
| `hospital_accepted_with_limits` | sending_hospital, ambulance_service, driver | the hospital accepts with limits. Read them in `hospital_answer.limits` |  |
| `hospital_declined` | sending_hospital, ambulance_service, driver | the hospital declines | yes |
| `hospital_changed` | driver, ambulance_service, sending_hospital | the sender chooses another hospital. **The driver's screen must speak this at once** and ask for a new map link | yes |
| `request_withdrawn` | receiving_hospital | the sender moved the patient to another hospital. Take the case off the screen |  |
| `job_assigned` | driver | an ambulance is assigned. Sound and voice | yes |
| `job_withdrawn` | driver | another ambulance took over. Take the case off the screen | yes |
| `ambulance_assigned` | sending_hospital, receiving_hospital, ambulance_service | an ambulance is assigned |  |
| `step_done` | sending_hospital, receiving_hospital, ambulance_service, driver | the driver taps a step. `data.step` says which |  |
| `equipment_warning` | ambulance_service | the equipment check found something missing |  |
| `help_needed` | ambulance_service, sending_hospital | the driver taps "Need help" | yes |
| `help_seen` | driver | the ambulance service saw the call for help |  |
| `ambulance_left` | receiving_hospital, sending_hospital | the ambulance leaves for the hospital |  |
| `ambulance_near` | receiving_hospital, sending_hospital | the estimate falls to 10, then 5 minutes: `data.within`. A short trip sends only the 5 |  |
| `ambulance_arrived` | receiving_hospital, sending_hospital | the driver taps "Reached hospital" |  |
| `readiness_changed` | driver, sending_hospital, receiving_hospital | a checklist item changes and something is still missing: `data.missing` |  |
| `hospital_ready` | driver, sending_hospital, receiving_hospital | everything on the checklist is ready |  |
| `emergency_started` | authority | a critical patient is on board. The authority gets this before anybody else. No patient details | yes |
| `emergency_updated` | authority | the hospital changed, so the route did too |  |
| `emergency_ended` | authority | the ambulance arrived, the case was cancelled, or the ambulance was replaced |  |
| `authority_acknowledged` | driver, ambulance_service | the authority acknowledges |  |
| `authority_clearing` | driver, ambulance_service | the authority says that it is clearing the way |  |
| `public_alerts_changed` | authority, ambulance_service | the authority approves, pauses, resumes or stops the public alerts: `data.state` |  |
| `public_approval_needed` | authority | the destination changed after the approval. Nothing goes out until the authority approves again | yes |
| `public_alert_started` | authority, ambulance_service, driver | a small area ahead is warned. It comes several times in a trip. SIMULATED: nobody is called or messaged |  |
| `public_alert_ended` | authority, ambulance_service, driver | the area is over: `data.public_alert.end_reason` says why (passed, left our estimated route, paused, stopped, destination changed, position lost, too long) |  |
| `basic_ambulance_assigned` | sending_hospital, receiving_hospital | a basic ambulance is coming though an advanced one was asked for. `data.missing_equipment` | yes |
| `handover_reminder` | receiving_hospital | the hospital has not confirmed 5 minutes after the driver's "Handover done" (setting), and again every 5 minutes | yes |
| `patient_received` | sending_hospital, ambulance_service, receiving_hospital | the hospital taps "Patient received" |  |
| `patient_not_arrived` | ambulance_service, sending_hospital, receiving_hospital | the hospital says that the patient has not arrived. **Show this very clearly** | yes |
| `case_closed` | sending_hospital, receiving_hospital, ambulance_service, driver | both the driver and the hospital have tapped |  |
| `case_closed_unconfirmed` | sending_hospital, receiving_hospital, ambulance_service, driver | the hospital has not confirmed for 30 minutes (setting) |  |
| `case_cancelled` | sending_hospital, receiving_hospital, ambulance_service, driver | the sender cancels | yes |
| `position` | everybody on the case, and the authority | about once a second while new positions come in | |
| `hello`, `ping` | everybody | see above | |

`position` is not kept: it is not in `GET /api/events` and has no `id`. The authority gets `alert_id` in place of `case_id`.

## Examples

### hello

```json
{
  "type": "hello",
  "last_id": 0
}
```

### ping

```json
{
  "type": "ping"
}
```

### position

```json
{
  "type": "position",
  "case_id": "ExPsDlW3Oi0r",
  "position": {
    "lat": 28.593,
    "lon": 77.23,
    "at": "2026-12-27T09:23:03.832557+00:00",
    "age_s": 0,
    "stale": false,
    "simulated": false
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
    "minutes": 9.7,
    "minutes_low": 7.5,
    "minutes_high": 13.0,
    "distance_m": 3249,
    "arrive_at": "2026-12-27T09:32:43.438514+00:00",
    "calculated_at": "2026-12-27T09:23:03.370822+00:00",
    "method": "road_map",
    "speed_sources": {
      "road_type_median": 1.0
    },
    "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
    "live_bus_age_min": null,
    "bus_data_until": "2026-12-23T16:00:00+00:00",
    "bus_data_age_h": 89.4,
    "to": "pickup"
  }
}
```

### referral_received

```json
{
  "id": 1,
  "type": "referral_received",
  "at": "2026-12-27T09:22:57.940884+00:00",
  "urgent": true,
  "text": {
    "en": "New Critical transfer request, patient P-3W7TG.",
    "hi": "नया ट्रांसफ़र अनुरोध (अति गंभीर), मरीज़ P-3W7TG।"
  },
  "data": {
    "priority": "critical"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### hospital_reminder

```json
{
  "id": 2,
  "type": "hospital_reminder",
  "at": "2026-12-27T09:23:01.622158+00:00",
  "urgent": true,
  "text": {
    "en": "Please answer: patient P-3W7TG is waiting.",
    "hi": "कृपया जवाब दें: मरीज़ P-3W7TG इंतज़ार में है।"
  },
  "data": {
    "reminders": 1
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### hospital_no_answer

```json
{
  "id": 3,
  "type": "hospital_no_answer",
  "at": "2026-12-27T09:23:01.622158+00:00",
  "urgent": true,
  "text": {
    "en": "Demo South Hospital (fictional) has not answered yet. You can wait or choose another hospital.",
    "hi": "Demo South Hospital (fictional) ने अभी जवाब नहीं दिया। आप इंतज़ार करें या दूसरा अस्पताल चुनें।"
  },
  "data": {
    "reminders": 1
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### hospital_accepted

```json
{
  "id": 2,
  "type": "hospital_accepted",
  "at": "2026-12-27T09:22:56.651754+00:00",
  "urgent": false,
  "text": {
    "en": "Demo East Heart Centre (fictional) accepted the patient.",
    "hi": "Demo East Heart Centre (fictional) ने मरीज़ को स्वीकार किया।"
  },
  "data": {},
  "simulated": true,
  "case_id": "Kh7JgUs8KiNg"
}
```

### hospital_accepted_with_limits

```json
{
  "id": 12,
  "type": "hospital_accepted_with_limits",
  "at": "2026-12-27T09:23:03.672730+00:00",
  "urgent": false,
  "text": {
    "en": "Demo East Heart Centre (fictional) accepted with limits. Read them.",
    "hi": "Demo East Heart Centre (fictional) ने सीमाओं के साथ स्वीकार किया। उन्हें पढ़ें।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### hospital_declined

```json
{
  "id": 9,
  "type": "hospital_declined",
  "at": "2026-12-27T09:23:02.643857+00:00",
  "urgent": true,
  "text": {
    "en": "Demo South Hospital (fictional) cannot take the patient. Another hospital is being chosen.",
    "hi": "Demo South Hospital (fictional) मरीज़ को नहीं ले सकता। दूसरा अस्पताल चुना जा रहा है।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### hospital_changed

```json
{
  "id": 10,
  "type": "hospital_changed",
  "at": "2026-12-27T09:23:03.359820+00:00",
  "urgent": true,
  "text": {
    "en": "The hospital has changed. Go to Demo East Heart Centre (fictional).",
    "hi": "अस्पताल बदल गया है। Demo East Heart Centre (fictional) जाएँ।"
  },
  "data": {
    "hospital_id": "demo-east"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### request_withdrawn

```json
{
  "id": 17,
  "type": "request_withdrawn",
  "at": "2026-12-27T09:22:58.065988+00:00",
  "urgent": false,
  "text": {
    "en": "Patient P-BP92S is no longer coming to your hospital.",
    "hi": "मरीज़ P-BP92S अब आपके अस्पताल नहीं आ रहा।"
  },
  "data": {},
  "simulated": true,
  "case_id": "loc_BBFTTZFQ"
}
```

### job_assigned

```json
{
  "id": 4,
  "type": "job_assigned",
  "at": "2026-12-27T09:23:02.194602+00:00",
  "urgent": true,
  "text": {
    "en": "New job. Pick up from Demo North Clinic (fictional).",
    "hi": "नया काम। Demo North Clinic (fictional) से मरीज़ को लें।"
  },
  "data": {
    "priority": "critical"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### job_withdrawn

This one did not occur in the example run. It has the same fields as the others; the text is made from:

```json
{
  "en": "This job was given to another ambulance.",
  "hi": "यह काम दूसरी एम्बुलेंस को दिया गया।"
}
```

### ambulance_assigned

```json
{
  "id": 5,
  "type": "ambulance_assigned",
  "at": "2026-12-27T09:23:02.194602+00:00",
  "urgent": false,
  "text": {
    "en": "Ambulance AMB-01 is assigned.",
    "hi": "एम्बुलेंस AMB-01 तय हुई।"
  },
  "data": {
    "ambulance_id": "AMB-01"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### step_done

```json
{
  "id": 8,
  "type": "step_done",
  "at": "2026-12-27T09:23:02.628759+00:00",
  "urgent": false,
  "text": {
    "en": "The driver accepted the job.",
    "hi": "चालक ने काम स्वीकार किया।"
  },
  "data": {
    "step": "accepted"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### equipment_warning

```json
{
  "id": 13,
  "type": "equipment_warning",
  "at": "2026-12-27T09:23:03.689930+00:00",
  "urgent": false,
  "text": {
    "en": "Ambulance AMB-01: missing Heart monitor.",
    "hi": "एम्बुलेंस AMB-01: हार्ट मॉनिटर नहीं है।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### help_needed

```json
{
  "id": 15,
  "type": "help_needed",
  "at": "2026-12-27T09:23:03.843910+00:00",
  "urgent": true,
  "text": {
    "en": "Ambulance AMB-01 needs help: Road blocked.",
    "hi": "एम्बुलेंस AMB-01 को मदद चाहिए: रास्ता बंद।"
  },
  "data": {
    "kind": "blocked"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### help_seen

```json
{
  "id": 16,
  "type": "help_seen",
  "at": "2026-12-27T09:23:04.154566+00:00",
  "urgent": false,
  "text": {
    "en": "The ambulance service has seen your call for help.",
    "hi": "एम्बुलेंस सेवा ने आपकी मदद की माँग देख ली है।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### ambulance_left

```json
{
  "id": 23,
  "type": "ambulance_left",
  "at": "2026-12-27T09:23:04.952191+00:00",
  "urgent": false,
  "text": {
    "en": "The ambulance has left. About 14 minutes (estimate).",
    "hi": "एम्बुलेंस निकल गई है। लगभग 14 मिनट (अनुमान)।"
  },
  "data": {
    "minutes": 13.8
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### ambulance_near

```json
{
  "id": 49,
  "type": "ambulance_near",
  "at": "2026-12-27T09:23:22.738087+00:00",
  "urgent": false,
  "text": {
    "en": "The ambulance is about 10 minutes away (estimate).",
    "hi": "एम्बुलेंस लगभग 10 मिनट दूर है (अनुमान)।"
  },
  "data": {
    "within": 10,
    "minutes": 9.7
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### ambulance_arrived

```json
{
  "id": 64,
  "type": "ambulance_arrived",
  "at": "2026-12-27T09:23:42.009366+00:00",
  "urgent": false,
  "text": {
    "en": "The ambulance has arrived.",
    "hi": "एम्बुलेंस पहुँच गई है।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### readiness_changed

```json
{
  "id": 28,
  "type": "readiness_changed",
  "at": "2026-12-27T09:23:05.659601+00:00",
  "urgent": false,
  "text": {
    "en": "Demo East Heart Centre (fictional) is still arranging: ICU bed, Cath lab, Oxygen, Entry gate.",
    "hi": "Demo East Heart Centre (fictional) में अभी तैयारी बाकी: आईसीयू बेड, कैथ लैब, ऑक्सीजन, प्रवेश द्वार।"
  },
  "data": {
    "ready": false,
    "missing": [
      "icu_bed",
      "cath_lab",
      "oxygen",
      "entry_gate"
    ],
    "missing_text": [
      {
        "en": "ICU bed",
        "hi": "आईसीयू बेड"
      },
      {
        "en": "Cath lab",
        "hi": "कैथ लैब"
      },
      {
        "en": "Oxygen",
        "hi": "ऑक्सीजन"
      },
      {
        "en": "Entry gate",
        "hi": "प्रवेश द्वार"
      }
    ],
    "entry_gate": "Gate 1, Ambulance bay"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### hospital_ready

```json
{
  "id": 32,
  "type": "hospital_ready",
  "at": "2026-12-27T09:23:06.004118+00:00",
  "urgent": false,
  "text": {
    "en": "Demo East Heart Centre (fictional) is ready. Use Gate 1, Ambulance bay.",
    "hi": "Demo East Heart Centre (fictional) तैयार है। Gate 1, Ambulance bay से आएँ।"
  },
  "data": {
    "ready": true,
    "missing": [],
    "missing_text": [],
    "entry_gate": "Gate 1, Ambulance bay"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### emergency_started

```json
{
  "id": 18,
  "type": "emergency_started",
  "at": "2026-12-27T09:23:04.300462+00:00",
  "urgent": true,
  "text": {
    "en": "Ambulance AMB-01 is carrying a critical patient, heading south.",
    "hi": "एम्बुलेंस AMB-01 में अति गंभीर मरीज़ है, दिशा दक्षिण।"
  },
  "data": {
    "alert_id": "A-rPWAxB03fsM"
  },
  "simulated": true
}
```

### emergency_updated

```json
{
  "id": 22,
  "type": "emergency_updated",
  "at": "2026-12-27T09:22:58.065988+00:00",
  "urgent": false,
  "text": {
    "en": "Ambulance AMB-02: the route has changed, now heading south-east.",
    "hi": "एम्बुलेंस AMB-02: रास्ता बदला, अब दिशा दक्षिण-पूर्व।"
  },
  "data": {
    "alert_id": "A--VxONC86qjQ"
  },
  "simulated": true
}
```

### emergency_ended

```json
{
  "id": 65,
  "type": "emergency_ended",
  "at": "2026-12-27T09:23:42.009366+00:00",
  "urgent": false,
  "text": {
    "en": "Ambulance AMB-01: the emergency is over.",
    "hi": "एम्बुलेंस AMB-01: आपात स्थिति समाप्त।"
  },
  "data": {
    "alert_id": "A-rPWAxB03fsM"
  },
  "simulated": true
}
```

### authority_acknowledged

```json
{
  "id": 20,
  "type": "authority_acknowledged",
  "at": "2026-12-27T09:23:04.620336+00:00",
  "urgent": false,
  "text": {
    "en": "Traffic police have seen the emergency.",
    "hi": "ट्रैफ़िक पुलिस ने सूचना देख ली है।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### authority_clearing

```json
{
  "id": 21,
  "type": "authority_clearing",
  "at": "2026-12-27T09:23:04.837607+00:00",
  "urgent": false,
  "text": {
    "en": "Traffic police say they are clearing the way. Keep driving with care.",
    "hi": "ट्रैफ़िक पुलिस रास्ता साफ़ करा रही है। सावधानी से चलाएँ।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### public_alerts_changed

```json
{
  "id": 25,
  "type": "public_alerts_changed",
  "at": "2026-12-27T09:23:05.331797+00:00",
  "urgent": false,
  "text": {
    "en": "SIMULATED public alerts for ambulance AMB-01: approved for this trip.",
    "hi": "एम्बुलेंस AMB-01 की नकली (SIMULATED) सार्वजनिक सूचनाएँ: इस यात्रा के लिए मंज़ूर।"
  },
  "data": {
    "state": "approved"
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### public_approval_needed

```json
{
  "id": 23,
  "type": "public_approval_needed",
  "at": "2026-12-27T09:22:58.065988+00:00",
  "urgent": true,
  "text": {
    "en": "Ambulance AMB-02 has a new destination. Approve the SIMULATED public alerts again.",
    "hi": "एम्बुलेंस AMB-02 की मंज़िल बदल गई। नकली (SIMULATED) सार्वजनिक सूचनाओं की फिर से मंज़ूरी दें।"
  },
  "data": {
    "alert_id": "A--VxONC86qjQ"
  },
  "simulated": true
}
```

### public_alert_started

```json
{
  "id": 27,
  "type": "public_alert_started",
  "at": "2026-12-27T09:23:05.331797+00:00",
  "urgent": false,
  "text": {
    "en": "SIMULATED public alert started on Max Mueller Marg.",
    "hi": "Max Mueller Marg पर नकली (SIMULATED) सार्वजनिक सूचना शुरू।"
  },
  "data": {
    "public_alert": {
      "id": "PA-YToKBg5M",
      "state": "active",
      "simulated": true,
      "label": "SIMULATED",
      "road": "Max Mueller Marg",
      "area": {
        "lat": 28.59545,
        "lon": 77.22343,
        "radius_m": 300
      },
      "text": {
        "en": "Ambulance coming on Max Mueller Marg. Please keep left and give way.",
        "hi": "Max Mueller Marg पर एम्बुलेंस आ रही है। कृपया बाईं ओर रहें और रास्ता दें।"
      },
      "approved_by": "authority",
      "started_at": "2026-12-27T09:23:05.331797+00:00",
      "ended_at": null,
      "end_reason": null,
      "sent": {
        "channel": "SIMULATED",
        "simulated": true,
        "people_reached": 0
      }
    }
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### public_alert_ended

```json
{
  "id": 34,
  "type": "public_alert_ended",
  "at": "2026-12-27T09:23:13.636452+00:00",
  "urgent": false,
  "text": {
    "en": "SIMULATED public alert ended on Max Mueller Marg.",
    "hi": "Max Mueller Marg पर नकली (SIMULATED) सार्वजनिक सूचना समाप्त।"
  },
  "data": {
    "public_alert": {
      "id": "PA-YToKBg5M",
      "state": "ended",
      "simulated": true,
      "label": "SIMULATED",
      "road": "Max Mueller Marg",
      "area": {
        "lat": 28.59545,
        "lon": 77.22343,
        "radius_m": 300
      },
      "text": {
        "en": "Ambulance coming on Max Mueller Marg. Please keep left and give way.",
        "hi": "Max Mueller Marg पर एम्बुलेंस आ रही है। कृपया बाईं ओर रहें और रास्ता दें।"
      },
      "approved_by": "authority",
      "started_at": "2026-12-27T09:23:05.331797+00:00",
      "ended_at": "2026-12-27T09:23:13.636452+00:00",
      "end_reason": "the ambulance has passed",
      "sent": {
        "channel": "SIMULATED",
        "simulated": true,
        "people_reached": 0
      },
      "nearest_m": 1
    }
  },
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### basic_ambulance_assigned

```json
{
  "id": 4,
  "type": "basic_ambulance_assigned",
  "at": "2026-12-27T09:22:56.638841+00:00",
  "urgent": true,
  "text": {
    "en": "Basic ambulance AMB-02 is coming, though an advanced one was asked for. Missing: Heart monitor, Ventilator.",
    "hi": "एडवांस्ड की जगह बेसिक एम्बुलेंस AMB-02 आ रही है। इसमें नहीं है: हार्ट मॉनिटर, वेंटिलेटर।"
  },
  "data": {
    "missing_equipment": [
      "monitor",
      "ventilator"
    ]
  },
  "simulated": true,
  "case_id": "loc_BBFTTZFQ"
}
```

### handover_reminder

```json
{
  "id": 47,
  "type": "handover_reminder",
  "at": "2026-12-27T09:23:10.565195+00:00",
  "urgent": true,
  "text": {
    "en": "Has patient P-KJTG2 arrived? Please tap Patient received.",
    "hi": "क्या मरीज़ P-KJTG2 पहुँच गया? कृपया ‘मरीज़ मिल गया’ दबाएँ।"
  },
  "data": {
    "reminders": 1
  },
  "simulated": true,
  "case_id": "ShDNfO0ZisHw"
}
```

### patient_received

```json
{
  "id": 67,
  "type": "patient_received",
  "at": "2026-12-27T09:23:42.168280+00:00",
  "urgent": false,
  "text": {
    "en": "Demo East Heart Centre (fictional) confirms: patient P-3W7TG was received.",
    "hi": "Demo East Heart Centre (fictional) ने पुष्टि की: मरीज़ P-3W7TG मिल गया।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### patient_not_arrived

```json
{
  "id": 27,
  "type": "patient_not_arrived",
  "at": "2026-12-27T09:22:57.984758+00:00",
  "urgent": true,
  "text": {
    "en": "Demo South Hospital (fictional) says patient P-S4YWJ has NOT arrived. Call ambulance AMB-01 now.",
    "hi": "Demo South Hospital (fictional) के अनुसार मरीज़ P-S4YWJ नहीं पहुँचा। एम्बुलेंस AMB-01 से तुरंत बात करें।"
  },
  "data": {
    "ambulance_id": "AMB-01"
  },
  "simulated": true,
  "case_id": "6-pbRpkawSSG"
}
```

### case_closed

```json
{
  "id": 68,
  "type": "case_closed",
  "at": "2026-12-27T09:23:42.168280+00:00",
  "urgent": false,
  "text": {
    "en": "Transfer finished for patient P-3W7TG.",
    "hi": "मरीज़ P-3W7TG का ट्रांसफ़र पूरा हुआ।"
  },
  "data": {},
  "simulated": true,
  "case_id": "ExPsDlW3Oi0r"
}
```

### case_closed_unconfirmed

```json
{
  "id": 30,
  "type": "case_closed_unconfirmed",
  "at": "2026-12-27T09:23:06.555884+00:00",
  "urgent": false,
  "text": {
    "en": "Patient P-NRA35: closed, not confirmed by hospital.",
    "hi": "मरीज़ P-NRA35: केस बंद, अस्पताल ने पुष्टि नहीं की।"
  },
  "data": {},
  "simulated": true,
  "case_id": "Kh7JgUs8KiNg"
}
```

### case_cancelled

```json
{
  "id": 7,
  "type": "case_cancelled",
  "at": "2026-12-27T09:23:02.611399+00:00",
  "urgent": true,
  "text": {
    "en": "The transfer was cancelled.",
    "hi": "ट्रांसफ़र रद्द किया गया।"
  },
  "data": {},
  "simulated": true,
  "case_id": "4coNU76HpyJ3"
}
```
