// English and Hindi. THE HINDI HAS NOT BEEN REVIEWED BY A PERSON: have a fluent speaker check it before real use.
// No phrase may promise a green light or ask the driver to go faster.

export type Lang = "en" | "hi";

const en = {
  title: "Raahi.ai driver", signIn: "Driver sign in", name: "Name", password: "Password", go: "Sign in",
  signOut: "Sign out", preferences: "Preferences", back: "Back", search: "Search hospitals",
  startFrom: "Start from (SIMULATED position)", destination: "Destination", noMatch: "No hospital matches.",
  loading: "Loading…", hospitalNote: "From OpenStreetMap only: says nothing about beds, an emergency department or readiness.",
  preview: "Route preview", startNav: "Start navigation", cancel: "Cancel", distance: "Distance",
  eta: "Time left", etaRange: "range", estimate: "Estimate, not validated for ambulances", remaining: "Remaining",
  sources: "Speeds used", srcA: "recent bus", srcB: "usual bus", srcC: "road-type median", srcD: "assumption",
  mute: "Mute voice", unmute: "Unmute voice", report: "Report incident", end: "End trip", ended: "Trip complete",
  newTrip: "New trip", simulated: "SIMULATED ambulance position", gpsOff: "Simulate GPS loss", gpsOn: "Restore GPS",
  gpsLost: "GPS lost. The position shown is old.", offline: "Connection lost. The route on screen may be out of date.",
  noRoute: "No legal route. Do not follow the old route. Use crew judgement or contact control.",
  routeChanged: "New route. It is on your screen.",
  tripGone: "This trip is no longer on the server. Do not follow its route. Start a new trip.",
  withdrawn: "GPS lost and your route ahead is blocked. Route withdrawn until GPS returns. Do not follow it.",
  warning: "Unconfirmed report on your route", partialAhead: "Part of the road ahead is blocked",
  gate: "The route passes a gate that may be locked",
  gateCount: "Gates on this route", lockedGate: "No confirmed route: locked gate. Do not follow the old route. Contact control.",
  wrongWay: "You are moving against a one-way road. Stop when it is safe.", simWrong: "Simulate wrong way",
  simRight: "Drive forward again",
  offer: "Another route could save about {min} minutes.", accept: "Use new route", reject: "Keep this route",
  offerGone: "That offer is no longer open.", arrived: "Arrived near the destination.",
  turnLeft: "Turn left", turnRight: "Turn right", uturn: "Make a U-turn", cont: "Continue", onto: "onto",
  inM: "In {m}", ahead: "Continue to the destination", unnamed: "unnamed road", waiting: "Waiting for a route",
  reportTitle: "Report an incident", reportWho: "Report only when the vehicle is stopped, or as a passenger.",
  stopped: "The vehicle is stopped", passenger: "I am a passenger", where: "Where", here: "At my position",
  further: "Ahead on my route", what: "What happened", accident: "Accident", breakdown: "Breakdown",
  blockage: "Blockage", other: "Other", pass: "Can vehicles pass?", pClosed: "No, road closed", pPartial: "Partly",
  pUnsure: "Not sure", send: "Send report", sent: "Report sent. An operator will check it.",
  failed: "Not sent", language: "Language", theme: "Screen", day: "Day", night: "Night", auto: "Same as device",
  voice: "Voice", on: "On", off: "Off", simSpeed: "Simulator speed", noHindi: "This device has no Hindi voice installed.",
  review: "Hindi text and voice have not yet been checked by a person.", tripInfo: "Arrived or ended trips keep no track of where you were.",
  menu: "Menu", close: "Close", endQuestion: "End this trip? Guidance will stop.", endYes: "Yes, end trip",
  keepDriving: "Keep driving", demo: "Demo controls", overview: "Overview", follow: "Follow", arrive: "Arrival",
  then: "Then", estimateShort: "Estimate, not validated", hospitals: "Hospitals", clinics: "Clinics and health centres",
  straight: "{d} in a straight line", about: "about {t}", closedMark: "Closed",
  closedAhead: "{road} is closed ahead.", aRoad: "A road", isLocked: "{road} is locked.",
  newRoute: "New route, about {d}.", newRouteSame: "New route, about the same time.", newRouteOnly: "New route.",
  longer: "{n} longer", shorter: "{n} shorter", minuteOne: "1 minute", minuteMany: "{n} minutes",
  reported: "{what} reported ahead on {road}. Not confirmed yet.", confirmedAhead: "{what} ahead on {road}.",
  assumedDelay: "Assumed delay {n}, not measured.",
  wAccident: "Accident", wBreakdown: "Breakdown", wBlockage: "Blockage", wCongestion: "Congestion", wOther: "Problem",
  saves: "New route saves about {n}.", heavyAhead: "Heavy traffic ahead.", accidentAhead: "Accident ahead.",
  problemAhead: "A problem ahead.", fasterNow: "A faster route is open.", keptOld: "Back on your old route.",
  stillTraffic: "Traffic ahead, but this is still the fastest route.",
  stillAccident: "Accident ahead, but this is still the fastest route.", keepOld: "Keep old route",
  bothTimes: "Old route {a} · new route {b}", thisTime: "This route: {a} left",
  theRoundabout: "the roundabout", rbStraight: "At the roundabout, go straight",
  rbExit: "At the roundabout, take the {nth} exit", rbLeft: "At the roundabout, turn left",
  rbRight: "At the roundabout, turn right", nth: "1st,2nd,3rd,4th,5th,6th,7th,8th", mainHospitals: "Main hospitals",
  cannotChoose: "Cannot be chosen until checked",
  simTraffic: "SIMULATED traffic", slow: "Slow", heavy: "Heavy", clear: "Clear all",
  lockedPreview: "No confirmed route: locked gate. Contact control.",
  needsChecking: "Needs checking: may not be hospitals",
  lastKnown: "Based on last known position.", positionAge: "position {n} s old", gpsIsOff: "GPS LOSS IS ON", min: "min", limited: "limited traffic data",
  busData: "Bus data", noBusData: "none, all speeds are assumptions",
  busAge: "bus data {a} min old", noLiveBus: "no bus data from the last 30 min; usual speeds up to {d}",
  describe: "Describe it (optional)", noPatient: "Do not type patient details.", fillFrom: "Fill the form from my text",
  reading: "Reading your text…", helperStarting: "The AI helper is starting. You can fill the form below now.",
  helperOff: "The AI helper is off. Fill the form below.", checkReport: "Check this report",
  aiFilled: "Filled by AI from your text. Check every line.", choose: "Choose…", notNamed: "Not named",
  road: "Road", nearPlace: "Nearby place", direction: "Direction", note: "Note",
  severalMatch: "You wrote “{words}”. Choose which one.", notInMap: "“{words}” is not in our map. Choose.",
  onThatRoad: "On {road}, nearest point ({d})", atThatPlace: "At {place}",
  congestion: "Traffic jam", signalFault: "Signal not working", pOpen: "Yes, road open", pUnstated: "Not stated",
  stillNeeded: "Choose the lines marked “Choose…” to send.",
  whichRoad: "Which road is it?", whichNamed: "{road} (the road you named)", whichAhead: "{road} (ahead on my route)",
  whichHere: "{road} (at my position)", noName: "a road with no name",
  directions: { unknown: "Not stated", N: "North", NE: "North-east", E: "East", SE: "South-east", S: "South",
    SW: "South-west", W: "West", NW: "North-west" } as Record<string, string>,
};

