# Hindi to check

Every Hindi text of the project, beside its English. **No person has checked any of it yet.** It was written by the AI.

How: read each row aloud. If it is right, put `ok` in the last column. If not, write the better Hindi there. Then tell the developer: the texts are changed in the code, not here.
Please look above all at the rows marked **!**: a driver hears them while driving, or somebody must act on them at once.

- Words in curly brackets, like `{hospital}`, are filled in by the program. Keep them exactly. They may be a name in English letters (hospital, road), so read the sentence with one in it.
- No sentence may promise a clear road or ask a driver to go faster.
- "SIMULATED" stays in English letters in the text, so that nobody takes a test alert for a real one.

# Part 1: the ambulance transfer (new)

## Spoken and shown messages

`{step}` in `step_done` is one of the sentences under "What the driver has done".

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 1 | `referral_received` **!** | New {priority} transfer request, patient {code}. | नया ट्रांसफ़र अनुरोध ({priority}), मरीज़ {code}। | |
| 2 | `hospital_reminder` **!** | Please answer: patient {code} is waiting. | कृपया जवाब दें: मरीज़ {code} इंतज़ार में है। | |
| 3 | `hospital_no_answer` **!** | {hospital} has not answered yet. You can wait or choose another hospital. | {hospital} ने अभी जवाब नहीं दिया। आप इंतज़ार करें या दूसरा अस्पताल चुनें। | |
| 4 | `hospital_accepted` **!** | {hospital} accepted the patient. | {hospital} ने मरीज़ को स्वीकार किया। | |
| 5 | `hospital_accepted_with_limits` | {hospital} accepted with limits. Read them. | {hospital} ने सीमाओं के साथ स्वीकार किया। उन्हें पढ़ें। | |
| 6 | `hospital_declined` **!** | {hospital} cannot take the patient. Another hospital is being chosen. | {hospital} मरीज़ को नहीं ले सकता। दूसरा अस्पताल चुना जा रहा है। | |
| 7 | `hospital_changed` **!** | The hospital has changed. Go to {hospital}. | अस्पताल बदल गया है। {hospital} जाएँ। | |
| 8 | `request_withdrawn` | Patient {code} is no longer coming to your hospital. | मरीज़ {code} अब आपके अस्पताल नहीं आ रहा। | |
| 9 | `job_assigned` **!** | New job. Pick up from {pickup}. | नया काम। {pickup} से मरीज़ को लें। | |
| 10 | `job_withdrawn` **!** | This job was given to another ambulance. | यह काम दूसरी एम्बुलेंस को दिया गया। | |
| 11 | `ambulance_assigned` | Ambulance {ambulance} is assigned. | एम्बुलेंस {ambulance} तय हुई। | |
| 12 | `step_done` | {step} | {step} | |
| 13 | `equipment_warning` | Ambulance {ambulance}: missing {items}. | एम्बुलेंस {ambulance}: {items} नहीं है। | |
| 14 | `help_needed` **!** | Ambulance {ambulance} needs help: {kind}. | एम्बुलेंस {ambulance} को मदद चाहिए: {kind}। | |
| 15 | `help_seen` **!** | The ambulance service has seen your call for help. | एम्बुलेंस सेवा ने आपकी मदद की माँग देख ली है। | |
| 16 | `ambulance_left` | The ambulance has left. About {minutes} minutes (estimate). | एम्बुलेंस निकल गई है। लगभग {minutes} मिनट (अनुमान)। | |
| 17 | `ambulance_near` | The ambulance is about {minutes} minutes away (estimate). | एम्बुलेंस लगभग {minutes} मिनट दूर है (अनुमान)। | |
| 18 | `ambulance_arrived` | The ambulance has arrived. | एम्बुलेंस पहुँच गई है। | |
| 19 | `readiness_changed` **!** | {hospital} is still arranging: {missing}. | {hospital} में अभी तैयारी बाकी: {missing}। | |
| 20 | `hospital_ready` **!** | {hospital} is ready. Use {gate}. | {hospital} तैयार है। {gate} से आएँ। | |
| 21 | `emergency_started` **!** | Ambulance {ambulance}: emergency, heading {direction}. | एम्बुलेंस {ambulance}: आपात स्थिति, दिशा {direction}। | |
| 22 | `emergency_updated` | Ambulance {ambulance}: the route has changed, now heading {direction}. | एम्बुलेंस {ambulance}: रास्ता बदला, अब दिशा {direction}। | |
| 23 | `emergency_ended` | Ambulance {ambulance}: the emergency is over. | एम्बुलेंस {ambulance}: आपात स्थिति समाप्त। | |
| 24 | `authority_acknowledged` | Traffic police have seen the emergency. | ट्रैफ़िक पुलिस ने सूचना देख ली है। | |
| 25 | `authority_clearing` **!** | Traffic police say they are clearing the way. Keep driving with care. | ट्रैफ़िक पुलिस रास्ता साफ़ करा रही है। सावधानी से चलाएँ। | |
| 26 | `public_alert_started` | SIMULATED public alert started on {road}. | {road} पर नकली (SIMULATED) सार्वजनिक सूचना शुरू। | |
| 27 | `public_alert_moved` | SIMULATED public alert moved on: {road}. | नकली (SIMULATED) सार्वजनिक सूचना आगे बढ़ी: {road}। | |
| 28 | `public_alert_ended` | SIMULATED public alert ended on {road}. | {road} पर नकली (SIMULATED) सार्वजनिक सूचना समाप्त। | |
| 29 | `handover_reminder` **!** | Has patient {code} arrived? Please tap Patient received. | क्या मरीज़ {code} पहुँच गया? कृपया ‘मरीज़ मिल गया’ दबाएँ। | |
| 30 | `driver_handover_reminder` **!** | The hospital has confirmed patient {code}. If you have finished, tap Handover done. | अस्पताल ने मरीज़ {code} की पुष्टि कर दी है। काम पूरा हो गया हो तो ‘मरीज़ सौंप दिया’ दबाएँ। | |
| 31 | `ambulance_still_busy` **!** | Ambulance {ambulance} is still marked busy, {minutes} minutes after the hospital confirmed the patient. Call the crew. If they have finished, free it. | अस्पताल की पुष्टि के {minutes} मिनट बाद भी एम्बुलेंस {ambulance} व्यस्त दिख रही है। चालक दल से बात करें। काम पूरा हो गया हो तो उसे खाली करें। | |
| 32 | `ambulance_freed` | The ambulance service marked ambulance {ambulance} as free. | एम्बुलेंस सेवा ने एम्बुलेंस {ambulance} को खाली कर दिया है। | |
| 33 | `patient_received` | {hospital} confirms: patient {code} was received. | {hospital} ने पुष्टि की: मरीज़ {code} मिल गया। | |
| 34 | `patient_not_arrived` **!** | {hospital} says patient {code} has NOT arrived. Call ambulance {ambulance} now. | {hospital} के अनुसार मरीज़ {code} नहीं पहुँचा। एम्बुलेंस {ambulance} से तुरंत बात करें। | |
| 35 | `case_closed_unconfirmed` | Patient {code}: closed, not confirmed by hospital. | मरीज़ {code}: केस बंद, अस्पताल ने पुष्टि नहीं की। | |
| 36 | `basic_ambulance_assigned` **!** | Basic ambulance {ambulance} is coming, though an advanced one was asked for. Missing: {items}. | एडवांस्ड की जगह बेसिक एम्बुलेंस {ambulance} आ रही है। इसमें नहीं है: {items}। | |
| 37 | `public_alerts_changed` | SIMULATED public alerts for ambulance {ambulance}: {state}. | एम्बुलेंस {ambulance} की नकली (SIMULATED) सार्वजनिक सूचनाएँ: {state}। | |
| 38 | `public_approval_needed` **!** | Ambulance {ambulance} has a new destination. Approve the SIMULATED public alerts again. | एम्बुलेंस {ambulance} की मंज़िल बदल गई। नकली (SIMULATED) सार्वजनिक सूचनाओं की फिर से मंज़ूरी दें। | |
| 39 | `case_closed` | Transfer finished for patient {code}. | मरीज़ {code} का ट्रांसफ़र पूरा हुआ। | |
| 40 | `case_cancelled` **!** | The transfer was cancelled. | ट्रांसफ़र रद्द किया गया। | |

