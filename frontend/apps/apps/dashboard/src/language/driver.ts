import { useLanguage } from './store';

/*
 * Every word a driver reads or hears, in English and Hindi.
 * THE HINDI HAS NOT BEEN CHECKED BY A PERSON: see other/docs/hindi_review.md.
 * No phrase may promise a clear road or ask a driver to go faster.
 */
const en = {
  tabs: { job: ['My job', 'My job'], report: ['Report incident', 'Add report'], practice: ['Practice drive', 'Practice'], account: ['My account', 'Account'], simulation: ['Simulation', 'Simulation'], sources: ['Data sources', 'Sources'], journeys: ['Test journeys', 'Journeys'] } as Record<string, [string, string]>,
  // the job
  job: 'My job', noJob: 'No job right now', none: 'None right now', loading: 'Loading', appear: 'New assignments appear here automatically.',
  next: 'Next: {step}', steps: 'Steps', doneOf: '{n} of {all} done', pickUp: 'Pick up at', driveTo: 'Drive to', min: 'min', estimate: 'estimate',
  now: 'Now', code: 'Code', needs: 'Needs', said: 'Hospital said', entrance: 'Hospital entrance', position: 'Your position', old: 'Old, ', notShared: 'Not shared',
  answers: { waiting: 'No answer yet', accepted: 'Accepted', accepted_with_limits: 'Accepted with limits', declined: 'Declined' },
  thereQ: 'Are you at the hospital?', thereA: 'Your phone is inside its grounds. Tap the button when you have arrived.',
  handed: 'Handed over. The hospital must confirm it.', free: 'Free the map', keepMe: 'Keep me in the middle', whatNeed: 'What do you need?', back: 'Back',
  helpComing: 'Help is coming. Ask again', helpAsked: 'Help was asked', needHelp: 'I need help', helpSent: 'The ambulance service was asked for help',
  previewOnly: 'Route preview with assumed speeds. Not navigation, not checked for ambulances.', noLine: 'No route is shown: it needs your position.', signsFirst: 'Road signs and your judgement come first.',
  equipment: 'Equipment', missing: 'Something is missing', checked: 'Checked', please: 'Please check', tick: 'Tick what is on board', save: 'Save the check',
  priority: { critical: 'Critical', urgent: 'Urgent', stable: 'Stable' },
  // sharing the place
  gps: 'GPS tracking', lastSent: 'Last sent', nothingYet: 'Nothing yet', accuracy: 'Accuracy', again: 'Try again', keepOpen: 'Keep this page open. A browser stops sending when the phone is locked or the page is closed.',
  share: {
    off: ['Off', 'The ambulance service cannot see where you are.'], asking: ['Asking', 'Waiting for this device to give its place. Allow it if the browser asks.'], on: ['On', 'The ambulance service, and the hospitals of your job, see where you are.'],
    denied: ['Not allowed', 'This browser may not use your place. Allow “Location” for this page in the browser’s settings, then try again.'], nowhere: ['No signal', 'This device cannot tell where it is right now. Your last place is shown to others as old.'],
    unsafe: ['Not possible here', 'Browsers share a place only on a secure page (https), or on this computer itself. See LOCAL_SETUP.md for a phone.'], failed: ['Not sent', 'The last place did not reach the server. It is tried again.'],
  } as Record<string, [string, string]>,
  ago: { never: 'never', s: '{n} s ago', min: '{n} min ago', h: '{n} h ago', days: '{n} days ago' },
  // the way
  nextTurn: 'Next turn', atOnce: 'Now', inM: 'In {m}', then: 'Then: {what}', theHospital: 'the hospital', arriving: 'Arriving', metres: 'm', kilometres: 'km',
  left: 'Turn left', right: 'Turn right', slightLeft: 'Keep left', slightRight: 'Keep right', uturn: 'Make a U-turn', cont: 'Continue', onto: '{turn} onto {road}', straightOn: 'Continue straight on', unnamed: 'unnamed road',
  rbStraight: 'At the roundabout, go straight', rbExit: 'At the roundabout, take the {nth} exit', rbLeft: 'At the roundabout, turn left', rbRight: 'At the roundabout, turn right', nth: '1st,2nd,3rd,4th,5th,6th,7th,8th', theRoundabout: 'the roundabout',
  wrongWay: 'You are moving against a one-way road. Stop when it is safe.', gate: 'The route passes a gate that may be locked.', gates: 'Gates on this route', gpsLost: 'GPS lost. The position shown is old.',
  offline: 'Connection lost. The route on screen may be out of date.', routeNew: 'The route has changed.', keepOld: 'Keep the route I had', keptOld: 'Back on your old route.', takeNew: 'Use the new route', oldShut: 'The old route is closed ahead. It cannot be kept.', oldLeft: 'You have left the old route.',
  bothTimes: 'Old route {a} · new route {b}', thisTime: 'This route: {a} left',
  // practice
  practice: 'Practice drive', practiceNote: 'SIMULATED ambulance on the real road map of Gurugram. No patient, no alert, nothing is sent to anybody.', from: 'Start at', to: 'Drive to', choose: 'Choose…', plan: 'Show the route', preview: 'Route preview', start: 'Start the drive', cancel: 'Cancel', end: 'End the drive', endQ: 'End this drive?', endYes: 'Yes, end it', keepDriving: 'Keep driving', ended: 'Drive ended', arrived: 'Arrived near the destination.', newDrive: 'New drive',
  time: 'Time left', arrive: 'Arrival', distance: 'Distance', range: 'Between {a} and {b}', notChecked: 'Estimate, not validated for ambulances.', away: 'This drive is no longer on the server. Do not follow its route. Start a new one.',
  try: 'Try a situation', trySub: 'SIMULATED', lose: 'Lose the GPS', gain: 'Get the GPS back', wrong: 'Drive the wrong way', forward: 'Drive forward again', traffic: 'Traffic on', slow: 'Slow', heavy: 'Heavy', clear: 'Clear', speed: 'Speed', real: 'Real', times: '{n}×', pause: 'Pause', resume: 'Go on', whole: 'Whole route', ride: 'Follow',
  noRoute: 'No legal route. Do not follow the old route. Use crew judgement or contact control.', withdrawn: 'GPS lost and your route ahead is blocked. Route withdrawn until GPS returns. Do not follow it.', lockedGate: 'No confirmed route: locked gate. Do not follow the old route. Contact control.',
  offer: 'Another route could save about {min} minutes.', accept: 'Use the new route', reject: 'Keep this route', offerGone: 'That offer is no longer open.', closedAhead: '{road} is closed ahead.', isLocked: '{road} is locked.', aRoad: 'A road',
  newRoute: 'New route, about {d}.', newSame: 'New route, about the same time.', newOnly: 'New route.', longer: '{n} longer', shorter: '{n} shorter', one: '1 minute', many: '{n} minutes', saves: 'New route saves about {n}.',
  heavyAhead: 'Heavy traffic ahead.', accidentAhead: 'Accident ahead.', problemAhead: 'A problem ahead.', faster: 'A faster route is open.', stillTraffic: 'Traffic ahead, but this is still the fastest route.', stillAccident: 'Accident ahead, but this is still the fastest route.',
  reported: '{what} reported ahead on {road}. Not confirmed yet.', confirmed: '{what} ahead on {road}.', assumed: 'Assumed delay {n}, not measured.', partial: 'Part of the road ahead is blocked: {road}.', lastKnown: 'Based on the last known position.',
  what: { accident: 'Accident', breakdown: 'Breakdown', blockage: 'Blockage', congestion: 'Congestion', other: 'Problem' } as Record<string, string>,
  // a report
  report: 'Report incident', stepOf: 'Step {n} of 4', rSteps: ['Place', 'Type', 'Access', 'Send'], ask: ['Where is it?', 'What happened?', 'Can vehicles pass?', 'Check and send'],
  kind: { accident: 'Accident', blockage: 'Road blocked', breakdown: 'Broken-down vehicle', congestion: 'Heavy traffic', signal_fault: 'Signal not working', other: 'Something else' } as Record<string, string>,
  pass: { open: 'Traffic is moving', partial: 'Some lanes blocked', closed: 'Nothing getting past', unsure: 'Not sure' } as Record<string, string>,
  way: { N: 'North', NE: 'North-east', E: 'East', SE: 'South-east', S: 'South', SW: 'South-west', W: 'West', NW: 'North-west', unknown: 'Not sure' } as Record<string, string>,
  placeIs: 'Place chosen', oneOf: 'One of several roads', noName: 'No named road here', tapAgain: 'Tap the map again to move it.', tapMap: 'Tap the place on the map.', myPlace: 'Use my position', whichRoad: 'Which road?', notSure: 'Not sure', direction: 'Direction of the blocked traffic',
  fPlace: 'Place', fType: 'Type', fAccess: 'Access', fWay: 'Direction', note: 'Note. Optional', stopped: 'We are stopped, or I am not the one driving', unverified: 'Your report is unverified until an operator checks it. It never closes a road by itself.', forward2: 'Next', sending: 'Sending', send: 'Send the report',
  noPlace: 'This browser gives no position here. Tap the place on the map.', placeFail: 'Your position is not available. Tap the place on the map.', firstPlace: 'Tap the place on the map first.', firstKind: 'Choose what happened.', firstPass: 'Choose if vehicles can pass.', stopFirst: 'Stop the ambulance first, or let your partner do this.', already: 'This was already sent', sent: 'Report sent. An operator will check it.',
  aiTitle: 'Or describe it in your own words', aiLabel: 'What do you see?', aiHint: 'For example: accident on Sohna Road near Subhash Chowk, one lane is blocked. Do not type patient details.', aiFill: 'Fill the form from my words', aiReading: 'Reading your words', aiStarting: 'The AI reader is starting. You can fill in the form yourself now.', aiOff: 'The AI reader is off. Fill in the form yourself.', aiFilled: 'Filled in by AI from your words. Check every line.', aiAsk: 'You wrote “{words}”. Which one is it?', aiNone: '“{words}” is not on our map. Tap the place, or choose one nearby.', aiMissing: 'Your words do not say this. Please choose.',
  // the account
  account: 'My account', signedIn: 'Signed in as', role: 'Role', driver: 'Ambulance driver', ambulance: 'Ambulance', noneYet: 'None is registered for you yet', languageVoice: 'Language and voice', mapHere: 'Map on this device', password: 'For a password reset, contact your administrator.', tools: 'Tools', signOut: 'Sign out', more: 'More',
};
export type DriverWords = typeof en;