const hi: typeof en = {
  title: "Raahi.ai चालक", signIn: "चालक साइन इन", name: "नाम", password: "पासवर्ड", go: "साइन इन करें",
  signOut: "साइन आउट", preferences: "सेटिंग", back: "वापस", search: "अस्पताल खोजें",
  startFrom: "कहाँ से (काल्पनिक स्थान)", destination: "गंतव्य", noMatch: "कोई अस्पताल नहीं मिला।",
  loading: "लोड हो रहा है…", hospitalNote: "सिर्फ़ OpenStreetMap से: बिस्तर, आपातकालीन विभाग या तैयारी की जानकारी नहीं है।",
  preview: "रास्ता देखें", startNav: "नेविगेशन शुरू करें", cancel: "रद्द करें", distance: "दूरी",
  eta: "बचा समय", etaRange: "सीमा", estimate: "अनुमान, एम्बुलेंस के लिए जाँचा नहीं गया", remaining: "शेष",
  sources: "इस्तेमाल की गई गति", srcA: "हाल की बस", srcB: "सामान्य बस", srcC: "सड़क-प्रकार का औसत", srcD: "मान्यता",
  mute: "आवाज़ बंद करें", unmute: "आवाज़ चालू करें", report: "घटना बताएँ", end: "यात्रा खत्म करें", ended: "यात्रा पूरी हुई",
  newTrip: "नई यात्रा", simulated: "काल्पनिक एम्बुलेंस स्थान", gpsOff: "GPS बंद होने का अभ्यास", gpsOn: "GPS वापस लाएँ",
  gpsLost: "GPS नहीं मिल रहा। दिखाया गया स्थान पुराना है।", offline: "कनेक्शन टूट गया। स्क्रीन का रास्ता पुराना हो सकता है।",
  noRoute: "कोई वैध रास्ता नहीं है। पुराने रास्ते पर न चलें। अपने विवेक से काम लें या कंट्रोल से संपर्क करें।",
  routeChanged: "नया रास्ता। वह स्क्रीन पर है।",
  tripGone: "यह यात्रा अब सर्वर पर नहीं है। इसके रास्ते पर न चलें। नई यात्रा शुरू करें।",
  withdrawn: "GPS नहीं मिल रहा और आगे का रास्ता बंद है। GPS आने तक रास्ता हटा दिया गया है। उस पर न चलें।",
  warning: "आपके रास्ते पर अपुष्ट सूचना", partialAhead: "आगे सड़क का कुछ हिस्सा बंद है",
  gate: "रास्ते में एक गेट है जो बंद हो सकता है",
  gateCount: "इस रास्ते के गेट", lockedGate: "कोई पक्का रास्ता नहीं: गेट बंद है। पुराने रास्ते पर न चलें। कंट्रोल से संपर्क करें।",
  wrongWay: "आप एकतरफ़ा सड़क पर उलटी दिशा में चल रहे हैं। सुरक्षित होने पर रुकें।", simWrong: "उलटी दिशा का अभ्यास",
  simRight: "फिर सीधी दिशा में चलें",
  offer: "दूसरा रास्ता लगभग {min} मिनट बचा सकता है।", accept: "नया रास्ता लें", reject: "यही रास्ता रखें",
  offerGone: "वह सुझाव अब उपलब्ध नहीं है।", arrived: "गंतव्य के पास पहुँच गए।",
  turnLeft: "बाएँ मुड़ें", turnRight: "दाएँ मुड़ें", uturn: "यू-टर्न लें", cont: "आगे बढ़ें", onto: "—",
  inM: "{m} बाद", ahead: "गंतव्य की ओर चलते रहें", unnamed: "बिना नाम की सड़क", waiting: "रास्ते की प्रतीक्षा",
  reportTitle: "घटना की सूचना", reportWho: "सूचना तभी दें जब वाहन रुका हो, या आप सवारी हों।",
  stopped: "वाहन रुका हुआ है", passenger: "मैं सवारी हूँ", where: "कहाँ", here: "मेरे स्थान पर",
  further: "मेरे रास्ते में आगे", what: "क्या हुआ", accident: "दुर्घटना", breakdown: "वाहन खराब",
  blockage: "रुकावट", other: "अन्य", pass: "क्या वाहन निकल सकते हैं?", pClosed: "नहीं, सड़क बंद है", pPartial: "आंशिक रूप से",
  pUnsure: "पता नहीं", send: "सूचना भेजें", sent: "सूचना भेज दी गई। ऑपरेटर जाँच करेगा।",
  failed: "नहीं भेजा गया", language: "भाषा", theme: "स्क्रीन", day: "दिन", night: "रात", auto: "डिवाइस जैसा",
  voice: "आवाज़", on: "चालू", off: "बंद", simSpeed: "सिम्युलेटर गति", noHindi: "इस डिवाइस पर हिंदी आवाज़ नहीं है।",
  review: "हिंदी पाठ और आवाज़ की अभी किसी व्यक्ति ने जाँच नहीं की है।", tripInfo: "पूरी या खत्म यात्रा में आपके स्थान का रिकॉर्ड नहीं रखा जाता।",
  // NEW, NOT YET CHECKED BY A PERSON: see docs/hindi_review.md
  menu: "मेनू", close: "बंद करें", endQuestion: "यह यात्रा खत्म करें? रास्ता बताना बंद हो जाएगा।", endYes: "हाँ, यात्रा खत्म करें",
  keepDriving: "चलते रहें", demo: "अभ्यास के बटन", overview: "पूरा रास्ता", follow: "वाहन के साथ", arrive: "पहुँचने का समय",
  then: "फिर", estimateShort: "अनुमान, जाँचा नहीं गया", hospitals: "अस्पताल", clinics: "क्लिनिक और स्वास्थ्य केंद्र",
  straight: "सीधी रेखा में {d}", about: "लगभग {t}", closedMark: "बंद",
  closedAhead: "आगे {road} बंद है।", aRoad: "एक सड़क", isLocked: "{road} बंद है।",
  newRoute: "नया रास्ता, लगभग {d}।", newRouteSame: "नया रास्ता, समय लगभग उतना ही।", newRouteOnly: "नया रास्ता।",
  longer: "{n} ज़्यादा", shorter: "{n} कम", minuteOne: "1 मिनट", minuteMany: "{n} मिनट",
  reported: "आगे {road} पर {what} की सूचना। अभी पुष्टि नहीं हुई।", confirmedAhead: "आगे {road} पर {what}।",
  assumedDelay: "अनुमानित देरी {n}, मापी नहीं गई।",
  wAccident: "दुर्घटना", wBreakdown: "वाहन खराबी", wBlockage: "रुकावट", wCongestion: "जाम", wOther: "समस्या",
  saves: "नया रास्ता लगभग {n} बचाता है।", heavyAhead: "आगे भारी ट्रैफ़िक।", accidentAhead: "आगे दुर्घटना।",
  problemAhead: "आगे समस्या है।", fasterNow: "एक तेज़ रास्ता खुल गया है।", keptOld: "आप पुराने रास्ते पर हैं।",
  stillTraffic: "आगे ट्रैफ़िक है, पर यही रास्ता अब भी सबसे तेज़ है।",
  stillAccident: "आगे दुर्घटना है, पर यही रास्ता अब भी सबसे तेज़ है।", keepOld: "पुराना रास्ता रखें",
  bothTimes: "पुराना रास्ता {a} · नया रास्ता {b}", thisTime: "यह रास्ता: {a} बाकी",
  theRoundabout: "गोल चक्कर", rbStraight: "गोल चक्कर पर सीधे जाएँ",
  rbExit: "गोल चक्कर से {nth} निकास लें", rbLeft: "गोल चक्कर पर बाएँ मुड़ें",
  rbRight: "गोल चक्कर पर दाएँ मुड़ें", nth: "पहला,दूसरा,तीसरा,चौथा,पाँचवाँ,छठा,सातवाँ,आठवाँ", mainHospitals: "मुख्य अस्पताल",
  cannotChoose: "जाँच होने तक चुना नहीं जा सकता",
  simTraffic: "नकली (SIMULATED) ट्रैफ़िक", slow: "धीमा", heavy: "भारी", clear: "सब साफ़ करें",
  lockedPreview: "कोई पक्का रास्ता नहीं: गेट बंद है। कंट्रोल से संपर्क करें।",
  needsChecking: "जाँच ज़रूरी: शायद अस्पताल नहीं",
  lastKnown: "पिछली ज्ञात स्थिति के आधार पर।", positionAge: "स्थान {n} से. पुराना", gpsIsOff: "GPS बंद है (अभ्यास)", min: "मिनट", limited: "ट्रैफ़िक की जानकारी कम है",
  busData: "बस डेटा", noBusData: "कोई नहीं, सभी गति अनुमान हैं",
  busAge: "बस डेटा {a} मिनट पुराना", noLiveBus: "पिछले 30 मिनट का बस डेटा नहीं; सामान्य गति {d} तक की",
  describe: "घटना लिखें (वैकल्पिक)", noPatient: "मरीज़ की जानकारी न लिखें।", fillFrom: "मेरे लिखे से फ़ॉर्म भरें",
  reading: "आपका लिखा पढ़ा जा रहा है…", helperStarting: "AI सहायक चालू हो रहा है। आप नीचे फ़ॉर्म अभी भर सकते हैं।",
  helperOff: "AI सहायक बंद है। नीचे फ़ॉर्म भरें।", checkReport: "यह सूचना जाँचें",
  aiFilled: "AI ने आपके लिखे से भरा है। हर पंक्ति जाँचें।", choose: "चुनें…", notNamed: "नाम नहीं बताया",
  road: "सड़क", nearPlace: "पास की जगह", direction: "दिशा", note: "टिप्पणी",
  severalMatch: "आपने “{words}” लिखा। कौन-सा, चुनें।", notInMap: "“{words}” हमारे नक्शे में नहीं है। चुनें।",
  onThatRoad: "{road} पर, सबसे पास की जगह ({d})", atThatPlace: "{place} पर",
  congestion: "ट्रैफ़िक जाम", signalFault: "सिग्नल खराब", pOpen: "हाँ, सड़क खुली है", pUnstated: "नहीं बताया",
  stillNeeded: "भेजने के लिए “चुनें…” वाली पंक्तियाँ चुनें।",
  whichRoad: "कौन-सी सड़क है?", whichNamed: "{road} (जो आपने लिखी)", whichAhead: "{road} (मेरे रास्ते पर आगे)",
  whichHere: "{road} (मेरी जगह पर)", noName: "बिना नाम की सड़क",
  directions: { unknown: "नहीं बताया", N: "उत्तर", NE: "उत्तर-पूर्व", E: "पूर्व", SE: "दक्षिण-पूर्व", S: "दक्षिण",
    SW: "दक्षिण-पश्चिम", W: "पश्चिम", NW: "उत्तर-पश्चिम" } as Record<string, string>,
};