## What the driver has done

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 41 | `accepted` | The driver accepted the job. | चालक ने काम स्वीकार किया। | |
| 42 | `started` | The ambulance started for the patient. | एम्बुलेंस मरीज़ के लिए निकली। | |
| 43 | `reached_patient` | The ambulance reached the patient. | एम्बुलेंस मरीज़ के पास पहुँची। | |
| 44 | `patient_on_board` | The patient is on board. | मरीज़ एम्बुलेंस में है। | |
| 45 | `on_the_way` | The ambulance left for the hospital. | एम्बुलेंस अस्पताल के लिए निकली। | |
| 46 | `reached_hospital` | The ambulance reached the hospital. | एम्बुलेंस अस्पताल पहुँची। | |
| 47 | `handover_done` | The driver handed the patient over. | चालक ने मरीज़ सौंप दिया। | |

## The driver's buttons

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 48 | `accepted` **!** | Accept | स्वीकार करें | |
| 49 | `started` **!** | Start | शुरू करें | |
| 50 | `reached_patient` **!** | Reached patient | मरीज़ के पास पहुँचे | |
| 51 | `patient_on_board` **!** | Patient on board | मरीज़ गाड़ी में | |
| 52 | `on_the_way` **!** | Leave for hospital | अस्पताल के लिए निकलें | |
| 53 | `reached_hospital` **!** | Reached hospital | अस्पताल पहुँचे | |
| 54 | `handover_done` **!** | Handover done | मरीज़ सौंप दिया | |

