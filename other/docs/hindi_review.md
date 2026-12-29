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

# Part 2: the screens of the driver

New on 29 December 2026, in `frontend/apps/apps/dashboard/src/language/driver.ts`. They replace the texts of the older route app.
In rows with a comma list, such as `nth`, the order must stay.

| no. | where | English | Hindi | ok, or better Hindi |
|---|---|---|---|---|
| 103 | `tabs.job.0` | My job | मेरा काम | |
| 104 | `tabs.job.1` | My job | मेरा काम | |
| 105 | `tabs.report.0` | Report incident | घटना बताएँ | |
| 106 | `tabs.report.1` | Add report | सूचना दें | |
| 107 | `tabs.practice.0` | Practice drive | अभ्यास यात्रा | |
| 108 | `tabs.practice.1` | Practice | अभ्यास | |
| 109 | `tabs.account.0` | My account | मेरा खाता | |
| 110 | `tabs.account.1` | Account | खाता | |
| 111 | `tabs.simulation.0` | Simulation | सिमुलेशन | |
| 112 | `tabs.simulation.1` | Simulation | सिमुलेशन | |
| 113 | `tabs.sources.0` | Data sources | डेटा के स्रोत | |
| 114 | `tabs.sources.1` | Sources | स्रोत | |
| 115 | `tabs.journeys.0` | Test journeys | जाँच यात्राएँ | |
| 116 | `tabs.journeys.1` | Journeys | यात्राएँ | |
| 117 | `job` | My job | मेरा काम | |
| 118 | `noJob` | No job right now | अभी कोई काम नहीं | |
| 119 | `none` | None right now | अभी कोई नहीं | |
| 120 | `loading` | Loading | लोड हो रहा है | |
| 121 | `appear` | New assignments appear here automatically. | नया काम यहाँ अपने आप दिखेगा। | |
| 122 | `next` | Next: {step} | आगे: {step} | |
| 123 | `steps` | Steps | चरण | |
| 124 | `doneOf` | {n} of {all} done | {all} में से {n} पूरे | |
| 125 | `pickUp` | Pick up at | मरीज़ को यहाँ से लें: | |
| 126 | `driveTo` | Drive to | यहाँ जाएँ: | |
| 127 | `min` | min | मिनट | |
| 128 | `estimate` | estimate | अनुमान | |
| 129 | `now` | Now | अभी | |
| 130 | `code` | Code | कोड | |
| 131 | `needs` | Needs | ज़रूरतें | |
| 132 | `said` | Hospital said | अस्पताल का जवाब | |
| 133 | `entrance` | Hospital entrance | अस्पताल का प्रवेश द्वार | |
| 134 | `position` | Your position | आपका स्थान | |
| 135 | `old` | Old,  | पुराना,  | |
| 136 | `notShared` | Not shared | साझा नहीं है | |
| 137 | `answers.waiting` | No answer yet | अभी जवाब नहीं | |
| 138 | `answers.accepted` | Accepted | स्वीकार किया | |
| 139 | `answers.accepted_with_limits` | Accepted with limits | सीमाओं के साथ स्वीकार किया | |
| 140 | `answers.declined` | Declined | मना किया | |
| 141 | `thereQ` | Are you at the hospital? | क्या आप अस्पताल पर हैं? | |
| 142 | `thereA` | Your phone is inside its grounds. Tap the button when you have arrived. | आपका फ़ोन अस्पताल के परिसर के अंदर है। पहुँच गए हों तो बटन दबाएँ। | |
| 143 | `handed` | Handed over. The hospital must confirm it. | मरीज़ सौंप दिया। अब अस्पताल को पुष्टि करनी है। | |
| 144 | `free` | Free the map | नक्शा खुला छोड़ें | |
| 145 | `keepMe` | Keep me in the middle | मुझे बीच में रखें | |
| 146 | `whatNeed` | What do you need? | आपको क्या चाहिए? | |
| 147 | `back` | Back | वापस | |
| 148 | `helpComing` | Help is coming. Ask again | मदद आ रही है। फिर माँगें | |
| 149 | `helpAsked` | Help was asked | मदद माँगी गई है | |
| 150 | `needHelp` | I need help | मुझे मदद चाहिए | |
| 151 | `helpSent` | The ambulance service was asked for help | एम्बुलेंस सेवा से मदद माँगी गई | |
| 152 | `previewOnly` | Route preview with assumed speeds. Not navigation, not checked for ambulances. | मानी हुई गति पर रास्ते की झलक। यह नेविगेशन नहीं है, एम्बुलेंस के लिए जाँचा नहीं गया। | |
| 153 | `noLine` | No route is shown: it needs your position. | रास्ता नहीं दिख रहा: इसके लिए आपका स्थान चाहिए। | |
| 154 | `signsFirst` | Road signs and your judgement come first. | सड़क के संकेत और आपका विवेक सबसे पहले हैं। | |
| 155 | `equipment` | Equipment | सामान | |
| 156 | `missing` | Something is missing | कुछ कम है | |
| 157 | `checked` | Checked | जाँचा गया | |
| 158 | `please` | Please check | कृपया जाँचें | |
| 159 | `tick` | Tick what is on board | जो गाड़ी में है उस पर निशान लगाएँ | |
| 160 | `save` | Save the check | जाँच सहेजें | |
| 161 | `priority.critical` | Critical | अति गंभीर | |
| 162 | `priority.urgent` | Urgent | तत्काल | |
| 163 | `priority.stable` | Stable | स्थिर | |
| 164 | `gps` | GPS tracking | GPS साझा करना | |
| 165 | `lastSent` | Last sent | पिछली बार भेजा | |
| 166 | `nothingYet` | Nothing yet | अभी कुछ नहीं | |
| 167 | `accuracy` | Accuracy | सटीकता | |
| 168 | `again` | Try again | फिर कोशिश करें | |
| 169 | `keepOpen` | Keep this page open. A browser stops sending when the phone is locked or the page is closed. | यह पेज खुला रखें। फ़ोन लॉक होने या पेज बंद होने पर ब्राउज़र स्थान भेजना बंद कर देता है। | |
| 170 | `share.off.0` | Off | बंद | |
| 171 | `share.off.1` | The ambulance service cannot see where you are. | एम्बुलेंस सेवा नहीं देख सकती कि आप कहाँ हैं। | |
| 172 | `share.asking.0` | Asking | पूछ रहा है | |
| 173 | `share.asking.1` | Waiting for this device to give its place. Allow it if the browser asks. | इस डिवाइस से स्थान मिलने का इंतज़ार है। ब्राउज़र पूछे तो अनुमति दें। | |
| 174 | `share.on.0` | On | चालू | |
| 175 | `share.on.1` | The ambulance service, and the hospitals of your job, see where you are. | एम्बुलेंस सेवा और आपके काम के अस्पताल देख सकते हैं कि आप कहाँ हैं। | |
| 176 | `share.denied.0` | Not allowed | अनुमति नहीं | |
| 177 | `share.denied.1` | This browser may not use your place. Allow “Location” for this page in the browser’s settings, then try again. | यह ब्राउज़र आपका स्थान नहीं ले सकता। ब्राउज़र की सेटिंग में इस पेज के लिए “Location” की अनुमति दें, फिर कोशिश करें। | |
| 178 | `share.nowhere.0` | No signal | सिग्नल नहीं | |
| 179 | `share.nowhere.1` | This device cannot tell where it is right now. Your last place is shown to others as old. | यह डिवाइस अभी नहीं बता सकता कि वह कहाँ है। दूसरों को आपका पिछला स्थान पुराना दिखेगा। | |
| 180 | `share.unsafe.0` | Not possible here | यहाँ संभव नहीं | |
| 181 | `share.unsafe.1` | Browsers share a place only on a secure page (https), or on this computer itself. See LOCAL_SETUP.md for a phone. | ब्राउज़र स्थान केवल सुरक्षित पेज (https) पर या इसी कंप्यूटर पर साझा करते हैं। फ़ोन के लिए LOCAL_SETUP.md देखें। | |
| 182 | `share.failed.0` | Not sent | नहीं भेजा गया | |
| 183 | `share.failed.1` | The last place did not reach the server. It is tried again. | पिछला स्थान सर्वर तक नहीं पहुँचा। फिर कोशिश हो रही है। | |
| 184 | `ago.never` | never | कभी नहीं | |
| 185 | `ago.s` | {n} s ago | {n} सेकंड पहले | |
| 186 | `ago.min` | {n} min ago | {n} मिनट पहले | |
| 187 | `ago.h` | {n} h ago | {n} घंटे पहले | |
| 188 | `ago.days` | {n} days ago | {n} दिन पहले | |
| 189 | `nextTurn` | Next turn | अगला मोड़ | |
| 190 | `atOnce` | Now | अभी | |
| 191 | `inM` **!** | In {m} | {m} बाद | |
| 192 | `then` **!** | Then: {what} | फिर: {what} | |
| 193 | `theHospital` | the hospital | अस्पताल | |
| 194 | `arriving` **!** | Arriving | पहुँच रहे हैं | |
| 195 | `metres` | m | मीटर | |
| 196 | `kilometres` | km | किमी | |
| 197 | `left` **!** | Turn left | बाएँ मुड़ें | |
| 198 | `right` **!** | Turn right | दाएँ मुड़ें | |
| 199 | `slightLeft` **!** | Keep left | बाईं ओर रहें | |
| 200 | `slightRight` **!** | Keep right | दाईं ओर रहें | |
| 201 | `uturn` **!** | Make a U-turn | यू-टर्न लें | |
| 202 | `cont` **!** | Continue | आगे बढ़ें | |
| 203 | `onto` **!** | {turn} onto {road} | {turn}, {road} | |
| 204 | `straightOn` **!** | Continue straight on | सीधे चलते रहें | |
| 205 | `unnamed` | unnamed road | बिना नाम की सड़क | |
| 206 | `rbStraight` **!** | At the roundabout, go straight | गोल चक्कर पर सीधे जाएँ | |
| 207 | `rbExit` **!** | At the roundabout, take the {nth} exit | गोल चक्कर से {nth} निकास लें | |
| 208 | `rbLeft` **!** | At the roundabout, turn left | गोल चक्कर पर बाएँ मुड़ें | |
| 209 | `rbRight` **!** | At the roundabout, turn right | गोल चक्कर पर दाएँ मुड़ें | |
| 210 | `nth` **!** | 1st,2nd,3rd,4th,5th,6th,7th,8th | पहला,दूसरा,तीसरा,चौथा,पाँचवाँ,छठा,सातवाँ,आठवाँ | |
| 211 | `theRoundabout` **!** | the roundabout | गोल चक्कर | |
| 212 | `wrongWay` **!** | You are moving against a one-way road. Stop when it is safe. | आप एकतरफ़ा सड़क पर उलटी दिशा में चल रहे हैं। सुरक्षित होने पर रुकें। | |
| 213 | `gate` **!** | The route passes a gate that may be locked. | रास्ते में एक गेट है जो बंद हो सकता है। | |
| 214 | `gates` | Gates on this route | इस रास्ते के गेट | |
| 215 | `gpsLost` **!** | GPS lost. The position shown is old. | GPS नहीं मिल रहा। दिखाया गया स्थान पुराना है। | |
| 216 | `offline` **!** | Connection lost. The route on screen may be out of date. | कनेक्शन टूट गया। स्क्रीन का रास्ता पुराना हो सकता है। | |
| 217 | `routeNew` **!** | The route has changed. | रास्ता बदल गया है। | |
| 218 | `keepOld` | Keep the route I had | मेरा पुराना रास्ता रखें | |
| 219 | `keptOld` | Back on your old route. | आप पुराने रास्ते पर हैं। | |
| 220 | `takeNew` | Use the new route | नया रास्ता लें | |
| 221 | `oldShut` | The old route is closed ahead. It cannot be kept. | पुराना रास्ता आगे बंद है। उसे नहीं रखा जा सकता। | |
| 222 | `bothTimes` | Old route {a} · new route {b} | पुराना रास्ता {a} · नया रास्ता {b} | |
| 223 | `thisTime` | This route: {a} left | यह रास्ता: {a} बाकी | |
| 224 | `practice` | Practice drive | अभ्यास यात्रा | |
| 225 | `practiceNote` | SIMULATED ambulance on the real road map of Gurugram. No patient, no alert, nothing is sent to anybody. | गुरुग्राम के असली सड़क-नक्शे पर नकली (SIMULATED) एम्बुलेंस। कोई मरीज़ नहीं, कोई सूचना किसी को नहीं भेजी जाती। | |
| 226 | `from` | Start at | यहाँ से शुरू | |
| 227 | `to` | Drive to | यहाँ जाएँ | |
| 228 | `choose` | Choose… | चुनें… | |
| 229 | `plan` | Show the route | रास्ता दिखाएँ | |
| 230 | `preview` | Route preview | रास्ता देखें | |
| 231 | `start` | Start the drive | यात्रा शुरू करें | |
| 232 | `cancel` | Cancel | रद्द करें | |
| 233 | `end` | End the drive | यात्रा खत्म करें | |
| 234 | `endQ` | End this drive? | यह यात्रा खत्म करें? | |
| 235 | `endYes` | Yes, end it | हाँ, खत्म करें | |
| 236 | `keepDriving` | Keep driving | चलते रहें | |
| 237 | `ended` | Drive ended | यात्रा खत्म हुई | |
| 238 | `arrived` | Arrived near the destination. | गंतव्य के पास पहुँच गए। | |
| 239 | `newDrive` | New drive | नई यात्रा | |
| 240 | `time` | Time left | बचा समय | |
| 241 | `arrive` | Arrival | पहुँचने का समय | |
| 242 | `distance` | Distance | दूरी | |
| 243 | `range` | Between {a} and {b} | {a} से {b} के बीच | |
| 244 | `notChecked` | Estimate, not validated for ambulances. | अनुमान, एम्बुलेंस के लिए जाँचा नहीं गया। | |
| 245 | `away` | This drive is no longer on the server. Do not follow its route. Start a new one. | यह यात्रा अब सर्वर पर नहीं है। इसके रास्ते पर न चलें। नई यात्रा शुरू करें। | |
| 246 | `try` | Try a situation | एक स्थिति आज़माएँ | |
| 247 | `trySub` | SIMULATED | नकली (SIMULATED) | |
| 248 | `lose` | Lose the GPS | GPS बंद होने का अभ्यास | |
| 249 | `gain` | Get the GPS back | GPS वापस लाएँ | |
| 250 | `wrong` | Drive the wrong way | उलटी दिशा का अभ्यास | |
| 251 | `forward` | Drive forward again | फिर सीधी दिशा में चलें | |
| 252 | `traffic` | Traffic on | इस सड़क पर ट्रैफ़िक | |
| 253 | `slow` | Slow | धीमा | |
| 254 | `heavy` | Heavy | भारी | |
| 255 | `clear` | Clear | साफ़ करें | |
| 256 | `speed` | Speed | गति | |
| 257 | `real` | Real | असली | |
| 258 | `pause` | Pause | रोकें | |
| 259 | `resume` | Go on | जारी रखें | |
| 260 | `whole` | Whole route | पूरा रास्ता | |
| 261 | `ride` | Follow | वाहन के साथ | |
| 262 | `noRoute` **!** | No legal route. Do not follow the old route. Use crew judgement or contact control. | कोई वैध रास्ता नहीं है। पुराने रास्ते पर न चलें। अपने विवेक से काम लें या कंट्रोल से संपर्क करें। | |
| 263 | `withdrawn` **!** | GPS lost and your route ahead is blocked. Route withdrawn until GPS returns. Do not follow it. | GPS नहीं मिल रहा और आगे का रास्ता बंद है। GPS आने तक रास्ता हटा दिया गया है। उस पर न चलें। | |
| 264 | `lockedGate` | No confirmed route: locked gate. Do not follow the old route. Contact control. | कोई पक्का रास्ता नहीं: गेट बंद है। पुराने रास्ते पर न चलें। कंट्रोल से संपर्क करें। | |
| 265 | `offer` **!** | Another route could save about {min} minutes. | दूसरा रास्ता लगभग {min} मिनट बचा सकता है। | |
| 266 | `accept` | Use the new route | नया रास्ता लें | |
| 267 | `reject` | Keep this route | यही रास्ता रखें | |
| 268 | `offerGone` | That offer is no longer open. | वह सुझाव अब उपलब्ध नहीं है। | |
| 269 | `closedAhead` **!** | {road} is closed ahead. | आगे {road} बंद है। | |
| 270 | `isLocked` **!** | {road} is locked. | {road} बंद है। | |
| 271 | `aRoad` | A road | एक सड़क | |
| 272 | `newRoute` **!** | New route, about {d}. | नया रास्ता, लगभग {d}। | |
| 273 | `newSame` **!** | New route, about the same time. | नया रास्ता, समय लगभग उतना ही। | |
| 274 | `newOnly` **!** | New route. | नया रास्ता। | |
| 275 | `longer` | {n} longer | {n} ज़्यादा | |
| 276 | `shorter` | {n} shorter | {n} कम | |
| 277 | `one` | 1 minute | 1 मिनट | |
| 278 | `many` | {n} minutes | {n} मिनट | |
| 279 | `saves` **!** | New route saves about {n}. | नया रास्ता लगभग {n} बचाता है। | |
| 280 | `heavyAhead` **!** | Heavy traffic ahead. | आगे भारी ट्रैफ़िक। | |
| 281 | `accidentAhead` **!** | Accident ahead. | आगे दुर्घटना। | |
| 282 | `problemAhead` **!** | A problem ahead. | आगे समस्या है। | |
| 283 | `faster` **!** | A faster route is open. | एक तेज़ रास्ता खुल गया है। | |
| 284 | `stillTraffic` **!** | Traffic ahead, but this is still the fastest route. | आगे ट्रैफ़िक है, पर यही रास्ता अब भी सबसे तेज़ है। | |
| 285 | `stillAccident` **!** | Accident ahead, but this is still the fastest route. | आगे दुर्घटना है, पर यही रास्ता अब भी सबसे तेज़ है। | |
| 286 | `reported` **!** | {what} reported ahead on {road}. Not confirmed yet. | आगे {road} पर {what} की सूचना। अभी पुष्टि नहीं हुई। | |
| 287 | `confirmed` **!** | {what} ahead on {road}. | आगे {road} पर {what}। | |
| 288 | `assumed` | Assumed delay {n}, not measured. | अनुमानित देरी {n}, मापी नहीं गई। | |
| 289 | `partial` **!** | Part of the road ahead is blocked: {road}. | आगे सड़क का कुछ हिस्सा बंद है: {road}। | |
| 290 | `lastKnown` **!** | Based on the last known position. | पिछली ज्ञात स्थिति के आधार पर। | |
| 291 | `what.accident` **!** | Accident | दुर्घटना | |
| 292 | `what.breakdown` **!** | Breakdown | वाहन खराबी | |
| 293 | `what.blockage` **!** | Blockage | रुकावट | |
| 294 | `what.congestion` **!** | Congestion | जाम | |
| 295 | `what.other` **!** | Problem | समस्या | |
| 296 | `report` | Report incident | घटना बताएँ | |
| 297 | `stepOf` | Step {n} of 4 | 4 में से चरण {n} | |
| 298 | `rSteps.0` | Place | जगह | |
| 299 | `rSteps.1` | Type | प्रकार | |
| 300 | `rSteps.2` | Access | रास्ता | |
| 301 | `rSteps.3` | Send | भेजें | |
| 302 | `ask.0` | Where is it? | यह कहाँ है? | |
| 303 | `ask.1` | What happened? | क्या हुआ? | |
| 304 | `ask.2` | Can vehicles pass? | क्या वाहन निकल सकते हैं? | |
| 305 | `ask.3` | Check and send | जाँचें और भेजें | |
| 306 | `kind.accident` | Accident | दुर्घटना | |
| 307 | `kind.blockage` | Road blocked | सड़क बंद | |
| 308 | `kind.breakdown` | Broken-down vehicle | वाहन खराब | |
| 309 | `kind.congestion` | Heavy traffic | भारी ट्रैफ़िक | |
| 310 | `kind.signal_fault` | Signal not working | सिग्नल खराब | |
| 311 | `kind.other` | Something else | कुछ और | |
| 312 | `pass.open` | Traffic is moving | ट्रैफ़िक चल रहा है | |
| 313 | `pass.partial` | Some lanes blocked | कुछ लेन बंद हैं | |
| 314 | `pass.closed` | Nothing getting past | कोई वाहन नहीं निकल सकता | |
| 315 | `pass.unsure` | Not sure | पता नहीं | |
| 316 | `way.N` | North | उत्तर | |
| 317 | `way.NE` | North-east | उत्तर-पूर्व | |
| 318 | `way.E` | East | पूर्व | |
| 319 | `way.SE` | South-east | दक्षिण-पूर्व | |
| 320 | `way.S` | South | दक्षिण | |
| 321 | `way.SW` | South-west | दक्षिण-पश्चिम | |
| 322 | `way.W` | West | पश्चिम | |
| 323 | `way.NW` | North-west | उत्तर-पश्चिम | |
| 324 | `way.unknown` | Not sure | पता नहीं | |
| 325 | `placeIs` | Place chosen | जगह चुनी गई | |
| 326 | `oneOf` | One of several roads | कई सड़कों में से एक | |
| 327 | `noName` | No named road here | यहाँ कोई नाम वाली सड़क नहीं | |
| 328 | `tapAgain` | Tap the map again to move it. | जगह बदलने के लिए नक्शे को फिर छुएँ। | |
| 329 | `tapMap` | Tap the place on the map. | नक्शे पर जगह को छुएँ। | |
| 330 | `myPlace` | Use my position | मेरा स्थान लें | |
| 331 | `whichRoad` | Which road? | कौन-सी सड़क? | |
| 332 | `notSure` | Not sure | पता नहीं | |
| 333 | `direction` | Direction of the blocked traffic | रुके हुए ट्रैफ़िक की दिशा | |
| 334 | `fPlace` | Place | जगह | |
| 335 | `fType` | Type | प्रकार | |
| 336 | `fAccess` | Access | रास्ता | |
| 337 | `fWay` | Direction | दिशा | |
| 338 | `note` | Note. Optional | टिप्पणी। वैकल्पिक | |
| 339 | `stopped` | We are stopped, or I am not the one driving | वाहन रुका हुआ है, या मैं नहीं चला रहा/रही हूँ | |
| 340 | `unverified` | Your report is unverified until an operator checks it. It never closes a road by itself. | ऑपरेटर की जाँच होने तक आपकी सूचना अपुष्ट है। इससे अपने आप कोई सड़क बंद नहीं होती। | |
| 341 | `forward2` | Next | आगे | |
| 342 | `sending` | Sending | भेजा जा रहा है | |
| 343 | `send` | Send the report | सूचना भेजें | |
| 344 | `noPlace` | This browser gives no position here. Tap the place on the map. | यह ब्राउज़र यहाँ स्थान नहीं देता। नक्शे पर जगह को छुएँ। | |
| 345 | `placeFail` | Your position is not available. Tap the place on the map. | आपका स्थान नहीं मिल रहा। नक्शे पर जगह को छुएँ। | |
| 346 | `firstPlace` | Tap the place on the map first. | पहले नक्शे पर जगह को छुएँ। | |
| 347 | `firstKind` | Choose what happened. | चुनें कि क्या हुआ। | |
| 348 | `firstPass` | Choose if vehicles can pass. | चुनें कि वाहन निकल सकते हैं या नहीं। | |
| 349 | `stopFirst` | Stop the ambulance first, or let your partner do this. | पहले एम्बुलेंस रोकें, या अपने साथी से यह करवाएँ। | |
| 350 | `already` | This was already sent | यह पहले ही भेजा जा चुका है | |
| 351 | `sent` | Report sent. An operator will check it. | सूचना भेज दी गई। ऑपरेटर जाँच करेगा। | |
| 352 | `aiTitle` | Or describe it in your own words | या अपने शब्दों में लिखें | |
| 353 | `aiLabel` | What do you see? | आप क्या देख रहे हैं? | |
| 354 | `aiHint` | For example: accident on Sohna Road near Subhash Chowk, one lane is blocked. Do not type patient details. | जैसे: सोहना रोड पर सुभाष चौक के पास दुर्घटना, एक लेन बंद है। मरीज़ की जानकारी न लिखें। | |
| 355 | `aiFill` | Fill the form from my words | मेरे लिखे से फ़ॉर्म भरें | |
| 356 | `aiReading` | Reading your words | आपका लिखा पढ़ा जा रहा है | |
| 357 | `aiStarting` | The AI reader is starting. You can fill in the form yourself now. | AI सहायक चालू हो रहा है। आप फ़ॉर्म अभी खुद भर सकते हैं। | |
| 358 | `aiOff` | The AI reader is off. Fill in the form yourself. | AI सहायक बंद है। फ़ॉर्म खुद भरें। | |
| 359 | `aiFilled` | Filled in by AI from your words. Check every line. | AI ने आपके लिखे से भरा है। हर पंक्ति जाँचें। | |
| 360 | `aiAsk` | You wrote “{words}”. Which one is it? | आपने “{words}” लिखा। कौन-सा है? | |
| 361 | `aiNone` | “{words}” is not on our map. Tap the place, or choose one nearby. | “{words}” हमारे नक्शे में नहीं है। जगह को छुएँ, या पास की जगह चुनें। | |
| 362 | `aiMissing` | Your words do not say this. Please choose. | आपके लिखे में यह नहीं है। कृपया चुनें। | |
| 363 | `account` | My account | मेरा खाता | |
| 364 | `signedIn` | Signed in as | साइन इन नाम | |
| 365 | `role` | Role | भूमिका | |
| 366 | `driver` | Ambulance driver | एम्बुलेंस चालक | |
| 367 | `ambulance` | Ambulance | एम्बुलेंस | |
| 368 | `noneYet` | None is registered for you yet | आपके लिए अभी कोई दर्ज नहीं है | |
| 369 | `languageVoice` | Language and voice | भाषा और आवाज़ | |
| 370 | `mapHere` | Map on this device | इस डिवाइस का नक्शा | |
| 371 | `password` | For a password reset, contact your administrator. | पासवर्ड बदलने के लिए अपने व्यवस्थापक से संपर्क करें। | |
| 372 | `tools` | Tools | साधन | |
| 373 | `signOut` | Sign out | साइन आउट | |
| 374 | `more` | More | और | |
| 375 | gate | Gate on <road>, near <place> | <road> पर गेट, <place> के पास | |
| 376 | gate | (110 m south-east of it) | (वहाँ से 110 मीटर दक्षिण-पूर्व) | |
| 377 | gate | Gate on an unnamed road | बिना नाम की सड़क पर गेट | |
| 378 | gate | no named place within 300 m | 300 मीटर के भीतर कोई नामित जगह नहीं | |
| 379 | `oldLeft` | You have left the old route. | आप पुराने रास्ते से हट गए हैं। | |

379 texts in all. Hindi words that the program only *recognises* in typed notes (such as "सांस", "साल") are not listed: nobody sees them.
