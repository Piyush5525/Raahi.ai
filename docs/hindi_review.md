# Hindi waiting for a human review

**None of the Hindi in this app has been checked by a person.** A fluent speaker should check it before real use.
These strings are new or changed in design round 1. `{road}`, `{d}` and `{t}` are filled in by the app; place and
road names stay as OpenStreetMap has them.

| key | English | Hindi |
|---|---|---|
| `routeChanged` | New route. It is on your screen. | नया रास्ता। वह स्क्रीन पर है। |
| `menu` | Menu | मेनू |
| `close` | Close | बंद करें |
| `endQuestion` | End this trip? Guidance will stop. | यह यात्रा खत्म करें? रास्ता बताना बंद हो जाएगा। |
| `endYes` | Yes, end trip | हाँ, यात्रा खत्म करें |
| `keepDriving` | Keep driving | चलते रहें |
| `demo` | Demo controls | अभ्यास के बटन |
| `overview` | Overview | पूरा रास्ता |
| `follow` | Follow | वाहन के साथ |
| `arrive` | Arrival | पहुँचने का समय |
| `then` | Then | फिर |
| `estimateShort` | Estimate, not validated | अनुमान, जाँचा नहीं गया |
| `hospitals` | Hospitals | अस्पताल |
| `clinics` | Clinics and health centres | क्लिनिक और स्वास्थ्य केंद्र |
| `straight` | {d} in a straight line | सीधी रेखा में {d} |
| `about` | about {t} | लगभग {t} |
| `closedMark` | Closed | बंद |
| `closedAhead` | {road} closed ahead. | आगे {road} बंद है। |
| `aRoad` | A road | एक सड़क |
| `isLocked` | {road} is locked. | {road} बंद है। |
| `newRoute` | New route, about {d}. | नया रास्ता, लगभग {d}। |
| `newRouteSame` | New route, about the same time. | नया रास्ता, समय लगभग उतना ही। |
| `newRouteOnly` | New route. | नया रास्ता। |
| `lockedPreview` | No confirmed route: locked gate. Contact control. | कोई पक्का रास्ता नहीं: गेट बंद है। कंट्रोल से संपर्क करें। |

Gate labels (`gateText` in [i18n.ts](../web/src/drive/i18n.ts)):

| English | Hindi |
|---|---|
| Gate on <road>, near <place> | <road> पर गेट, <place> के पास |
| (110 m south-east of it) | (वहाँ से 110 m दक्षिण-पूर्व) |
| Gate on an unnamed road | बिना नाम की सड़क पर गेट |
| no named place within 300 m | 300 m के भीतर कोई नामित जगह नहीं |

## AI report form and fixes (also unchecked)

| key | English | Hindi |
|---|---|---|
| `needsChecking` | Needs checking: may not be hospitals | जाँच ज़रूरी: शायद अस्पताल नहीं |
| `busData` | Bus data | बस डेटा |
| `noBusData` | none, all speeds are assumptions | कोई नहीं, सभी गति अनुमान हैं |
| `describe` | Describe it (optional) | घटना लिखें (वैकल्पिक) |
| `noPatient` | Do not type patient details. | मरीज़ की जानकारी न लिखें। |
| `fillFrom` | Fill the form from my text | मेरे लिखे से फ़ॉर्म भरें |
| `reading` | Reading your text… | आपका लिखा पढ़ा जा रहा है… |
| `helperStarting` | The AI helper is starting. You can fill the form below now. | AI सहायक चालू हो रहा है। आप नीचे फ़ॉर्म अभी भर सकते हैं। |
| `helperOff` | The AI helper is off. Fill the form below. | AI सहायक बंद है। नीचे फ़ॉर्म भरें। |
| `checkReport` | Check this report | यह सूचना जाँचें |
| `aiFilled` | Filled by AI from your text. Check every line. | AI ने आपके लिखे से भरा है। हर पंक्ति जाँचें। |
| `choose` | Choose… | चुनें… |
| `notNamed` | Not named | नाम नहीं बताया |
| `road` | Road | सड़क |
| `nearPlace` | Nearby place | पास की जगह |
| `direction` | Direction | दिशा |
| `note` | Note | टिप्पणी |
| `severalMatch` | You wrote “{words}”. Choose which one. | आपने “{words}” लिखा। कौन-सा, चुनें। |
| `notInMap` | “{words}” is not in our map. Choose. | “{words}” हमारे नक्शे में नहीं है। चुनें। |
| `onThatRoad` | On {road}, nearest point ({d}) | {road} पर, सबसे पास की जगह ({d}) |
| `atThatPlace` | At {place} | {place} पर |
| `congestion` | Traffic jam | ट्रैफ़िक जाम |
| `signalFault` | Signal not working | सिग्नल खराब |
| `pOpen` | Yes, road open | हाँ, सड़क खुली है |
| `pUnstated` | Not stated | नहीं बताया |
| `stillNeeded` | Choose the lines marked “Choose…” to send. | भेजने के लिए “चुनें…” वाली पंक्तियाँ चुनें। |