## Public alert, SIMULATED (phone preview)

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 55 | alert **!** | Ambulance coming on {road}. Please keep left and give way. | {road} पर एम्बुलेंस आ रही है। कृपया बाईं ओर रहें और रास्ता दें। | |
| 56 | road without a name | this road | इस सड़क | |
| 57 | `approved` | approved for this trip | इस यात्रा के लिए मंज़ूर | |
| 58 | `paused` | paused | रोकी गईं | |
| 59 | `stopped` | stopped | बंद | |

## Beside every typing field

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 60 | privacy **!** | Do not type the patient's name, phone number or address. | मरीज़ का नाम, फ़ोन नंबर या पता न लिखें। | |

## Priority

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 61 | `critical` | Critical | अति गंभीर | |
| 62 | `urgent` | Urgent | तत्काल | |
| 63 | `stable` | Stable | स्थिर | |

## What the patient needs, and the hospital's checklist

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 64 | `icu_bed` | ICU bed | आईसीयू बेड | |
| 65 | `ventilator` | Ventilator | वेंटिलेटर | |
| 66 | `oxygen` | Oxygen | ऑक्सीजन | |
| 67 | `blood` | Blood | खून | |
| 68 | `specialist` | Specialist doctor | विशेषज्ञ डॉक्टर | |
| 69 | `cath_lab` | Cath lab | कैथ लैब | |
| 70 | `operation_theatre` | Operation theatre | ऑपरेशन थिएटर | |
| 71 | `other` | Other | अन्य | |
| 72 | `entry_gate` | Entry gate | प्रवेश द्वार | |

## Age groups

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 73 | `newborn` | Newborn (under 28 days) | नवजात (28 दिन से कम) | |
| 74 | `child` | Child (under 12) | बच्चा (12 से कम) | |
| 75 | `teen` | 12 to 17 | 12 से 17 | |
| 76 | `adult` | 18 to 59 | 18 से 59 | |
| 77 | `senior` | 60 or older | 60 या अधिक | |
| 78 | `unknown` | Not known | पता नहीं | |

## Ambulance types

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 79 | `basic` | Basic life support | बेसिक लाइफ सपोर्ट | |
| 80 | `advanced` | Advanced life support | एडवांस्ड लाइफ सपोर्ट | |

## Equipment

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 81 | `stretcher` | Stretcher | स्ट्रेचर | |
| 82 | `oxygen` | Oxygen | ऑक्सीजन | |
| 83 | `ventilator` | Ventilator | वेंटिलेटर | |
| 84 | `monitor` | Heart monitor | हार्ट मॉनिटर | |
| 85 | `blood_box` | Cold box for blood | खून के लिए ठंडा डिब्बा | |
| 86 | nothing missing | nothing on our list | हमारी सूची में से कुछ नहीं | |