const hi: DriverWords = {
  tabs: { job: ['मेरा काम', 'मेरा काम'], report: ['घटना बताएँ', 'सूचना दें'], practice: ['अभ्यास यात्रा', 'अभ्यास'], account: ['मेरा खाता', 'खाता'], simulation: ['सिमुलेशन', 'सिमुलेशन'], sources: ['डेटा के स्रोत', 'स्रोत'], journeys: ['जाँच यात्राएँ', 'यात्राएँ'] },
  job: 'मेरा काम', noJob: 'अभी कोई काम नहीं', none: 'अभी कोई नहीं', loading: 'लोड हो रहा है', appear: 'नया काम यहाँ अपने आप दिखेगा।',
  next: 'आगे: {step}', steps: 'चरण', doneOf: '{all} में से {n} पूरे', pickUp: 'मरीज़ को यहाँ से लें:', driveTo: 'यहाँ जाएँ:', min: 'मिनट', estimate: 'अनुमान',
  now: 'अभी', code: 'कोड', needs: 'ज़रूरतें', said: 'अस्पताल का जवाब', entrance: 'अस्पताल का प्रवेश द्वार', position: 'आपका स्थान', old: 'पुराना, ', notShared: 'साझा नहीं है',
  answers: { waiting: 'अभी जवाब नहीं', accepted: 'स्वीकार किया', accepted_with_limits: 'सीमाओं के साथ स्वीकार किया', declined: 'मना किया' },
  thereQ: 'क्या आप अस्पताल पर हैं?', thereA: 'आपका फ़ोन अस्पताल के परिसर के अंदर है। पहुँच गए हों तो बटन दबाएँ।',
  handed: 'मरीज़ सौंप दिया। अब अस्पताल को पुष्टि करनी है।', free: 'नक्शा खुला छोड़ें', keepMe: 'मुझे बीच में रखें', whatNeed: 'आपको क्या चाहिए?', back: 'वापस',
  helpComing: 'मदद आ रही है। फिर माँगें', helpAsked: 'मदद माँगी गई है', needHelp: 'मुझे मदद चाहिए', helpSent: 'एम्बुलेंस सेवा से मदद माँगी गई',
  previewOnly: 'मानी हुई गति पर रास्ते की झलक। यह नेविगेशन नहीं है, एम्बुलेंस के लिए जाँचा नहीं गया।', noLine: 'रास्ता नहीं दिख रहा: इसके लिए आपका स्थान चाहिए।', signsFirst: 'सड़क के संकेत और आपका विवेक सबसे पहले हैं।',
  equipment: 'सामान', missing: 'कुछ कम है', checked: 'जाँचा गया', please: 'कृपया जाँचें', tick: 'जो गाड़ी में है उस पर निशान लगाएँ', save: 'जाँच सहेजें',
  priority: { critical: 'अति गंभीर', urgent: 'तत्काल', stable: 'स्थिर' },
  gps: 'GPS साझा करना', lastSent: 'पिछली बार भेजा', nothingYet: 'अभी कुछ नहीं', accuracy: 'सटीकता', again: 'फिर कोशिश करें', keepOpen: 'यह पेज खुला रखें। फ़ोन लॉक होने या पेज बंद होने पर ब्राउज़र स्थान भेजना बंद कर देता है।',
  share: {
    off: ['बंद', 'एम्बुलेंस सेवा नहीं देख सकती कि आप कहाँ हैं।'], asking: ['पूछ रहा है', 'इस डिवाइस से स्थान मिलने का इंतज़ार है। ब्राउज़र पूछे तो अनुमति दें।'], on: ['चालू', 'एम्बुलेंस सेवा और आपके काम के अस्पताल देख सकते हैं कि आप कहाँ हैं।'],
    denied: ['अनुमति नहीं', 'यह ब्राउज़र आपका स्थान नहीं ले सकता। ब्राउज़र की सेटिंग में इस पेज के लिए “Location” की अनुमति दें, फिर कोशिश करें।'], nowhere: ['सिग्नल नहीं', 'यह डिवाइस अभी नहीं बता सकता कि वह कहाँ है। दूसरों को आपका पिछला स्थान पुराना दिखेगा।'],
    unsafe: ['यहाँ संभव नहीं', 'ब्राउज़र स्थान केवल सुरक्षित पेज (https) पर या इसी कंप्यूटर पर साझा करते हैं। फ़ोन के लिए LOCAL_SETUP.md देखें।'], failed: ['नहीं भेजा गया', 'पिछला स्थान सर्वर तक नहीं पहुँचा। फिर कोशिश हो रही है।'],
  },
  ago: { never: 'कभी नहीं', s: '{n} सेकंड पहले', min: '{n} मिनट पहले', h: '{n} घंटे पहले', days: '{n} दिन पहले' },
  nextTurn: 'अगला मोड़', atOnce: 'अभी', inM: '{m} बाद', then: 'फिर: {what}', theHospital: 'अस्पताल', arriving: 'पहुँच रहे हैं', metres: 'मीटर', kilometres: 'किमी',
  left: 'बाएँ मुड़ें', right: 'दाएँ मुड़ें', slightLeft: 'बाईं ओर रहें', slightRight: 'दाईं ओर रहें', uturn: 'यू-टर्न लें', cont: 'आगे बढ़ें', onto: '{turn}, {road}', straightOn: 'सीधे चलते रहें', unnamed: 'बिना नाम की सड़क',
  rbStraight: 'गोल चक्कर पर सीधे जाएँ', rbExit: 'गोल चक्कर से {nth} निकास लें', rbLeft: 'गोल चक्कर पर बाएँ मुड़ें', rbRight: 'गोल चक्कर पर दाएँ मुड़ें', nth: 'पहला,दूसरा,तीसरा,चौथा,पाँचवाँ,छठा,सातवाँ,आठवाँ', theRoundabout: 'गोल चक्कर',
  wrongWay: 'आप एकतरफ़ा सड़क पर उलटी दिशा में चल रहे हैं। सुरक्षित होने पर रुकें।', gate: 'रास्ते में एक गेट है जो बंद हो सकता है।', gates: 'इस रास्ते के गेट', gpsLost: 'GPS नहीं मिल रहा। दिखाया गया स्थान पुराना है।',
  offline: 'कनेक्शन टूट गया। स्क्रीन का रास्ता पुराना हो सकता है।', routeNew: 'रास्ता बदल गया है।', keepOld: 'मेरा पुराना रास्ता रखें', keptOld: 'आप पुराने रास्ते पर हैं।', takeNew: 'नया रास्ता लें', oldShut: 'पुराना रास्ता आगे बंद है। उसे नहीं रखा जा सकता।', oldLeft: 'आप पुराने रास्ते से हट गए हैं।',
  bothTimes: 'पुराना रास्ता {a} · नया रास्ता {b}', thisTime: 'यह रास्ता: {a} बाकी',
  practice: 'अभ्यास यात्रा', practiceNote: 'गुरुग्राम के असली सड़क-नक्शे पर नकली (SIMULATED) एम्बुलेंस। कोई मरीज़ नहीं, कोई सूचना किसी को नहीं भेजी जाती।', from: 'यहाँ से शुरू', to: 'यहाँ जाएँ', choose: 'चुनें…', plan: 'रास्ता दिखाएँ', preview: 'रास्ता देखें', start: 'यात्रा शुरू करें', cancel: 'रद्द करें', end: 'यात्रा खत्म करें', endQ: 'यह यात्रा खत्म करें?', endYes: 'हाँ, खत्म करें', keepDriving: 'चलते रहें', ended: 'यात्रा खत्म हुई', arrived: 'गंतव्य के पास पहुँच गए।', newDrive: 'नई यात्रा',
  time: 'बचा समय', arrive: 'पहुँचने का समय', distance: 'दूरी', range: '{a} से {b} के बीच', notChecked: 'अनुमान, एम्बुलेंस के लिए जाँचा नहीं गया।', away: 'यह यात्रा अब सर्वर पर नहीं है। इसके रास्ते पर न चलें। नई यात्रा शुरू करें।',
  try: 'एक स्थिति आज़माएँ', trySub: 'नकली (SIMULATED)', lose: 'GPS बंद होने का अभ्यास', gain: 'GPS वापस लाएँ', wrong: 'उलटी दिशा का अभ्यास', forward: 'फिर सीधी दिशा में चलें', traffic: 'इस सड़क पर ट्रैफ़िक', slow: 'धीमा', heavy: 'भारी', clear: 'साफ़ करें', speed: 'गति', real: 'असली', times: '{n}×', pause: 'रोकें', resume: 'जारी रखें', whole: 'पूरा रास्ता', ride: 'वाहन के साथ',
  noRoute: 'कोई वैध रास्ता नहीं है। पुराने रास्ते पर न चलें। अपने विवेक से काम लें या कंट्रोल से संपर्क करें।', withdrawn: 'GPS नहीं मिल रहा और आगे का रास्ता बंद है। GPS आने तक रास्ता हटा दिया गया है। उस पर न चलें।', lockedGate: 'कोई पक्का रास्ता नहीं: गेट बंद है। पुराने रास्ते पर न चलें। कंट्रोल से संपर्क करें।',
  offer: 'दूसरा रास्ता लगभग {min} मिनट बचा सकता है।', accept: 'नया रास्ता लें', reject: 'यही रास्ता रखें', offerGone: 'वह सुझाव अब उपलब्ध नहीं है।', closedAhead: 'आगे {road} बंद है।', isLocked: '{road} बंद है।', aRoad: 'एक सड़क',
  newRoute: 'नया रास्ता, लगभग {d}।', newSame: 'नया रास्ता, समय लगभग उतना ही।', newOnly: 'नया रास्ता।', longer: '{n} ज़्यादा', shorter: '{n} कम', one: '1 मिनट', many: '{n} मिनट', saves: 'नया रास्ता लगभग {n} बचाता है।',
  heavyAhead: 'आगे भारी ट्रैफ़िक।', accidentAhead: 'आगे दुर्घटना।', problemAhead: 'आगे समस्या है।', faster: 'एक तेज़ रास्ता खुल गया है।', stillTraffic: 'आगे ट्रैफ़िक है, पर यही रास्ता अब भी सबसे तेज़ है।', stillAccident: 'आगे दुर्घटना है, पर यही रास्ता अब भी सबसे तेज़ है।',
  reported: 'आगे {road} पर {what} की सूचना। अभी पुष्टि नहीं हुई।', confirmed: 'आगे {road} पर {what}।', assumed: 'अनुमानित देरी {n}, मापी नहीं गई।', partial: 'आगे सड़क का कुछ हिस्सा बंद है: {road}।', lastKnown: 'पिछली ज्ञात स्थिति के आधार पर।',
  what: { accident: 'दुर्घटना', breakdown: 'वाहन खराबी', blockage: 'रुकावट', congestion: 'जाम', other: 'समस्या' },
  report: 'घटना बताएँ', stepOf: '4 में से चरण {n}', rSteps: ['जगह', 'प्रकार', 'रास्ता', 'भेजें'], ask: ['यह कहाँ है?', 'क्या हुआ?', 'क्या वाहन निकल सकते हैं?', 'जाँचें और भेजें'],
  kind: { accident: 'दुर्घटना', blockage: 'सड़क बंद', breakdown: 'वाहन खराब', congestion: 'भारी ट्रैफ़िक', signal_fault: 'सिग्नल खराब', other: 'कुछ और' },
  pass: { open: 'ट्रैफ़िक चल रहा है', partial: 'कुछ लेन बंद हैं', closed: 'कोई वाहन नहीं निकल सकता', unsure: 'पता नहीं' },
  way: { N: 'उत्तर', NE: 'उत्तर-पूर्व', E: 'पूर्व', SE: 'दक्षिण-पूर्व', S: 'दक्षिण', SW: 'दक्षिण-पश्चिम', W: 'पश्चिम', NW: 'उत्तर-पश्चिम', unknown: 'पता नहीं' },
  placeIs: 'जगह चुनी गई', oneOf: 'कई सड़कों में से एक', noName: 'यहाँ कोई नाम वाली सड़क नहीं', tapAgain: 'जगह बदलने के लिए नक्शे को फिर छुएँ।', tapMap: 'नक्शे पर जगह को छुएँ।', myPlace: 'मेरा स्थान लें', whichRoad: 'कौन-सी सड़क?', notSure: 'पता नहीं', direction: 'रुके हुए ट्रैफ़िक की दिशा',
  fPlace: 'जगह', fType: 'प्रकार', fAccess: 'रास्ता', fWay: 'दिशा', note: 'टिप्पणी। वैकल्पिक', stopped: 'वाहन रुका हुआ है, या मैं नहीं चला रहा/रही हूँ', unverified: 'ऑपरेटर की जाँच होने तक आपकी सूचना अपुष्ट है। इससे अपने आप कोई सड़क बंद नहीं होती।', forward2: 'आगे', sending: 'भेजा जा रहा है', send: 'सूचना भेजें',
  noPlace: 'यह ब्राउज़र यहाँ स्थान नहीं देता। नक्शे पर जगह को छुएँ।', placeFail: 'आपका स्थान नहीं मिल रहा। नक्शे पर जगह को छुएँ।', firstPlace: 'पहले नक्शे पर जगह को छुएँ।', firstKind: 'चुनें कि क्या हुआ।', firstPass: 'चुनें कि वाहन निकल सकते हैं या नहीं।', stopFirst: 'पहले एम्बुलेंस रोकें, या अपने साथी से यह करवाएँ।', already: 'यह पहले ही भेजा जा चुका है', sent: 'सूचना भेज दी गई। ऑपरेटर जाँच करेगा।',
  aiTitle: 'या अपने शब्दों में लिखें', aiLabel: 'आप क्या देख रहे हैं?', aiHint: 'जैसे: सोहना रोड पर सुभाष चौक के पास दुर्घटना, एक लेन बंद है। मरीज़ की जानकारी न लिखें।', aiFill: 'मेरे लिखे से फ़ॉर्म भरें', aiReading: 'आपका लिखा पढ़ा जा रहा है', aiStarting: 'AI सहायक चालू हो रहा है। आप फ़ॉर्म अभी खुद भर सकते हैं।', aiOff: 'AI सहायक बंद है। फ़ॉर्म खुद भरें।', aiFilled: 'AI ने आपके लिखे से भरा है। हर पंक्ति जाँचें।', aiAsk: 'आपने “{words}” लिखा। कौन-सा है?', aiNone: '“{words}” हमारे नक्शे में नहीं है। जगह को छुएँ, या पास की जगह चुनें।', aiMissing: 'आपके लिखे में यह नहीं है। कृपया चुनें।',
  account: 'मेरा खाता', signedIn: 'साइन इन नाम', role: 'भूमिका', driver: 'एम्बुलेंस चालक', ambulance: 'एम्बुलेंस', noneYet: 'आपके लिए अभी कोई दर्ज नहीं है', languageVoice: 'भाषा और आवाज़', mapHere: 'इस डिवाइस का नक्शा', password: 'पासवर्ड बदलने के लिए अपने व्यवस्थापक से संपर्क करें।', tools: 'साधन', signOut: 'साइन आउट', more: 'और',
};

export const DRIVER: Record<'en' | 'hi', DriverWords> = { en, hi };
/** The words of this device, for the screens of a driver. */
export function useWords() {
  const { lang } = useLanguage();
  return { lang, t: DRIVER[lang] };
}
/** The words for a screen that a driver shares with the staff: staff always read English. */
export const useWordsFor = (role: string) => {
  const own = useWords();
  return role === 'driver' ? own : { lang: 'en' as const, t: en };
};
export const fill = (text: string, names: Record<string, string | number>) => text.replace(/\{(\w+)\}/g, (all, k: string) => (k in names ? String(names[k]) : all));
export const since = (t: DriverWords, s: number | null | undefined) =>
  s === null || s === undefined ? t.ago.never : s < 90 ? fill(t.ago.s, { n: Math.round(s) }) : s < 5400 ? fill(t.ago.min, { n: Math.round(s / 60) }) : s < 129600 ? fill(t.ago.h, { n: Math.round(s / 3600) }) : fill(t.ago.days, { n: Math.round(s / 86400) });