The direction names in the form (उत्तर, दक्षिण, …) also need checking.

## Combined round (not yet checked by a person)

| key | English | Hindi |
|---|---|---|
| `lastKnown` | Based on last known position. | पिछली ज्ञात स्थिति के आधार पर। |
| `positionAge` | position {n} s old | स्थान {n} से. पुराना |
| `gpsIsOff` | GPS LOSS IS ON | GPS बंद है (अभ्यास) |
| `longer` | {n} longer | {n} ज़्यादा |
| `shorter` | {n} shorter | {n} कम |
| `minuteOne` | 1 minute | 1 मिनट |
| `minuteMany` | {n} minutes | {n} मिनट |
| `reported` | {what} reported ahead on {road}. Not confirmed yet. | आगे {road} पर {what} की सूचना। अभी पुष्टि नहीं हुई। |
| `confirmedAhead` | {what} ahead on {road}. | आगे {road} पर {what}। |
| `assumedDelay` | Assumed delay {n}, not measured. | अनुमानित देरी {n}, मापी नहीं गई। |
| `wAccident` | Accident | दुर्घटना |
| `wBreakdown` | Breakdown | वाहन खराबी |
| `wBlockage` | Blockage | रुकावट |
| `wCongestion` | Congestion | जाम |
| `wOther` | Problem | समस्या |
| `saves` | New route saves about {n}. | नया रास्ता लगभग {n} बचाता है। |
| `heavyAhead` | Heavy traffic ahead. | आगे भारी ट्रैफ़िक। |
| `accidentAhead` | Accident ahead. | आगे दुर्घटना। |
| `problemAhead` | A problem ahead. | आगे समस्या है। |
| `fasterNow` | A faster route is open. | एक तेज़ रास्ता खुल गया है। |
| `keptOld` | Back on your old route. | आप पुराने रास्ते पर हैं। |
| `stillTraffic` | Traffic ahead, but this is still the fastest route. | आगे ट्रैफ़िक है, पर यही रास्ता अब भी सबसे तेज़ है। |
| `stillAccident` | Accident ahead, but this is still the fastest route. | आगे दुर्घटना है, पर यही रास्ता अब भी सबसे तेज़ है। |
| `keepOld` | Keep old route | पुराना रास्ता रखें |
| `bothTimes` | Old route {a} · new route {b} | पुराना रास्ता {a} · नया रास्ता {b} |
| `thisTime` | This route: {a} left | यह रास्ता: {a} बाकी |
| `simTraffic` | SIMULATED traffic | नकली (SIMULATED) ट्रैफ़िक |
| `slow` | Slow | धीमा |
| `heavy` | Heavy | भारी |
| `clear` | Clear all | सब साफ़ करें |
| `theRoundabout` | the roundabout | गोल चक्कर |
| `rbStraight` | At the roundabout, go straight | गोल चक्कर पर सीधे जाएँ |
| `rbExit` | At the roundabout, take the {nth} exit | गोल चक्कर से {nth} निकास लें |
| `rbLeft` | At the roundabout, turn left | गोल चक्कर पर बाएँ मुड़ें |
| `rbRight` | At the roundabout, turn right | गोल चक्कर पर दाएँ मुड़ें |
| `nth` | 1st,2nd,3rd,4th,5th,6th,7th,8th | पहला,दूसरा,तीसरा,चौथा,पाँचवाँ,छठा,सातवाँ,आठवाँ |
| `mainHospitals` | Main hospitals | मुख्य अस्पताल |
| `cannotChoose` | Cannot be chosen until checked | जाँच होने तक चुना नहीं जा सकता |
| `closedAhead` (reworded) | {road} is closed ahead. | आगे {road} बंद है। |
