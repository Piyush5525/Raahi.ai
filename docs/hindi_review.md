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
| 30 | `patient_received` | {hospital} confirms: patient {code} was received. | {hospital} ने पुष्टि की: मरीज़ {code} मिल गया। | |
| 31 | `patient_not_arrived` **!** | {hospital} says patient {code} has NOT arrived. Call ambulance {ambulance} now. | {hospital} के अनुसार मरीज़ {code} नहीं पहुँचा। एम्बुलेंस {ambulance} से तुरंत बात करें। | |
| 32 | `case_closed_unconfirmed` | Patient {code}: closed, not confirmed by hospital. | मरीज़ {code}: केस बंद, अस्पताल ने पुष्टि नहीं की। | |
| 33 | `basic_ambulance_assigned` **!** | Basic ambulance {ambulance} is coming, though an advanced one was asked for. Missing: {items}. | एडवांस्ड की जगह बेसिक एम्बुलेंस {ambulance} आ रही है। इसमें नहीं है: {items}। | |
| 34 | `public_alerts_changed` | SIMULATED public alerts for ambulance {ambulance}: {state}. | एम्बुलेंस {ambulance} की नकली (SIMULATED) सार्वजनिक सूचनाएँ: {state}। | |
| 35 | `public_approval_needed` **!** | Ambulance {ambulance} has a new destination. Approve the SIMULATED public alerts again. | एम्बुलेंस {ambulance} की मंज़िल बदल गई। नकली (SIMULATED) सार्वजनिक सूचनाओं की फिर से मंज़ूरी दें। | |
| 36 | `case_closed` | Transfer finished for patient {code}. | मरीज़ {code} का ट्रांसफ़र पूरा हुआ। | |
| 37 | `case_cancelled` **!** | The transfer was cancelled. | ट्रांसफ़र रद्द किया गया। | |

## What the driver has done

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 38 | `accepted` | The driver accepted the job. | चालक ने काम स्वीकार किया। | |
| 39 | `started` | The ambulance started for the patient. | एम्बुलेंस मरीज़ के लिए निकली। | |
| 40 | `reached_patient` | The ambulance reached the patient. | एम्बुलेंस मरीज़ के पास पहुँची। | |
| 41 | `patient_on_board` | The patient is on board. | मरीज़ एम्बुलेंस में है। | |
| 42 | `on_the_way` | The ambulance left for the hospital. | एम्बुलेंस अस्पताल के लिए निकली। | |
| 43 | `reached_hospital` | The ambulance reached the hospital. | एम्बुलेंस अस्पताल पहुँची। | |
| 44 | `handover_done` | The driver handed the patient over. | चालक ने मरीज़ सौंप दिया। | |

## The driver's buttons

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 45 | `accepted` **!** | Accept | स्वीकार करें | |
| 46 | `started` **!** | Start | शुरू करें | |
| 47 | `reached_patient` **!** | Reached patient | मरीज़ के पास पहुँचे | |
| 48 | `patient_on_board` **!** | Patient on board | मरीज़ गाड़ी में | |
| 49 | `on_the_way` **!** | Leave for hospital | अस्पताल के लिए निकलें | |
| 50 | `reached_hospital` **!** | Reached hospital | अस्पताल पहुँचे | |
| 51 | `handover_done` **!** | Handover done | मरीज़ सौंप दिया | |

## Public alert, SIMULATED (phone preview)

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 52 | alert **!** | Ambulance coming on {road}. Please keep left and give way. | {road} पर एम्बुलेंस आ रही है। कृपया बाईं ओर रहें और रास्ता दें। | |
| 53 | road without a name | this road | इस सड़क | |
| 54 | `approved` | approved for this trip | इस यात्रा के लिए मंज़ूर | |
| 55 | `paused` | paused | रोकी गईं | |
| 56 | `stopped` | stopped | बंद | |

