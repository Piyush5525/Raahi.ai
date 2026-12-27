"""Words of the transfer workflow, English and Hindi. THE HINDI HAS NOT BEEN CHECKED BY A PERSON.
No phrase may promise a clear road or ask a driver to go faster."""


def two(en, hi):
    return {"en": en, "hi": hi}


PRIORITIES = {"critical": two("Critical", "अति गंभीर"), "urgent": two("Urgent", "तत्काल"), "stable": two("Stable", "स्थिर")}
NEEDS = {
    "icu_bed": two("ICU bed", "आईसीयू बेड"), "ventilator": two("Ventilator", "वेंटिलेटर"), "oxygen": two("Oxygen", "ऑक्सीजन"),
    "blood": two("Blood", "खून"), "specialist": two("Specialist doctor", "विशेषज्ञ डॉक्टर"), "cath_lab": two("Cath lab", "कैथ लैब"),
    "operation_theatre": two("Operation theatre", "ऑपरेशन थिएटर"), "other": two("Other", "अन्य"),
}
AGE_GROUPS = {
    "newborn": two("Newborn (under 28 days)", "नवजात (28 दिन से कम)"), "child": two("Child (under 12)", "बच्चा (12 से कम)"),
    "teen": two("12 to 17", "12 से 17"), "adult": two("18 to 59", "18 से 59"), "senior": two("60 or older", "60 या अधिक"),
    "unknown": two("Not known", "पता नहीं"),
}
AMBULANCE_TYPES = {"basic": two("Basic life support", "बेसिक लाइफ सपोर्ट"), "advanced": two("Advanced life support", "एडवांस्ड लाइफ सपोर्ट")}
EQUIPMENT = {
    "stretcher": two("Stretcher", "स्ट्रेचर"), "oxygen": two("Oxygen", "ऑक्सीजन"), "ventilator": two("Ventilator", "वेंटिलेटर"),
    "monitor": two("Heart monitor", "हार्ट मॉनिटर"), "blood_box": two("Cold box for blood", "खून के लिए ठंडा डिब्बा"),
}
HELP = {"breakdown": two("Vehicle breakdown", "गाड़ी खराब"), "medical": two("Medical help", "चिकित्सा मदद"),
        "blocked": two("Road blocked", "रास्ता बंद"), "other": two("Help needed", "मदद चाहिए")}
CHECK_STATES = {"not_started": two("Not started", "शुरू नहीं"), "arranging": two("Arranging", "इंतज़ाम हो रहा है"), "ready": two("Ready", "तैयार")}
# the driver's steps, in the only order the server accepts
STEPS = {
    "accepted": two("Accept", "स्वीकार करें"), "started": two("Start", "शुरू करें"),
    "reached_patient": two("Reached patient", "मरीज़ के पास पहुँचे"), "patient_on_board": two("Patient on board", "मरीज़ गाड़ी में"),
    "on_the_way": two("Leave for hospital", "अस्पताल के लिए निकलें"), "reached_hospital": two("Reached hospital", "अस्पताल पहुँचे"),
    "handover_done": two("Handover done", "मरीज़ सौंप दिया"),
}
STEP_ORDER = list(STEPS)
DONE = {
    "accepted": two("The driver accepted the job.", "चालक ने काम स्वीकार किया।"),
    "started": two("The ambulance started for the patient.", "एम्बुलेंस मरीज़ के लिए निकली।"),
    "reached_patient": two("The ambulance reached the patient.", "एम्बुलेंस मरीज़ के पास पहुँची।"),
    "patient_on_board": two("The patient is on board.", "मरीज़ एम्बुलेंस में है।"),
    "on_the_way": two("The ambulance left for the hospital.", "एम्बुलेंस अस्पताल के लिए निकली।"),
    "reached_hospital": two("The ambulance reached the hospital.", "एम्बुलेंस अस्पताल पहुँची।"),
    "handover_done": two("The driver handed the patient over.", "चालक ने मरीज़ सौंप दिया।"),
}
DIRECTIONS = {"N": two("north", "उत्तर"), "NE": two("north-east", "उत्तर-पूर्व"), "E": two("east", "पूर्व"),
              "SE": two("south-east", "दक्षिण-पूर्व"), "S": two("south", "दक्षिण"), "SW": two("south-west", "दक्षिण-पश्चिम"),
              "W": two("west", "पश्चिम"), "NW": two("north-west", "उत्तर-पश्चिम")}