## Kinds of help

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 87 | `breakdown` | Vehicle breakdown | गाड़ी खराब | |
| 88 | `medical` | Medical help | चिकित्सा मदद | |
| 89 | `blocked` | Road blocked | रास्ता बंद | |
| 90 | `other` | Help needed | मदद चाहिए | |

## Checklist states

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 91 | `not_started` | Not started | शुरू नहीं | |
| 92 | `arranging` | Arranging | इंतज़ाम हो रहा है | |
| 93 | `ready` | Ready | तैयार | |

## Directions

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 94 | `N` | north | उत्तर | |
| 95 | `NE` | north-east | उत्तर-पूर्व | |
| 96 | `E` | east | पूर्व | |
| 97 | `SE` | south-east | दक्षिण-पूर्व | |
| 98 | `S` | south | दक्षिण | |
| 99 | `SW` | south-west | दक्षिण-पश्चिम | |
| 100 | `W` | west | पश्चिम | |
| 101 | `NW` | north-west | उत्तर-पश्चिम | |
| 102 | not known | not known yet | अभी पता नहीं | |

# Part 2: the older route app

Only needed if these older screens are used again.

## Places

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 103 | city | Delhi | दिल्ली | |
| 104 | start `north` | North of AIIMS | एम्स के उत्तर में | |
| 105 | start `south` | South of AIIMS | एम्स के दक्षिण में | |
| 106 | start `west` | West of AIIMS | एम्स के पश्चिम में | |
| 107 | start `east` | East of AIIMS | एम्स के पूर्व में | |