export const TEXT: Record<Lang, typeof en> = { en, hi };
export type Words = typeof en;

const SIDES: Record<string, string> = { north: "उत्तर", "north-east": "उत्तर-पूर्व", east: "पूर्व", "south-east": "दक्षिण-पूर्व",
  south: "दक्षिण", "south-west": "दक्षिण-पश्चिम", west: "पश्चिम", "north-west": "उत्तर-पश्चिम" };

/** A gate's label as the server words it, in the driver's language. Place and road names stay as mapped. */
export function gateText(label: string, lang: Lang) {
  if (lang !== "hi") return label;
  const parts = label.match(/^(.*?) on (.*?)(?:, near (.*?)(?: \((\d+) m ([a-z-]+) of it\))?|, no named place within (\d+) m)?$/);
  if (!parts) return label;
  const [, name, road, place, metres, side, none] = parts;
  const gate = name.replace(/^Gate(?= \(|$)/, "गेट");
  const where = `${road === "an unnamed road" ? TEXT.hi.unnamed : road} पर ${gate}`;
  if (none) return `${where}, ${none} m के भीतर कोई नामित जगह नहीं`;
  if (!place) return where;
  return `${where}, ${place} के पास${metres ? ` (वहाँ से ${metres} m ${SIDES[side] ?? side})` : ""}`;
}

declare global {
  interface Window { __spoken: string[] }
}
window.__spoken = [];

export function hasVoice(lang: Lang) {
  return "speechSynthesis" in window && speechSynthesis.getVoices().some((v) => v.lang.startsWith(lang));
}

export function speak(text: string, lang: Lang, muted: boolean) {
  if (muted) return;
  window.__spoken.push(text);
  if (!("speechSynthesis" in window)) return;
  const say = new SpeechSynthesisUtterance(text);
  say.lang = lang === "hi" ? "hi-IN" : "en-IN";
  speechSynthesis.speak(say);
}