# event type -> words; {names} are filled in by `say`
EVENTS = {
    "referral_received": two("New {priority} transfer request, patient {code}.", "नया ट्रांसफ़र अनुरोध ({priority}), मरीज़ {code}।"),
    "hospital_reminder": two("Please answer: patient {code} is waiting.", "कृपया जवाब दें: मरीज़ {code} इंतज़ार में है।"),
    "hospital_no_answer": two("{hospital} has not answered yet. You can wait or choose another hospital.",
                              "{hospital} ने अभी जवाब नहीं दिया। आप इंतज़ार करें या दूसरा अस्पताल चुनें।"),
    "hospital_accepted": two("{hospital} accepted the patient.", "{hospital} ने मरीज़ को स्वीकार किया।"),
    "hospital_accepted_with_limits": two("{hospital} accepted with limits. Read them.", "{hospital} ने सीमाओं के साथ स्वीकार किया। उन्हें पढ़ें।"),
    "hospital_declined": two("{hospital} cannot take the patient. Another hospital is being chosen.",
                             "{hospital} मरीज़ को नहीं ले सकता। दूसरा अस्पताल चुना जा रहा है।"),
    "hospital_changed": two("The hospital has changed. Go to {hospital}.", "अस्पताल बदल गया है। {hospital} जाएँ।"),
    "request_withdrawn": two("Patient {code} is no longer coming to your hospital.", "मरीज़ {code} अब आपके अस्पताल नहीं आ रहा।"),
    "job_assigned": two("New job. Pick up from {pickup}.", "नया काम। {pickup} से मरीज़ को लें।"),
    "job_withdrawn": two("This job was given to another ambulance.", "यह काम दूसरी एम्बुलेंस को दिया गया।"),
    "ambulance_assigned": two("Ambulance {ambulance} is assigned.", "एम्बुलेंस {ambulance} तय हुई।"),
    "step_done": two("{step}", "{step}"),
    "equipment_warning": two("Ambulance {ambulance}: missing {items}.", "एम्बुलेंस {ambulance}: {items} नहीं है।"),
    "help_needed": two("Ambulance {ambulance} needs help: {kind}.", "एम्बुलेंस {ambulance} को मदद चाहिए: {kind}।"),
    "help_seen": two("The ambulance service has seen your call for help.", "एम्बुलेंस सेवा ने आपकी मदद की माँग देख ली है।"),
    "ambulance_left": two("The ambulance has left. About {minutes} minutes (estimate).", "एम्बुलेंस निकल गई है। लगभग {minutes} मिनट (अनुमान)।"),
    "ambulance_near": two("The ambulance is about {minutes} minutes away (estimate).", "एम्बुलेंस लगभग {minutes} मिनट दूर है (अनुमान)।"),
    "ambulance_arrived": two("The ambulance has arrived.", "एम्बुलेंस पहुँच गई है।"),
    "readiness_changed": two("{hospital} is still arranging: {missing}.", "{hospital} में अभी तैयारी बाकी: {missing}।"),
    "hospital_ready": two("{hospital} is ready. Use {gate}.", "{hospital} तैयार है। {gate} से आएँ।"),
    "emergency_started": two("Ambulance {ambulance}: emergency, heading {direction}.",
                             "एम्बुलेंस {ambulance}: आपात स्थिति, दिशा {direction}।"),
    "emergency_updated": two("Ambulance {ambulance}: the route has changed, now heading {direction}.",
                             "एम्बुलेंस {ambulance}: रास्ता बदला, अब दिशा {direction}।"),
    "emergency_ended": two("Ambulance {ambulance}: the emergency is over.", "एम्बुलेंस {ambulance}: आपात स्थिति समाप्त।"),
    "authority_acknowledged": two("Traffic police have seen the emergency.", "ट्रैफ़िक पुलिस ने सूचना देख ली है।"),
    "authority_clearing": two("Traffic police say they are clearing the way. Keep driving with care.",
                              "ट्रैफ़िक पुलिस रास्ता साफ़ करा रही है। सावधानी से चलाएँ।"),
    "public_alert_started": two("SIMULATED public alert started on {road}.", "{road} पर नकली (SIMULATED) सार्वजनिक सूचना शुरू।"),
    "public_alert_moved": two("SIMULATED public alert moved on: {road}.", "नकली (SIMULATED) सार्वजनिक सूचना आगे बढ़ी: {road}।"),
    "public_alert_ended": two("SIMULATED public alert ended on {road}.", "{road} पर नकली (SIMULATED) सार्वजनिक सूचना समाप्त।"),
    "handover_reminder": two("Has patient {code} arrived? Please tap Patient received.", "क्या मरीज़ {code} पहुँच गया? कृपया ‘मरीज़ मिल गया’ दबाएँ।"),
    "driver_handover_reminder": two("The hospital has confirmed patient {code}. If you have finished, tap Handover done.",
                                    "अस्पताल ने मरीज़ {code} की पुष्टि कर दी है। काम पूरा हो गया हो तो ‘मरीज़ सौंप दिया’ दबाएँ।"),
    "ambulance_still_busy": two("Ambulance {ambulance} is still marked busy, {minutes} minutes after the hospital confirmed the patient. Call the crew. If they have finished, free it.",
                                "अस्पताल की पुष्टि के {minutes} मिनट बाद भी एम्बुलेंस {ambulance} व्यस्त दिख रही है। चालक दल से बात करें। काम पूरा हो गया हो तो उसे खाली करें।"),
    "ambulance_freed": two("The ambulance service marked ambulance {ambulance} as free.", "एम्बुलेंस सेवा ने एम्बुलेंस {ambulance} को खाली कर दिया है।"),
    "patient_received": two("{hospital} confirms: patient {code} was received.", "{hospital} ने पुष्टि की: मरीज़ {code} मिल गया।"),
    "patient_not_arrived": two("{hospital} says patient {code} has NOT arrived. Call ambulance {ambulance} now.",
                               "{hospital} के अनुसार मरीज़ {code} नहीं पहुँचा। एम्बुलेंस {ambulance} से तुरंत बात करें।"),
    "case_closed_unconfirmed": two("Patient {code}: closed, not confirmed by hospital.", "मरीज़ {code}: केस बंद, अस्पताल ने पुष्टि नहीं की।"),
    "basic_ambulance_assigned": two("Basic ambulance {ambulance} is coming, though an advanced one was asked for. Missing: {items}.",
                                    "एडवांस्ड की जगह बेसिक एम्बुलेंस {ambulance} आ रही है। इसमें नहीं है: {items}।"),
    "public_alerts_changed": two("SIMULATED public alerts for ambulance {ambulance}: {state}.", "एम्बुलेंस {ambulance} की नकली (SIMULATED) सार्वजनिक सूचनाएँ: {state}।"),
    "public_approval_needed": two("Ambulance {ambulance} has a new destination. Approve the SIMULATED public alerts again.",
                                  "एम्बुलेंस {ambulance} की मंज़िल बदल गई। नकली (SIMULATED) सार्वजनिक सूचनाओं की फिर से मंज़ूरी दें।"),
    "case_closed": two("Transfer finished for patient {code}.", "मरीज़ {code} का ट्रांसफ़र पूरा हुआ।"),
    "case_cancelled": two("The transfer was cancelled.", "ट्रांसफ़र रद्द किया गया।"),
}
PUBLIC_ALERT = two("Ambulance coming on {road}. Please keep left and give way.",
                   "{road} पर एम्बुलेंस आ रही है। कृपया बाईं ओर रहें और रास्ता दें।")