## Beside every typing field

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 57 | privacy **!** | Do not type the patient's name, phone number or address. | मरीज़ का नाम, फ़ोन नंबर या पता न लिखें। | |

## Priority

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 58 | `critical` | Critical | अति गंभीर | |
| 59 | `urgent` | Urgent | तत्काल | |
| 60 | `stable` | Stable | स्थिर | |

## What the patient needs, and the hospital's checklist

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 61 | `icu_bed` | ICU bed | आईसीयू बेड | |
| 62 | `ventilator` | Ventilator | वेंटिलेटर | |
| 63 | `oxygen` | Oxygen | ऑक्सीजन | |
| 64 | `blood` | Blood | खून | |
| 65 | `specialist` | Specialist doctor | विशेषज्ञ डॉक्टर | |
| 66 | `cath_lab` | Cath lab | कैथ लैब | |
| 67 | `operation_theatre` | Operation theatre | ऑपरेशन थिएटर | |
| 68 | `other` | Other | अन्य | |
| 69 | `entry_gate` | Entry gate | प्रवेश द्वार | |

## Age groups

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 70 | `newborn` | Newborn (under 28 days) | नवजात (28 दिन से कम) | |
| 71 | `child` | Child (under 12) | बच्चा (12 से कम) | |
| 72 | `teen` | 12 to 17 | 12 से 17 | |
| 73 | `adult` | 18 to 59 | 18 से 59 | |
| 74 | `senior` | 60 or older | 60 या अधिक | |
| 75 | `unknown` | Not known | पता नहीं | |

## Ambulance types

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 76 | `basic` | Basic life support | बेसिक लाइफ सपोर्ट | |
| 77 | `advanced` | Advanced life support | एडवांस्ड लाइफ सपोर्ट | |

## Equipment

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 78 | `stretcher` | Stretcher | स्ट्रेचर | |
| 79 | `oxygen` | Oxygen | ऑक्सीजन | |
| 80 | `ventilator` | Ventilator | वेंटिलेटर | |
| 81 | `monitor` | Heart monitor | हार्ट मॉनिटर | |
| 82 | `blood_box` | Cold box for blood | खून के लिए ठंडा डिब्बा | |
| 83 | nothing missing | nothing on our list | हमारी सूची में से कुछ नहीं | |

## Kinds of help

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 84 | `breakdown` | Vehicle breakdown | गाड़ी खराब | |
| 85 | `medical` | Medical help | चिकित्सा मदद | |
| 86 | `blocked` | Road blocked | रास्ता बंद | |
| 87 | `other` | Help needed | मदद चाहिए | |

## Checklist states

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 88 | `not_started` | Not started | शुरू नहीं | |
| 89 | `arranging` | Arranging | इंतज़ाम हो रहा है | |
| 90 | `ready` | Ready | तैयार | |

## Directions

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 91 | `N` | north | उत्तर | |
| 92 | `NE` | north-east | उत्तर-पूर्व | |
| 93 | `E` | east | पूर्व | |
| 94 | `SE` | south-east | दक्षिण-पूर्व | |
| 95 | `S` | south | दक्षिण | |
| 96 | `SW` | south-west | दक्षिण-पश्चिम | |
| 97 | `W` | west | पश्चिम | |
| 98 | `NW` | north-west | उत्तर-पश्चिम | |
| 99 | not known | not known yet | अभी पता नहीं | |

# Part 2: the older route app

Only needed if these older screens are used again.

## Places

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 100 | city | Delhi | दिल्ली | |
| 101 | start `north` | North of AIIMS | एम्स के उत्तर में | |
| 102 | start `south` | South of AIIMS | एम्स के दक्षिण में | |
| 103 | start `west` | West of AIIMS | एम्स के पश्चिम में | |
| 104 | start `east` | East of AIIMS | एम्स के पूर्व में | |