## Driver screens

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 108 | `title` | Raahi.ai driver | Raahi.ai चालक | |
| 109 | `signIn` | Driver sign in | चालक साइन इन | |
| 110 | `name` | Name | नाम | |
| 111 | `password` | Password | पासवर्ड | |
| 112 | `go` | Sign in | साइन इन करें | |
| 113 | `signOut` | Sign out | साइन आउट | |
| 114 | `preferences` | Preferences | सेटिंग | |
| 115 | `back` | Back | वापस | |
| 116 | `search` | Search hospitals | अस्पताल खोजें | |
| 117 | `startFrom` | Start from (SIMULATED position) | कहाँ से (काल्पनिक स्थान) | |
| 118 | `destination` | Destination | गंतव्य | |
| 119 | `noMatch` | No hospital matches. | कोई अस्पताल नहीं मिला। | |
| 120 | `loading` | Loading… | लोड हो रहा है… | |
| 121 | `hospitalNote` | From OpenStreetMap only: says nothing about beds, an emergency department or readiness. | सिर्फ़ OpenStreetMap से: बिस्तर, आपातकालीन विभाग या तैयारी की जानकारी नहीं है। | |
| 122 | `preview` | Route preview | रास्ता देखें | |
| 123 | `startNav` | Start navigation | नेविगेशन शुरू करें | |
| 124 | `cancel` | Cancel | रद्द करें | |
| 125 | `distance` | Distance | दूरी | |
| 126 | `eta` | Time left | बचा समय | |
| 127 | `etaRange` | range | सीमा | |
| 128 | `estimate` | Estimate, not validated for ambulances | अनुमान, एम्बुलेंस के लिए जाँचा नहीं गया | |
| 129 | `remaining` | Remaining | शेष | |
| 130 | `sources` | Speeds used | इस्तेमाल की गई गति | |
| 131 | `srcA` | recent bus | हाल की बस | |
| 132 | `srcB` | usual bus | सामान्य बस | |
| 133 | `srcC` | road-type median | सड़क-प्रकार का औसत | |
| 134 | `srcD` | assumption | मान्यता | |
| 135 | `mute` | Mute voice | आवाज़ बंद करें | |
| 136 | `unmute` | Unmute voice | आवाज़ चालू करें | |
| 137 | `report` | Report incident | घटना बताएँ | |
| 138 | `end` | End trip | यात्रा खत्म करें | |
| 139 | `ended` | Trip complete | यात्रा पूरी हुई | |
| 140 | `newTrip` | New trip | नई यात्रा | |
| 141 | `simulated` | SIMULATED ambulance position | काल्पनिक एम्बुलेंस स्थान | |
| 142 | `gpsOff` | Simulate GPS loss | GPS बंद होने का अभ्यास | |
| 143 | `gpsOn` | Restore GPS | GPS वापस लाएँ | |
| 144 | `gpsLost` | GPS lost. The position shown is old. | GPS नहीं मिल रहा। दिखाया गया स्थान पुराना है। | |
| 145 | `offline` | Connection lost. The route on screen may be out of date. | कनेक्शन टूट गया। स्क्रीन का रास्ता पुराना हो सकता है। | |
| 146 | `noRoute` | No legal route. Do not follow the old route. Use crew judgement or contact control. | कोई वैध रास्ता नहीं है। पुराने रास्ते पर न चलें। अपने विवेक से काम लें या कंट्रोल से संपर्क करें। | |
| 147 | `routeChanged` | New route. It is on your screen. | नया रास्ता। वह स्क्रीन पर है। | |
| 148 | `tripGone` | This trip is no longer on the server. Do not follow its route. Start a new trip. | यह यात्रा अब सर्वर पर नहीं है। इसके रास्ते पर न चलें। नई यात्रा शुरू करें। | |
| 149 | `withdrawn` | GPS lost and your route ahead is blocked. Route withdrawn until GPS returns. Do not follow it. | GPS नहीं मिल रहा और आगे का रास्ता बंद है। GPS आने तक रास्ता हटा दिया गया है। उस पर न चलें। | |
| 150 | `warning` | Unconfirmed report on your route | आपके रास्ते पर अपुष्ट सूचना | |
| 151 | `partialAhead` | Part of the road ahead is blocked | आगे सड़क का कुछ हिस्सा बंद है | |
| 152 | `gate` | The route passes a gate that may be locked | रास्ते में एक गेट है जो बंद हो सकता है | |
| 153 | `gateCount` | Gates on this route | इस रास्ते के गेट | |
| 154 | `lockedGate` | No confirmed route: locked gate. Do not follow the old route. Contact control. | कोई पक्का रास्ता नहीं: गेट बंद है। पुराने रास्ते पर न चलें। कंट्रोल से संपर्क करें। | |
| 155 | `wrongWay` | You are moving against a one-way road. Stop when it is safe. | आप एकतरफ़ा सड़क पर उलटी दिशा में चल रहे हैं। सुरक्षित होने पर रुकें। | |
| 156 | `simWrong` | Simulate wrong way | उलटी दिशा का अभ्यास | |
| 157 | `simRight` | Drive forward again | फिर सीधी दिशा में चलें | |
| 158 | `offer` | Another route could save about {min} minutes. | दूसरा रास्ता लगभग {min} मिनट बचा सकता है। | |
| 159 | `accept` | Use new route | नया रास्ता लें | |
| 160 | `reject` | Keep this route | यही रास्ता रखें | |
| 161 | `offerGone` | That offer is no longer open. | वह सुझाव अब उपलब्ध नहीं है। | |
| 162 | `arrived` | Arrived near the destination. | गंतव्य के पास पहुँच गए। | |
| 163 | `turnLeft` | Turn left | बाएँ मुड़ें | |
| 164 | `turnRight` | Turn right | दाएँ मुड़ें | |
| 165 | `uturn` | Make a U-turn | यू-टर्न लें | |
| 166 | `cont` | Continue | आगे बढ़ें | |
| 167 | `inM` | In {m} | {m} बाद | |
| 168 | `ahead` | Continue to the destination | गंतव्य की ओर चलते रहें | |
| 169 | `unnamed` | unnamed road | बिना नाम की सड़क | |
| 170 | `waiting` | Waiting for a route | रास्ते की प्रतीक्षा | |
| 171 | `reportTitle` | Report an incident | घटना की सूचना | |
| 172 | `reportWho` | Report only when the vehicle is stopped, or as a passenger. | सूचना तभी दें जब वाहन रुका हो, या आप सवारी हों। | |
| 173 | `stopped` | The vehicle is stopped | वाहन रुका हुआ है | |
| 174 | `passenger` | I am a passenger | मैं सवारी हूँ | |
| 175 | `where` | Where | कहाँ | |
| 176 | `here` | At my position | मेरे स्थान पर | |
| 177 | `further` | Ahead on my route | मेरे रास्ते में आगे | |
| 178 | `what` | What happened | क्या हुआ | |
| 179 | `accident` | Accident | दुर्घटना | |
| 180 | `breakdown` | Breakdown | वाहन खराब | |
| 181 | `blockage` | Blockage | रुकावट | |
| 182 | `other` | Other | अन्य | |
| 183 | `pass` | Can vehicles pass? | क्या वाहन निकल सकते हैं? | |
| 184 | `pClosed` | No, road closed | नहीं, सड़क बंद है | |
| 185 | `pPartial` | Partly | आंशिक रूप से | |
| 186 | `pUnsure` | Not sure | पता नहीं | |
| 187 | `send` | Send report | सूचना भेजें | |
| 188 | `sent` | Report sent. An operator will check it. | सूचना भेज दी गई। ऑपरेटर जाँच करेगा। | |
| 189 | `failed` | Not sent | नहीं भेजा गया | |
| 190 | `language` | Language | भाषा | |
| 191 | `theme` | Screen | स्क्रीन | |
| 192 | `day` | Day | दिन | |
| 193 | `night` | Night | रात | |
| 194 | `auto` | Same as device | डिवाइस जैसा | |
| 195 | `voice` | Voice | आवाज़ | |
| 196 | `on` | On | चालू | |
| 197 | `off` | Off | बंद | |
| 198 | `simSpeed` | Simulator speed | सिम्युलेटर गति | |
| 199 | `noHindi` | This device has no Hindi voice installed. | इस डिवाइस पर हिंदी आवाज़ नहीं है। | |
| 200 | `review` | Hindi text and voice have not yet been checked by a person. | हिंदी पाठ और आवाज़ की अभी किसी व्यक्ति ने जाँच नहीं की है। | |
| 201 | `tripInfo` | Arrived or ended trips keep no track of where you were. | पूरी या खत्म यात्रा में आपके स्थान का रिकॉर्ड नहीं रखा जाता। | |
| 202 | `menu` | Menu | मेनू | |
| 203 | `close` | Close | बंद करें | |
| 204 | `endQuestion` | End this trip? Guidance will stop. | यह यात्रा खत्म करें? रास्ता बताना बंद हो जाएगा। | |
| 205 | `endYes` | Yes, end trip | हाँ, यात्रा खत्म करें | |
| 206 | `keepDriving` | Keep driving | चलते रहें | |
| 207 | `demo` | Demo controls | अभ्यास के बटन | |
| 208 | `overview` | Overview | पूरा रास्ता | |
| 209 | `follow` | Follow | वाहन के साथ | |
| 210 | `arrive` | Arrival | पहुँचने का समय | |
| 211 | `then` | Then | फिर | |
| 212 | `estimateShort` | Estimate, not validated | अनुमान, जाँचा नहीं गया | |
| 213 | `hospitals` | Hospitals | अस्पताल | |
| 214 | `clinics` | Clinics and health centres | क्लिनिक और स्वास्थ्य केंद्र | |
| 215 | `straight` | {d} in a straight line | सीधी रेखा में {d} | |
| 216 | `about` | about {t} | लगभग {t} | |
| 217 | `closedMark` | Closed | बंद | |
| 218 | `closedAhead` | {road} is closed ahead. | आगे {road} बंद है। | |
| 219 | `aRoad` | A road | एक सड़क | |
| 220 | `isLocked` | {road} is locked. | {road} बंद है। | |
| 221 | `newRoute` | New route, about {d}. | नया रास्ता, लगभग {d}। | |
| 222 | `newRouteSame` | New route, about the same time. | नया रास्ता, समय लगभग उतना ही। | |
| 223 | `newRouteOnly` | New route. | नया रास्ता। | |
| 224 | `longer` | {n} longer | {n} ज़्यादा | |
| 225 | `shorter` | {n} shorter | {n} कम | |
| 226 | `minuteOne` | 1 minute | 1 मिनट | |
| 227 | `minuteMany` | {n} minutes | {n} मिनट | |
| 228 | `reported` | {what} reported ahead on {road}. Not confirmed yet. | आगे {road} पर {what} की सूचना। अभी पुष्टि नहीं हुई। | |
| 229 | `confirmedAhead` | {what} ahead on {road}. | आगे {road} पर {what}। | |
| 230 | `assumedDelay` | Assumed delay {n}, not measured. | अनुमानित देरी {n}, मापी नहीं गई। | |
| 231 | `wAccident` | Accident | दुर्घटना | |
| 232 | `wBreakdown` | Breakdown | वाहन खराबी | |
| 233 | `wBlockage` | Blockage | रुकावट | |
| 234 | `wCongestion` | Congestion | जाम | |
| 235 | `wOther` | Problem | समस्या | |
| 236 | `saves` | New route saves about {n}. | नया रास्ता लगभग {n} बचाता है। | |
| 237 | `heavyAhead` | Heavy traffic ahead. | आगे भारी ट्रैफ़िक। | |
| 238 | `accidentAhead` | Accident ahead. | आगे दुर्घटना। | |
| 239 | `problemAhead` | A problem ahead. | आगे समस्या है। | |
| 240 | `fasterNow` | A faster route is open. | एक तेज़ रास्ता खुल गया है। | |
| 241 | `keptOld` | Back on your old route. | आप पुराने रास्ते पर हैं। | |
| 242 | `stillTraffic` | Traffic ahead, but this is still the fastest route. | आगे ट्रैफ़िक है, पर यही रास्ता अब भी सबसे तेज़ है। | |
| 243 | `stillAccident` | Accident ahead, but this is still the fastest route. | आगे दुर्घटना है, पर यही रास्ता अब भी सबसे तेज़ है। | |
| 244 | `keepOld` | Keep old route | पुराना रास्ता रखें | |
| 245 | `bothTimes` | Old route {a} · new route {b} | पुराना रास्ता {a} · नया रास्ता {b} | |
| 246 | `thisTime` | This route: {a} left | यह रास्ता: {a} बाकी | |
| 247 | `theRoundabout` | the roundabout | गोल चक्कर | |
| 248 | `rbStraight` | At the roundabout, go straight | गोल चक्कर पर सीधे जाएँ | |
| 249 | `rbExit` | At the roundabout, take the {nth} exit | गोल चक्कर से {nth} निकास लें | |
| 250 | `rbLeft` | At the roundabout, turn left | गोल चक्कर पर बाएँ मुड़ें | |
| 251 | `rbRight` | At the roundabout, turn right | गोल चक्कर पर दाएँ मुड़ें | |
| 252 | `nth` | 1st,2nd,3rd,4th,5th,6th,7th,8th | पहला,दूसरा,तीसरा,चौथा,पाँचवाँ,छठा,सातवाँ,आठवाँ | |
| 253 | `mainHospitals` | Main hospitals | मुख्य अस्पताल | |
| 254 | `cannotChoose` | Cannot be chosen until checked | जाँच होने तक चुना नहीं जा सकता | |
| 255 | `simTraffic` | SIMULATED traffic | नकली (SIMULATED) ट्रैफ़िक | |
| 256 | `slow` | Slow | धीमा | |
| 257 | `heavy` | Heavy | भारी | |
| 258 | `clear` | Clear all | सब साफ़ करें | |
| 259 | `lockedPreview` | No confirmed route: locked gate. Contact control. | कोई पक्का रास्ता नहीं: गेट बंद है। कंट्रोल से संपर्क करें। | |
| 260 | `needsChecking` | Needs checking: may not be hospitals | जाँच ज़रूरी: शायद अस्पताल नहीं | |
| 261 | `lastKnown` | Based on last known position. | पिछली ज्ञात स्थिति के आधार पर। | |
| 262 | `positionAge` | position {n} s old | स्थान {n} से. पुराना | |
| 263 | `gpsIsOff` | GPS LOSS IS ON | GPS बंद है (अभ्यास) | |
| 264 | `min` | min | मिनट | |
| 265 | `limited` | limited traffic data | ट्रैफ़िक की जानकारी कम है | |
| 266 | `busData` | Bus data | बस डेटा | |
| 267 | `noBusData` | none, all speeds are assumptions | कोई नहीं, सभी गति अनुमान हैं | |
| 268 | `busAge` | bus data {a} min old | बस डेटा {a} मिनट पुराना | |
| 269 | `noLiveBus` | no bus data from the last 30 min; usual speeds up to {d} | पिछले 30 मिनट का बस डेटा नहीं; सामान्य गति {d} तक की | |
| 270 | `describe` | Describe it (optional) | घटना लिखें (वैकल्पिक) | |
| 271 | `noPatient` | Do not type patient details. | मरीज़ की जानकारी न लिखें। | |
| 272 | `fillFrom` | Fill the form from my text | मेरे लिखे से फ़ॉर्म भरें | |
| 273 | `reading` | Reading your text… | आपका लिखा पढ़ा जा रहा है… | |
| 274 | `helperStarting` | The AI helper is starting. You can fill the form below now. | AI सहायक चालू हो रहा है। आप नीचे फ़ॉर्म अभी भर सकते हैं। | |
| 275 | `helperOff` | The AI helper is off. Fill the form below. | AI सहायक बंद है। नीचे फ़ॉर्म भरें। | |
| 276 | `checkReport` | Check this report | यह सूचना जाँचें | |
| 277 | `aiFilled` | Filled by AI from your text. Check every line. | AI ने आपके लिखे से भरा है। हर पंक्ति जाँचें। | |
| 278 | `choose` | Choose… | चुनें… | |
| 279 | `notNamed` | Not named | नाम नहीं बताया | |
| 280 | `road` | Road | सड़क | |
| 281 | `nearPlace` | Nearby place | पास की जगह | |
| 282 | `direction` | Direction | दिशा | |
| 283 | `note` | Note | टिप्पणी | |
| 284 | `severalMatch` | You wrote “{words}”. Choose which one. | आपने “{words}” लिखा। कौन-सा, चुनें। | |
| 285 | `notInMap` | “{words}” is not in our map. Choose. | “{words}” हमारे नक्शे में नहीं है। चुनें। | |
| 286 | `onThatRoad` | On {road}, nearest point ({d}) | {road} पर, सबसे पास की जगह ({d}) | |
| 287 | `atThatPlace` | At {place} | {place} पर | |
| 288 | `congestion` | Traffic jam | ट्रैफ़िक जाम | |
| 289 | `signalFault` | Signal not working | सिग्नल खराब | |
| 290 | `pOpen` | Yes, road open | हाँ, सड़क खुली है | |
| 291 | `pUnstated` | Not stated | नहीं बताया | |
| 292 | `stillNeeded` | Choose the lines marked “Choose…” to send. | भेजने के लिए “चुनें…” वाली पंक्तियाँ चुनें। | |
| 293 | `whichRoad` | Which road is it? | कौन-सी सड़क है? | |
| 294 | `whichNamed` | {road} (the road you named) | {road} (जो आपने लिखी) | |
| 295 | `whichAhead` | {road} (ahead on my route) | {road} (मेरे रास्ते पर आगे) | |
| 296 | `whichHere` | {road} (at my position) | {road} (मेरी जगह पर) | |
| 297 | `noName` | a road with no name | बिना नाम की सड़क | |
| 298 | `unknown` | Not stated | नहीं बताया | |
| 299 | `N` | North | उत्तर | |
| 300 | `NE` | North-east | उत्तर-पूर्व | |
| 301 | `E` | East | पूर्व | |
| 302 | `SE` | South-east | दक्षिण-पूर्व | |
| 303 | `S` | South | दक्षिण | |
| 304 | `SW` | South-west | दक्षिण-पश्चिम | |
| 305 | `W` | West | पश्चिम | |
| 306 | `NW` | North-west | उत्तर-पश्चिम | |
| 307 | `north` | north (direction) | उत्तर | |
| 308 | `east` | east (direction) | पूर्व | |
| 309 | `south` | south (direction) | दक्षिण | |
| 310 | `west` | west (direction) | पश्चिम | |

## Gate labels on the driver screens, put together by the program

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 311 | gate | Gate on <road>, near <place> | <road> पर गेट, <place> के पास | |
| 312 | gate | (110 m south-east of it) | (वहाँ से 110 m दक्षिण-पूर्व) | |
| 313 | gate | Gate on an unnamed road | बिना नाम की सड़क पर गेट | |
| 314 | gate | no named place within 300 m | 300 m के भीतर कोई नामित जगह नहीं | |

314 texts in all. Hindi words that the program only *recognises* in typed notes (such as "सांस", "साल") are not listed: nobody sees them.