PUBLIC_STATES = {"approved": two("approved for this trip", "इस यात्रा के लिए मंज़ूर"), "paused": two("paused", "रोकी गईं"),
                 "stopped": two("stopped", "बंद")}
NOTHING = two("nothing on our list", "हमारी सूची में से कुछ नहीं")
PRIVACY = two("Do not type the patient's name, phone number or address.", "मरीज़ का नाम, फ़ोन नंबर या पता न लिखें।")
FREE_TEXT = {  # every field a person can type freely in, by the call it belongs to
    "from_note": ["text"], "referral": ["reason", "other_need", "contact_person", "note"], "answer": ["reason", "limits"],
    "change_hospital": ["reason"], "cancel": ["reason"], "free_ambulance": ["reason"], "assign": ["reason", "basic_reason"], "checklist": ["who"], "gate": ["gate"],
    "not_arrived": ["note"]}
NO_ROAD = two("this road", "इस सड़क")
URGENT = {"referral_received", "hospital_reminder", "hospital_no_answer", "hospital_declined", "hospital_changed",
          "job_assigned", "job_withdrawn", "help_needed", "emergency_started", "case_cancelled", "handover_reminder",
          "patient_not_arrived", "driver_handover_reminder", "ambulance_still_busy", "basic_ambulance_assigned", "public_approval_needed"}


def fill(words, **names):
    """Each name is a plain text, or its own {en, hi}."""
    return {lang: words[lang].format(**{k: v[lang] if isinstance(v, dict) else v for k, v in names.items()})
            for lang in ("en", "hi")}


def join(items):
    return {lang: ", ".join(i[lang] for i in items) for lang in ("en", "hi")}