## Driver screens

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 105 | `title` | Raahi.ai driver | Raahi.ai चालक | |
| 106 | `signIn` | Driver sign in | चालक साइन इन | |
| 107 | `name` | Name | नाम | |
| 108 | `password` | Password | पासवर्ड | |
| 109 | `go` | Sign in | साइन इन करें | |
| 110 | `signOut` | Sign out | साइन आउट | |
| 111 | `preferences` | Preferences | सेटिंग | |
| 112 | `back` | Back | वापस | |
| 113 | `search` | Search hospitals | अस्पताल खोजें | |
| 114 | `startFrom` | Start from (SIMULATED position) | कहाँ से (काल्पनिक स्थान) | |
| 115 | `destination` | Destination | गंतव्य | |
| 116 | `noMatch` | No hospital matches. | कोई अस्पताल नहीं मिला। | |
| 117 | `loading` | Loading… | लोड हो रहा है… | |
| 118 | `hospitalNote` | From OpenStreetMap only: says nothing about beds, an emergency department or readiness. | सिर्फ़ OpenStreetMap से: बिस्तर, आपातकालीन विभाग या तैयारी की जानकारी नहीं है। | |
| 119 | `preview` | Route preview | रास्ता देखें | |
| 120 | `startNav` | Start navigation | नेविगेशन शुरू करें | |
| 121 | `cancel` | Cancel | रद्द करें | |
| 122 | `distance` | Distance | दूरी | |
| 123 | `eta` | Time left | बचा समय | |
| 124 | `etaRange` | range | सीमा | |
| 125 | `estimate` | Estimate, not validated for ambulances | अनुमान, एम्बुलेंस के लिए जाँचा नहीं गया | |
| 126 | `remaining` | Remaining | शेष | |
| 127 | `sources` | Speeds used | इस्तेमाल की गई गति | |
| 128 | `srcA` | recent bus | हाल की बस | |
| 129 | `srcB` | usual bus | सामान्य बस | |
| 130 | `srcC` | road-type median | सड़क-प्रकार का औसत | |
| 131 | `srcD` | assumption | मान्यता | |
| 132 | `mute` | Mute voice | आवाज़ बंद करें | |
| 133 | `unmute` | Unmute voice | आवाज़ चालू करें | |
| 134 | `report` | Report incident | घटना बताएँ | |
| 135 | `end` | End trip | यात्रा खत्म करें | |
| 136 | `ended` | Trip complete | यात्रा पूरी हुई | |
| 137 | `newTrip` | New trip | नई यात्रा | |
| 138 | `simulated` | SIMULATED ambulance position | काल्पनिक एम्बुलेंस स्थान | |
| 139 | `gpsOff` | Simulate GPS loss | GPS बंद होने का अभ्यास | |
| 140 | `gpsOn` | Restore GPS | GPS वापस लाएँ | |
| 141 | `gpsLost` | GPS lost. The position shown is old. | GPS नहीं मिल रहा। दिखाया गया स्थान पुराना है। | |
| 142 | `offline` | Connection lost. The route on screen may be out of date. | कनेक्शन टूट गया। स्क्रीन का रास्ता पुराना हो सकता है। | |
| 143 | `noRoute` | No legal route. Do not follow the old route. Use crew judgement or contact control. | कोई वैध रास्ता नहीं है। पुराने रास्ते पर न चलें। अपने विवेक से काम लें या कंट्रोल से संपर्क करें। | |
| 144 | `routeChanged` | New route. It is on your screen. | नया रास्ता। वह स्क्रीन पर है। | |
| 145 | `tripGone` | This trip is no longer on the server. Do not follow its route. Start a new trip. | यह यात्रा अब सर्वर पर नहीं है। इसके रास्ते पर न चलें। नई यात्रा शुरू करें। | |
| 146 | `withdrawn` | GPS lost and your route ahead is blocked. Route withdrawn until GPS returns. Do not follow it. | GPS नहीं मिल रहा और आगे का रास्ता बंद है। GPS आने तक रास्ता हटा दिया गया है। उस पर न चलें। | |
| 147 | `warning` | Unconfirmed report on your route | आपके रास्ते पर अपुष्ट सूचना | |
| 148 | `partialAhead` | Part of the road ahead is blocked | आगे सड़क का कुछ हिस्सा बंद है | |
| 149 | `gate` | The route passes a gate that may be locked | रास्ते में एक गेट है जो बंद हो सकता है | |
| 150 | `gateCount` | Gates on this route | इस रास्ते के गेट | |
| 151 | `lockedGate` | No confirmed route: locked gate. Do not follow the old route. Contact control. | कोई पक्का रास्ता नहीं: गेट बंद है। पुराने रास्ते पर न चलें। कंट्रोल से संपर्क करें। | |
| 152 | `wrongWay` | You are moving against a one-way road. Stop when it is safe. | आप एकतरफ़ा सड़क पर उलटी दिशा में चल रहे हैं। सुरक्षित होने पर रुकें। | |
| 153 | `simWrong` | Simulate wrong way | उलटी दिशा का अभ्यास | |
| 154 | `simRight` | Drive forward again | फिर सीधी दिशा में चलें | |
| 155 | `offer` | Another route could save about {min} minutes. | दूसरा रास्ता लगभग {min} मिनट बचा सकता है। | |
| 156 | `accept` | Use new route | नया रास्ता लें | |
| 157 | `reject` | Keep this route | यही रास्ता रखें | |
| 158 | `offerGone` | That offer is no longer open. | वह सुझाव अब उपलब्ध नहीं है। | |
| 159 | `arrived` | Arrived near the destination. | गंतव्य के पास पहुँच गए। | |
| 160 | `turnLeft` | Turn left | बाएँ मुड़ें | |
| 161 | `turnRight` | Turn right | दाएँ मुड़ें | |
| 162 | `uturn` | Make a U-turn | यू-टर्न लें | |
| 163 | `cont` | Continue | आगे बढ़ें | |
| 164 | `inM` | In {m} | {m} बाद | |
| 165 | `ahead` | Continue to the destination | गंतव्य की ओर चलते रहें | |
| 166 | `unnamed` | unnamed road | बिना नाम की सड़क | |
| 167 | `waiting` | Waiting for a route | रास्ते की प्रतीक्षा | |
| 168 | `reportTitle` | Report an incident | घटना की सूचना | |
| 169 | `reportWho` | Report only when the vehicle is stopped, or as a passenger. | सूचना तभी दें जब वाहन रुका हो, या आप सवारी हों। | |
| 170 | `stopped` | The vehicle is stopped | वाहन रुका हुआ है | |
| 171 | `passenger` | I am a passenger | मैं सवारी हूँ | |
| 172 | `where` | Where | कहाँ | |
| 173 | `here` | At my position | मेरे स्थान पर | |
| 174 | `further` | Ahead on my route | मेरे रास्ते में आगे | |
| 175 | `what` | What happened | क्या हुआ | |
| 176 | `accident` | Accident | दुर्घटना | |
| 177 | `breakdown` | Breakdown | वाहन खराब | |
| 178 | `blockage` | Blockage | रुकावट | |
| 179 | `other` | Other | अन्य | |
| 180 | `pass` | Can vehicles pass? | क्या वाहन निकल सकते हैं? | |
| 181 | `pClosed` | No, road closed | नहीं, सड़क बंद है | |
| 182 | `pPartial` | Partly | आंशिक रूप से | |
| 183 | `pUnsure` | Not sure | पता नहीं | |
| 184 | `send` | Send report | सूचना भेजें | |
| 185 | `sent` | Report sent. An operator will check it. | सूचना भेज दी गई। ऑपरेटर जाँच करेगा। | |
| 186 | `failed` | Not sent | नहीं भेजा गया | |
| 187 | `language` | Language | भाषा | |
| 188 | `theme` | Screen | स्क्रीन | |
| 189 | `day` | Day | दिन | |
| 190 | `night` | Night | रात | |
| 191 | `auto` | Same as device | डिवाइस जैसा | |
| 192 | `voice` | Voice | आवाज़ | |
| 193 | `on` | On | चालू | |
| 194 | `off` | Off | बंद | |
| 195 | `simSpeed` | Simulator speed | सिम्युलेटर गति | |
| 196 | `noHindi` | This device has no Hindi voice installed. | इस डिवाइस पर हिंदी आवाज़ नहीं है। | |
| 197 | `review` | Hindi text and voice have not yet been checked by a person. | हिंदी पाठ और आवाज़ की अभी किसी व्यक्ति ने जाँच नहीं की है। | |
| 198 | `tripInfo` | Arrived or ended trips keep no track of where you were. | पूरी या खत्म यात्रा में आपके स्थान का रिकॉर्ड नहीं रखा जाता। | |
| 199 | `menu` | Menu | मेनू | |
| 200 | `close` | Close | बंद करें | |
| 201 | `endQuestion` | End this trip? Guidance will stop. | यह यात्रा खत्म करें? रास्ता बताना बंद हो जाएगा। | |
| 202 | `endYes` | Yes, end trip | हाँ, यात्रा खत्म करें | |
| 203 | `keepDriving` | Keep driving | चलते रहें | |
| 204 | `demo` | Demo controls | अभ्यास के बटन | |
| 205 | `overview` | Overview | पूरा रास्ता | |
| 206 | `follow` | Follow | वाहन के साथ | |
| 207 | `arrive` | Arrival | पहुँचने का समय | |
| 208 | `then` | Then | फिर | |
| 209 | `estimateShort` | Estimate, not validated | अनुमान, जाँचा नहीं गया | |
| 210 | `hospitals` | Hospitals | अस्पताल | |
| 211 | `clinics` | Clinics and health centres | क्लिनिक और स्वास्थ्य केंद्र | |
| 212 | `straight` | {d} in a straight line | सीधी रेखा में {d} | |
| 213 | `about` | about {t} | लगभग {t} | |
| 214 | `closedMark` | Closed | बंद | |
| 215 | `closedAhead` | {road} is closed ahead. | आगे {road} बंद है। | |
| 216 | `aRoad` | A road | एक सड़क | |
| 217 | `isLocked` | {road} is locked. | {road} बंद है। | |
| 218 | `newRoute` | New route, about {d}. | नया रास्ता, लगभग {d}। | |
| 219 | `newRouteSame` | New route, about the same time. | नया रास्ता, समय लगभग उतना ही। | |
| 220 | `newRouteOnly` | New route. | नया रास्ता। | |
| 221 | `longer` | {n} longer | {n} ज़्यादा | |
| 222 | `shorter` | {n} shorter | {n} कम | |
| 223 | `minuteOne` | 1 minute | 1 मिनट | |
| 224 | `minuteMany` | {n} minutes | {n} मिनट | |
| 225 | `reported` | {what} reported ahead on {road}. Not confirmed yet. | आगे {road} पर {what} की सूचना। अभी पुष्टि नहीं हुई। | |
| 226 | `confirmedAhead` | {what} ahead on {road}. | आगे {road} पर {what}। | |
| 227 | `assumedDelay` | Assumed delay {n}, not measured. | अनुमानित देरी {n}, मापी नहीं गई। | |
| 228 | `wAccident` | Accident | दुर्घटना | |
| 229 | `wBreakdown` | Breakdown | वाहन खराबी | |
| 230 | `wBlockage` | Blockage | रुकावट | |
| 231 | `wCongestion` | Congestion | जाम | |
| 232 | `wOther` | Problem | समस्या | |
| 233 | `saves` | New route saves about {n}. | नया रास्ता लगभग {n} बचाता है। | |
| 234 | `heavyAhead` | Heavy traffic ahead. | आगे भारी ट्रैफ़िक। | |
| 235 | `accidentAhead` | Accident ahead. | आगे दुर्घटना। | |
| 236 | `problemAhead` | A problem ahead. | आगे समस्या है। | |
| 237 | `fasterNow` | A faster route is open. | एक तेज़ रास्ता खुल गया है। | |
| 238 | `keptOld` | Back on your old route. | आप पुराने रास्ते पर हैं। | |
| 239 | `stillTraffic` | Traffic ahead, but this is still the fastest route. | आगे ट्रैफ़िक है, पर यही रास्ता अब भी सबसे तेज़ है। | |
| 240 | `stillAccident` | Accident ahead, but this is still the fastest route. | आगे दुर्घटना है, पर यही रास्ता अब भी सबसे तेज़ है। | |
| 241 | `keepOld` | Keep old route | पुराना रास्ता रखें | |
| 242 | `bothTimes` | Old route {a} · new route {b} | पुराना रास्ता {a} · नया रास्ता {b} | |
| 243 | `thisTime` | This route: {a} left | यह रास्ता: {a} बाकी | |
| 244 | `theRoundabout` | the roundabout | गोल चक्कर | |
| 245 | `rbStraight` | At the roundabout, go straight | गोल चक्कर पर सीधे जाएँ | |
| 246 | `rbExit` | At the roundabout, take the {nth} exit | गोल चक्कर से {nth} निकास लें | |
| 247 | `rbLeft` | At the roundabout, turn left | गोल चक्कर पर बाएँ मुड़ें | |
| 248 | `rbRight` | At the roundabout, turn right | गोल चक्कर पर दाएँ मुड़ें | |
| 249 | `nth` | 1st,2nd,3rd,4th,5th,6th,7th,8th | पहला,दूसरा,तीसरा,चौथा,पाँचवाँ,छठा,सातवाँ,आठवाँ | |
| 250 | `mainHospitals` | Main hospitals | मुख्य अस्पताल | |
| 251 | `cannotChoose` | Cannot be chosen until checked | जाँच होने तक चुना नहीं जा सकता | |
| 252 | `simTraffic` | SIMULATED traffic | नकली (SIMULATED) ट्रैफ़िक | |
| 253 | `slow` | Slow | धीमा | |
| 254 | `heavy` | Heavy | भारी | |
| 255 | `clear` | Clear all | सब साफ़ करें | |
| 256 | `lockedPreview` | No confirmed route: locked gate. Contact control. | कोई पक्का रास्ता नहीं: गेट बंद है। कंट्रोल से संपर्क करें। | |
| 257 | `needsChecking` | Needs checking: may not be hospitals | जाँच ज़रूरी: शायद अस्पताल नहीं | |
| 258 | `lastKnown` | Based on last known position. | पिछली ज्ञात स्थिति के आधार पर। | |
| 259 | `positionAge` | position {n} s old | स्थान {n} से. पुराना | |
| 260 | `gpsIsOff` | GPS LOSS IS ON | GPS बंद है (अभ्यास) | |
| 261 | `min` | min | मिनट | |
| 262 | `limited` | limited traffic data | ट्रैफ़िक की जानकारी कम है | |
| 263 | `busData` | Bus data | बस डेटा | |
| 264 | `noBusData` | none, all speeds are assumptions | कोई नहीं, सभी गति अनुमान हैं | |
| 265 | `busAge` | bus data {a} min old | बस डेटा {a} मिनट पुराना | |
| 266 | `noLiveBus` | no bus data from the last 30 min; usual speeds up to {d} | पिछले 30 मिनट का बस डेटा नहीं; सामान्य गति {d} तक की | |
| 267 | `describe` | Describe it (optional) | घटना लिखें (वैकल्पिक) | |
| 268 | `noPatient` | Do not type patient details. | मरीज़ की जानकारी न लिखें। | |
| 269 | `fillFrom` | Fill the form from my text | मेरे लिखे से फ़ॉर्म भरें | |
| 270 | `reading` | Reading your text… | आपका लिखा पढ़ा जा रहा है… | |
| 271 | `helperStarting` | The AI helper is starting. You can fill the form below now. | AI सहायक चालू हो रहा है। आप नीचे फ़ॉर्म अभी भर सकते हैं। | |
| 272 | `helperOff` | The AI helper is off. Fill the form below. | AI सहायक बंद है। नीचे फ़ॉर्म भरें। | |
| 273 | `checkReport` | Check this report | यह सूचना जाँचें | |
| 274 | `aiFilled` | Filled by AI from your text. Check every line. | AI ने आपके लिखे से भरा है। हर पंक्ति जाँचें। | |
| 275 | `choose` | Choose… | चुनें… | |
| 276 | `notNamed` | Not named | नाम नहीं बताया | |
| 277 | `road` | Road | सड़क | |
| 278 | `nearPlace` | Nearby place | पास की जगह | |
| 279 | `direction` | Direction | दिशा | |
| 280 | `note` | Note | टिप्पणी | |
| 281 | `severalMatch` | You wrote “{words}”. Choose which one. | आपने “{words}” लिखा। कौन-सा, चुनें। | |
| 282 | `notInMap` | “{words}” is not in our map. Choose. | “{words}” हमारे नक्शे में नहीं है। चुनें। | |
| 283 | `onThatRoad` | On {road}, nearest point ({d}) | {road} पर, सबसे पास की जगह ({d}) | |
| 284 | `atThatPlace` | At {place} | {place} पर | |
| 285 | `congestion` | Traffic jam | ट्रैफ़िक जाम | |
| 286 | `signalFault` | Signal not working | सिग्नल खराब | |
| 287 | `pOpen` | Yes, road open | हाँ, सड़क खुली है | |
| 288 | `pUnstated` | Not stated | नहीं बताया | |
| 289 | `stillNeeded` | Choose the lines marked “Choose…” to send. | भेजने के लिए “चुनें…” वाली पंक्तियाँ चुनें। | |
| 290 | `whichRoad` | Which road is it? | कौन-सी सड़क है? | |
| 291 | `whichNamed` | {road} (the road you named) | {road} (जो आपने लिखी) | |
| 292 | `whichAhead` | {road} (ahead on my route) | {road} (मेरे रास्ते पर आगे) | |
| 293 | `whichHere` | {road} (at my position) | {road} (मेरी जगह पर) | |
| 294 | `noName` | a road with no name | बिना नाम की सड़क | |
| 295 | `unknown` | Not stated | नहीं बताया | |
| 296 | `N` | North | उत्तर | |
| 297 | `NE` | North-east | उत्तर-पूर्व | |
| 298 | `E` | East | पूर्व | |
| 299 | `SE` | South-east | दक्षिण-पूर्व | |
| 300 | `S` | South | दक्षिण | |
| 301 | `SW` | South-west | दक्षिण-पश्चिम | |
| 302 | `W` | West | पश्चिम | |
| 303 | `NW` | North-west | उत्तर-पश्चिम | |
| 304 | `north` | north (direction) | उत्तर | |
| 305 | `east` | east (direction) | पूर्व | |
| 306 | `south` | south (direction) | दक्षिण | |
| 307 | `west` | west (direction) | पश्चिम | |

## Gate labels on the driver screens, put together by the program

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 308 | gate | Gate on <road>, near <place> | <road> पर गेट, <place> के पास | |
| 309 | gate | (110 m south-east of it) | (वहाँ से 110 m दक्षिण-पूर्व) | |
| 310 | gate | Gate on an unnamed road | बिना नाम की सड़क पर गेट | |
| 311 | gate | no named place within 300 m | 300 m के भीतर कोई नामित जगह नहीं | |

311 texts in all. Hindi words that the program only *recognises* in typed notes (such as "सांस", "साल") are not listed: nobody sees them.
