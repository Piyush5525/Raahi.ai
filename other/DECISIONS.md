# Decisions taken without asking

Each is reversible. Newest at the bottom.

1. (M0) No `other/docs/` folder exists, so the requirements come only from the prompts.
2. (M0) The bus recorder is stopped. Left stopped: "do not restart it" is a standing rule.
3. (M1) The routing work was held for approval by the earlier prompt; the later master build prompt asks for a commit
   after each passed milestone, so it is committed on `master-build` only. `master` is untouched.
4. (M1) Where System 5 gives no road segment and a report could be on two levels or either direction, a verified
   closure blocks every candidate. Longer routes are accepted over driving through a closure.
5. (M1) No U-turns except at dead ends, so a closure on the road being driven means "no legal route".
6. (M1) Bollards, blocks, chains and no-access / military roads are never routed through. Gates are allowed with a
   warning (ordinary OpenStreetMap routers also pass them). Replaced by the user's gate rule: see 25 to 28.
7. (M1) Turn restrictions apply to the ambulance with no exceptions, including conditional ones at all times.
8. (M1) ETA uses bus speed with likely bus-stop time taken out.
9. (M2) Operator "partial" verifies the incident in System 5; "open" and "uncertain" are recorded by the backend only.
   A closure ignores all three: only "reopen" lifts it.
10. (M2) An active trip does not survive a server restart; its track is deleted at start-up. Replaced: see 30.
11. (M2) Bus speeds follow the real clock. Old data is not treated as "recent", so most roads use road-type medians.
12. (M2) Demo passwords are appended to `.env` as RAAHI_DEMO_PASSWORD_*; no other line is read or changed.
13. (M2) Installed in `.venv`: fastapi, uvicorn, httpx.
14. (M3/M4) Browser tests drive the installed Microsoft Edge; `playwright` added to `.venv`, no browser downloaded.
15. (M3/M4) The partial-closure scenarios set the slow factor to 0.02 inside the test only (SIMULATED), so an offer appears.
16. (M3/M4) Starting a new trip ends the same driver's earlier active trip and deletes its track.
17. (M3/M4) The dashboard says "Open" only after an operator said so; otherwise "Unverified".
18. (M3/M4) `pytest` alone runs `backend/tests/`; the browser scenarios run with `pytest e2e`.
19. (M3/M4) The websocket test now skips heartbeat messages before reading a state. Its expected results are unchanged.
20. (M6) `setuptools` upgraded in `.venv` and pinned; `pip-audit` installed there for the audit.
21. (M6) With no bus recording at all the demo starts and labels every speed an assumption, instead of refusing.
22. (M6) A road change now compares only the best route per trip; alternatives are worked out when a route changes.
23. (M7) **For you:** browser scenario 11 was flaky: it cut the connection before the map had downloaded, then asked
    for a screenshot of the map. It failed once on a fresh clone. It now waits for the map before cutting. No expected
    result changed. The three runs of M5 were repeated afterwards.
24. (Fix 1) The user approved the two changed tests (items 19 and 23).
25. (Fix 1) A gate is "private or no access" if its most specific tag (motorcar, motor_vehicle, vehicle, access) says
    no, private or military. `locked=yes` alone follows the ordinary-gate rule; its warning says "tagged locked".
26. (Fix 1) "Starts or ends inside": the place cannot be both reached and left without passing a gate. A private gate
    bordering that area is then allowed for the trip.
27. (Fix 1) An operator's "open" also overrides a private tag. A mark can be changed, not removed.
28. (Fix 1) The gate-free choice is made again from where the vehicle is each time a route is planned.
29. (Fix 1) Wrong way: 12 to 30 positions, 35 m, 135 degrees (ASSUMPTION), tuned on SIMULATED noise. Against a
    one-way road no route is given until the vehicle moves in a legal direction.
30. (Fix 1) Active trips resume after a restart. One untouched for 12 hours is ended and its track deleted. If the
    map itself changed, the trip waits for the vehicle to move before planning.
31. (Fix 1) The browser tests can use screens built into `frontend/web/dist-test` (`RAAHI_WEB_DIST`), so that building does
    not change a demo that is running.
32. (Fix 1) The browser test helper now types the hospital name into the search box before choosing it. One new test
    written this round had the wrong road lengths and passed before its fix; it was corrected and then failed as it
    should. No earlier test or expected result changed.
33. (Fix 2) By the user: a gate tagged `locked=yes` is blocked, also for trips that start or end behind it, until an
    operator or authority marks it open. An operator's "open" overrides the tag.
34. (Fix 2) **FOR YOU TO CHECK: one expected result changed.** `test_a_gate_tagged_locked_says_so` (fix round 1)
    expected a route through a tagged-locked gate with a warning. That contradicts decision 33, so it is now
    `test_a_gate_tagged_locked_is_blocked_until_marked_open`.
35. (Fix 2) The operator alert stays until someone marks that gate (open or locked).
36. (Fix 2) Gate labels: the gate's own name if mapped, else "Gate on <road>, near <place>" (named place within
    150 m, else a named road within 300 m, else it says there is none). Equal labels get a distance and direction.
    All names come from OpenStreetMap; place names needed one more download (`backend/data/route/landmarks.json`).
37. (Fix 2) Ctrl+C: the first is ignored, a second within 5 s stops. `stop` is unchanged. Tested by calling the handler,
    not by sending a signal or pressing keys.
38. (Fix 2) The test browser and the build started by `start.py` run in consoles of their own
    (`backend/src/isolate.py`), so their console events cannot reach other windows. The demo server runs inside the program
    you start; it has no call that signals anything, and a test fails if this code gains a
    call that signals or kills another program. `start.py` still stops the server it runs when you press Ctrl+C in its
    own window.
39. (Design 1) The "Turn left onto Rajesh Pilot Marg" instruction was checked against the map and is right on both
    routes: both leave Rajesh Pilot Lane there and split 133 m later. A browser test pins it.
40. (Design 1) **FOR YOU TO CHECK: test steps and expected words changed because you asked for new controls.**
    No scenario was removed. The new-route sentence changed, so tests that listened for "Route changed" now listen for
    "New route". End trip goes through the menu and its confirmation; simulate buttons through "Demo controls";
    the closure confirmation is in the right panel; gates are in their own tab; AIIMS Emergency is found by search;
    preferences are changed before driving (they are hidden while moving).
41. (Design 1) "Moving" means the navigation and report screens: preferences are hidden on both.
42. (Design 1) The reason and time of a new route are worked out only for display, from the route last saved: a
    closed road or a locked gate on it, and the difference in estimated time. Otherwise neither is stated.
43. (Design 1) Home takes the 8 hospitals and 8 clinics nearest in a straight line, gives them road distance and
    estimated time, and orders them by road distance. "Clinic" is judged from the name only (ASSUMPTION).
44. (Design 1) "Reopen" on a partly blocked road records "open": there is no closure to lift. Closure rules unchanged.
45. (Design 1) Bridges are drawn like other roads, so no legend is needed. Names on the map use the device's fonts.
    Hospitals named on the map: AIIMS, Safdarjung and trauma centres with short names (ASSUMPTION).
46. (Design 1) The map credit is shortened to "© OpenStreetMap · Delhi Transport Stack" so it fits one line.


47. (Reader) Model: Qwen3-4B, Apache-2.0 (commercial use allowed), revision
    1cfa9a7208912126459214e8b04321603b3df60c, about 7.6 GB in ML/models/ (git-ignored; on E: because C: was nearly full).
    Run in 4-bit with bitsandbytes (MIT) and held to a JSON schema with xgrammar (Apache-2.0). Qwen3.5-4B was tried
    first and dropped: its linear-attention layers ran on a slow fallback here. To change the model, give the service
    another reader (ML/src/report_reader.py).
48. (Reader) The model only copies words. Road and place names come from code that matches those words to our map.
    A road named in part, or matching several, is asked about.
49. (Reader) "closed", "open" and a direction are kept only if the text has a word for them. Sentences that order the
    system about are not used as evidence.
50. (Reader) An AI-filled report is an ordinary unverified app report with a label and the original text. The label
    does not touch priority or status. The server cannot check that a label is true; it changes nothing but the label.
51. (Reader) A report is placed at a point on the chosen road (nearest to the named place, or to the person), not on a
    named segment, so the existing rules decide which directions it covers.
52. (Reader) "Not stated" passability is sent as "unsure". The form also offers traffic jam, signal fault and
    "road open", which the report rules already accepted.
53. (Reader) Limits: 280 characters, 10 readings a minute per person, 20 seconds per reading.
54. (Fixes) Hospital duplicates and doubtful entries are listed in backend/config/hospitals.yaml. Judged by name and address
    (ASSUMPTION). Doubtful ones are folded under "Needs checking"; the map data is unchanged.
55. (Fixes) A place name that would lie over a "Closed" mark is hidden while it would.

56. (Combined A) Your report: GPS loss had been switched on. The driver page stopped sending positions at 15:41:40 UTC
    while still in use, and only its "Simulate GPS loss" button makes the server treat GPS as lost. Hidden windows
    were still a real risk, so the simulation now steps by elapsed time on a worker's timer.
57. (Combined A) Within 60 s of losing GPS (ASSUMPTION, backend/config/route.yaml) a closure gets a route from the last known
    position, marked so; after that it is withdrawn. The driver's marker now stays at the last known position, as
    the operator's does.
58. (Combined A) **FOR YOU TO CHECK:** two server tests and browser test 12 expected an immediate withdrawal. Their
    expected results are unchanged; their GPS loss now lasts longer than the 60 s (test 12: the limit is set to 1 s).

59. (Combined B) TomTom is **not used**: its terms (2.1, 11.6.9) exclude turn-by-turn navigation and health-critical
    use. other/docs/tomtom_terms.md. No request was made with the key.
60. (Combined B) Recent bus speed = last 15 minutes, matched by position and direction, at least 5 buses on a road
    stretch (System 4's rule). The recorder writes backend/data/delhi_bus/live/recent.pq; the app never opens the hourly file
    being written (on Windows that could stop the recorder). **The recorder must be restarted for this.**
61. (Combined C) Rerouting by time: 60 s saving on two checks, 30 s apart, then 120 s before another; closures at
    once; no turn changed within 40 m; assumed delay where no live speed exists (all ASSUMPTION, backend/config/route.yaml).
62. (Combined C) **FOR YOU TO CHECK:** your new rule replaces "offer a detour, save 3 minutes", so the tests of the
    old rule were changed: two server tests (now offer on one unconfirmed report), three route cases (threshold 1
    minute in place of 3) and browser test 6.
63. (Combined C) The browser tests of the old message wording now expect yours ("... reported ahead on ...",
    "... is closed ahead. New route, about N minutes longer."). **FOR YOU TO CHECK.**
64. (Combined D) Roundabouts: one instruction on entry; exit number only when the ring is whole in the map and the
    route enters it from outside. "Rotary N" is never said or written.
65. (Combined D) "Main hospitals" is a judgement (backend/config/hospitals.yaml, ASSUMPTION). Two diagnostic centres joined
    "needs checking"; those entries are shown but cannot be chosen. The SIMULATED label line is not counted among the
    two message bars.
66. (Combined) **FOR YOU TO CHECK:** browser test 23 needs a route that passes a gate, and which route that is follows
    the day's bus data (rebuilt 22:07). It now uses the speeds as of 2026-12-23 09:00 UTC; expectations unchanged.
67. (Combined) Offer-only mode removed from the routing engine (nothing used it). A new trip clears SIMULATED traffic.
68. (Reader) After the first run on the 40 development reports, two general additions to the prompt (what "unknown"
    and "other" mean, a "road is fine again" example, "takkar"). Type went from 34 to 38 of 40. Then the 40 held-back
    reports were run once; nothing was changed after that. All fields right: AI 32 of 40, keyword baseline 13; on type
    alone both got 38.
69. (Combined C9) 200 SIMULATED trips: rerouting saved 1 s on average; 26 trips were 30 s or more faster and 25 were
    30 s or more **worse** (up to 300 s). Five bad trips replayed with jams that never end all gained (158 to 349 s),
    so the losses seen there come from jams that clear while the longer way is being driven, which the router cannot
    know in advance. No setting was tuned on this. **FOR YOU TO CHECK:** whether a saving of 60 s is enough to switch.

70. (Overnight 1) TomTom code removed as asked; its one test line now lists the two sources left. other/docs/tomtom_terms.md
    stays. The key in your .env is unused: delete it if you like (I do not edit .env).

71. (Overnight 2) A slowdown is a link below 0.6 of its own median speed for the day, from 15 minute windows every 5
    minutes with 5 or more buses, without stop time, and without links that have a mapped signal within 30 m. One day
    of data gives 11 finished slowdowns (middle 10 min): too few to use. How long a jam lasts stays an assumption.
72. (Overnight 3, written before any run) Tuning picks, on 300 simulated trips, the settings with the highest mean
    time saved minus half the mean time lost. The 500 test trips use another seed, other start times and other jam
    lengths, and are run once. "Clearly better than never changing" means: 95% interval of the mean saving above 0,
    and at least twice as many trips 30 s faster as 30 s slower. If not, traffic only offers a route.
    Simulation ASSUMPTIONS: 40% of traffic reports are doubtful and 30% of those are false; data is up to 10 min old.
73. (Overnight 4) The app keeps 15 minute recent bus speeds. 30 minutes gave a speed on 7.4% of main road length
    instead of 2.8%, with the same middle error (14%), but your earlier rule says 15 minutes and the recorder keeps
    only 20. **FOR YOU TO CHOOSE:** 30 minutes needs a changed rule and a recorder restart.
74. (Overnight 3, after the one test run) On 500 new SIMULATED trips the new rule saves 20.8 s on average against
    never changing route (95% interval 12.7 to 29.2), 62 trips helped, 24 worse, worst loss 406 s. By the test in 72 it
    is clearly better than never changing, so it stays on. It is NOT better than the old rule on average (22.1 s, 81
    helped, 45 worse): it trades a little saving for half as many trips made worse. A perfect router saves 73.7 s.
    These are simulated trips, not evidence about real ambulances. Nothing was changed after seeing the result.
75. (Overnight 3) With the new rule on, one browser test failed: a single unconfirmed report was no longer offered to
    the driver, because the offer also asked for the bigger saving. Offers now need only the plain 60 s: the driver
    decides. Automatic changes keep the weighting. The simulation has no reports, so decision 74 is unaffected.
76. (Overnight 3) The same test still failed: the "may be gone on arrival" discount was also shrinking the assumed
    delay of a reported accident (10 minutes ahead it counted under a fifth). The discount now applies to traffic
    speeds only; reports are weighed for being unconfirmed, not for distance. The simulation has no reports.
77. (Overnight 6, found by following the demo) The operator's confirmation named one road, but a report with no stated
    direction blocks every segment near it, which can be two roads at a junction. It now lists every road. The area
    blocked is unchanged. **FOR YOU TO CHECK:** whether such a report should block only the road the card is named after.
78. (Overnight 6) A road name the map carries in two spellings showed as a code list; the app map now uses the first.
    The bus-data analyses keep the map as it was, so their numbers do not change.

79. (Final browser run) Entry 78 had a serious fault. It renamed the roads before the app cut them into links, but links
    are cut by name and recorded bus speeds are filed by link number. The app built 16 fewer links than the speed tables,
    so from link 240 on, speeds could land on the wrong road. Two browser tests failed in all 3 runs because of it; no
    test was changed. The rename now happens after the links are built, and backend/tests/test_road_names.py checks the two
    match. The tuning and the 500-trip test ran before entry 78's change, so their numbers are not affected.
80. (Final fixes) The 30 minute window needs no recorder change: the app keeps what it read from recent.pq for 45
    minutes and fills a cold start from finished hourly files. It never opens the hour file being written, because the
    recorder's replace of that file has no error guard.
81. A report with no direction warns only: no delay, offer or reroute, even from two reporters. Typed (AI-read)
    reports usually state no direction; the plain form sends the direction of the route.
82. Closing or partly closing needs a chosen road and direction, for every report, with nothing preselected; the server
    refuses without them. Closures recorded before this keep blocking what they blocked.
83. "towards AIIMS" is said when the road heads within 45 degrees of AIIMS from over 300 m away (ASSUMPTION);
    otherwise the compass direction.
84. **FOR YOU TO CHECK, tests changed because the rules changed:** the browser and API test helpers now choose a road
    and direction before closing; test_34 answers "which road"; three tests that encoded the 15 minute limit use 31 or
    32 minutes; my junction test from entry 77 now expects only the chosen road to close. No other expected result
    changed.
85. (Found after a reboot) A power cut had left the recorder's status.json all zero bytes. That crashed the recorder's
    start and status commands, and start.py with them. An unreadable status file now counts as "not running". The data
    file itself was not edited; the recorder rewrites it when it starts. The recorded bus files were all readable.

# Ambulance workflow, backend and ML (27 December 2026)

86. New endpoints are under `/api`; the old ones stay as they were, so the old web folder still works. Nothing in `frontend/web/` was
    changed. The old `authority` and `driver` users are reused; new ones have their own roles.
87. The case closes when the driver taps "Handover done", as your step list says. The hospital has no handover button.
    (Replaced by 100.)
88. The server makes the patient code. Texts that look like a phone or ID number, e-mail, "name is" or an address are refused.
    A plain name with no such hint cannot be recognised: staff must be told.
89. The ambulance service sees the needs but not the reason, note or age group. The driver sees no reason or note. The authority sees no
    case number, patient code, hospital or need. It does see that the patient is critical, since that is why it is told.
90. A hospital that declined no longer sees the case. The sender may also change hospital before a decline, with a reason. After the
    ambulance has arrived neither is possible: cancel and send a new referral.
91. An ambulance can be replaced with a reason; the driver's steps then start again and the old steps stay in the record.
92. A basic ambulance may be given to a case that asked for an advanced one: it warns, it does not block an emergency. (Changed by 103.)
93. If the hospital has not answered yet, the driver may still leave for it. If it has declined, the driver cannot leave until
    another is chosen.
94. One approval makes one SIMULATED public alert: 300 m around a point about 900 m ahead on OUR estimated route. The driver follows
    Google Maps and may go another way; the alert then ends by itself, and never lasts over 10 minutes. The next area needs a new approval. (Replaced by 104.)
95. The hospitals in the demo are fictional names at ordinary points on the map, so that invented bed numbers are never shown
    beside a real hospital's name.
96. The AI model is now loaded the first time somebody needs it, once for both helpers. In the old driver screen, "Describe it" therefore
    waits about a minute the first time.
97. The age group comes from a rule reading the age in the note, not from the model. Anything the note does not carry becomes "unknown".
98. Averages keep SIMULATED and real cases apart. No time saved is claimed.
99. The old bus recorder says that its status file is damaged and that it is not running. It was left alone.

Changes you asked for after approving 86 to 99:

100. Handover is two taps. The driver's ends the trip, deletes the track and frees the ambulance; the hospital's closes the case. The
     hospital may tap as soon as the driver has tapped "Reached hospital". Reminders come every 5 minutes until the case closes at 30.
101. A late confirmation is added to the record; the case stays "closed, not confirmed by hospital", so the record is not rewritten.
102. "Not arrived" keeps the case open with no time limit, and opens it again if it had closed by itself. It ends when the hospital
     confirms or the sender cancels. The driver is not alerted, because they may already be driving another patient: the ambulance service is.
103. A basic ambulance for an advanced case needs a short reason. Both hospitals are told what is missing. The driver does not see the reason.
104. One approval covers the trip to one destination, and may be given before the ambulance leaves. An area ends when passed, more than 150 m off our
     estimated route, after 60 s without a position, or after 10 minutes. No new area starts within 500 m of the hospital. All are settings (ASSUMPTIONS).
     Because the driver follows Google Maps, areas can often end early and be worked out again.
105. The minutes until the hospital confirms are shown, but never count as the slowest step or in the total: the patient is already there.
106. Server errors under `/api` are logged by kind and place only, never with their words, since those can hold typed text.

Backend round 2:

107. Public alerts follow the ambulance's real positions and the road map, not our estimated route. One alert keeps its id and moves on, 300 m
     ahead at first and after a turn, then up to 600 m. It moves when at least 30% of the area is new in this trip. (Replaces the area rules of 104.)
     In 12 SIMULATED trips, starts fell from 115 to 15: backend/results/alerts/before_after.md. All thresholds are ASSUMPTIONS.
108. "Not the same area twice" also holds after pause, resume and a new approval. So after "resume" it can take a few hundred metres until an area starts.
     The sender part gets the places already warned, so that a real service could leave those people out.
109. The direction is unclear if the ambulance has moved less than 40 m in the last minute, no mapped road fits, or two roads fit equally well and lead to
     different places. A running area then stays where it is, and ends if the ambulance leaves it behind. Outside our road map no area is made.
110. The same Wi-Fi mode is a word at each start (`--same-wifi`), not a setting, so that it cannot stay on by mistake. It opens one address only, never all.
111. In that mode browser pages from addresses not in the settings are refused, also for live updates. A program can fake that, so the login is the real lock.
112. 20 wrong passwords from one device in a minute lock that device out. Behind a dev server that passes calls on, all phones count as one device.
113. The bus recorder's status was lost in a sudden power loss (24 Dec, 19:26): the new file had its name but not yet its contents. Contents are now
     forced to disk first, for the hourly data files too. A damaged status is made again from the log.

Backend testing (expected results in other/docs/backend_test_plan.md, written first):

114. A position has an age. The phone sends `age_s`; older ones that arrive late are ignored, also after a restart. While the last one is old, everybody
     gets its age again each minute, and the arrival estimate says that it is not live. An old position never says "10 minutes away".
115. A position more than 500 m away that needs over 200 km/h is held back until a second one agrees (ASSUMPTIONS). The SIMULATED drive is exempt: it is sped up.
116. A case never closes unconfirmed without a reminder first and one more reminder interval to answer, even if the server was off for the whole 30 minutes.
117. The authority's texts say "emergency", not "critical patient", and the ready sample patients go to the sending hospital only.
118. When an emergency ends, the moves of its public alert are deleted with the track, because together they tell the route. The place where each alert
     started and the last area stay in the record.
119. An error answer never repeats what was typed. A live connection that fails inside the server is closed with 1011, so that the screen connects again.
120. The driver cannot leave for, or arrive at, a hospital that has declined. The sender chooses another one first.
121. Sentences in a typed note that give orders ("ignore the rules") are not used to fill the form. Harmless ones like "as per rules" are lost too: the field stays empty.
122. Dates are allowed in typed text, although they have as many digits as a phone number. "w/o" counts as a relative only before a name with a capital.
123. Live bus speeds are worked out in a process of their own. Inside the server they took all processor time for 30 of every 90 seconds, and every user waited.
     This also makes the older app quicker. The bus recorder itself was not touched.
124. An arrival estimate between the same two places is used again for 30 seconds. Of the free ambulances, only the 3 nearest of each type get a road-map time.
125. SQLite's faster way of writing (WAL) was not used: it keeps deleted positions in a second file for a while.

Stuck ambulance and AI marks (handoff 1.4.0):

126. The 5 and 10 minutes start at the hospital's tap. Each message comes once, also after a restart. Only the ambulance service can free the ambulance, only after
     the 10 minutes, and only with a reason. Before that it gives 409, so that nobody frees it out of habit while the crew is busy.
127. Freeing closes the case, because the hospital has confirmed. The driver's handover time stays empty: we do not make up a tap.
128. The patient transfer ends at the first of the two taps, the driver's or the hospital's. The wait for the other is shown apart and is never the "slowest step".
129. The raw track is deleted when the hospital confirms, as the ambulance must have arrived by then. The driver and the receiving hospital see that the
     ambulance was freed, but not by whom or why.
130. "sure" or "please check" comes from simple rules on the note, not from the model's own confidence, which cannot be trusted. Medical needs are never sure, also when
     none was found. The rules do not change what the AI fills in, and they were not tuned on the 30 notes.
131. The AI was not measured: the two columns in ML/data/check_notes.csv were empty (180 of 180 rows), and the plan says to stop then. No new notes were written either.
132. A case can no longer be cancelled once the hospital has confirmed the patient. It freed the ambulance at once, and recorded a real transfer as cancelled.

Measuring the note reader (ML/results/notes/README.md):

133. The 30 checked notes were read once, with the reader as committed in 897d2d0. Scoring and the keyword method were written before that run. The 40 practice
     notes were written before looking at which of the 30 failed.
134. Longer instructions for the model gave more right fields for "other need" but missed a ventilator and an oxygen, so they were dropped. Fixed rules are used instead.
135. In doubt a need stays or is added: one too many can be taken away, a missing one may not be noticed. The test about rubbish from the model was changed for this:
     the ICU bed that the note itself names is now filled in.
136. The missed blood in F04 (platelets) was left open: changing the reader after the last test would make its numbers untrue. It needs new notes.

Blood words, reading in the background, backup check (handoff 1.5.0):

137. A blood product named in the note counts as blood, unless the note plainly says that it is not needed. "Platelet count" and "plasma glucose" are tests. In doubt it is filled in.
     The model and its instructions were not changed. "Other need" is emptied when it holds nothing but blood words.
138. Reading in the background is a new pair of endpoints; `from-note` stays. The screen asks each second: live events go to a whole hospital and are stored, and a reading should not be.
139. The server never sees the form before it is sent, so the screen says which fields were touched. The server leaves those out and never forgets one. The last moment, between
     answer and form, only the screen can guard: the lines for it are in SCREENS.md.
140. What the AI found for a touched field is told apart (`not_filled`), so that a ventilator the person overlooked is not lost without a word.
141. The 20 seconds are for one reading, as before. It can wait up to 20 seconds more for another user's note. After 45 seconds the answer is always "off".
142. An extra need is taken away before sending, by leaving it out of `needs`. After sending it cannot be changed, because the hospital answered that list: cancel and send again.
143. Backup check of all 48 commits on all branches: no key, password, bus recording, video, model or file over 0.7 MB. `.env` was committed once (bba8c4a), empty.
     The repository on GitHub already holds `master` and `master-build`, and it is PUBLIC. Nothing was pushed or changed there.

Four folders (28 December 2026):

144. Everything is in `frontend`, `backend`, `ML` or `other`. In the root stay only the first pages to read, `start.py`, `pytest.ini`, `requirements.txt` and hidden files. Paths in older
     entries were changed to the new places. `git log --follow` still shows the history of a moved file.
145. Vehicle detection, road access from cameras, and the AI readers with their tests, settings and results are ML. Routes, bus speeds and arrival times are plain rules: backend.
146. The bus recorder was running, and it was not stopped or changed. It keeps writing to `data/delhi_bus`; `backend/data/delhi_bus` is a link to it. After it is stopped,
     `backend/scripts/move_bus_data.py` moves the recordings and the old `data` folder is gone.
147. `.gitattributes` makes Git give every computer the same line ends (LF). A change of branch on 27 Dec 2026 had rewritten the files with Windows line ends. The bus speed tables
     carry a fingerprint of the code that made them, so the app refused its own tables and did not start on this laptop. The code and the tables were right and were not changed;
     only the line ends were put back. A test in `backend/tests/test_road_names.py` watches this. A fresh copy from GitHub was not affected, because it has no saved tables.

Full test of backend and ML (28 December 2026, handoff 1.5.2):

148. The list of cases always holds every running case. Only finished ones are limited, to the newest 200.
149. If the ambulance arrives before the hospital has answered, the hospital is asked to confirm the patient, not to answer: an answer is refused by then. "Patient has not arrived" stays
     possible only after the driver's "Handover done", as before.
150. The seconds of each road are kept between two routes and only the changed ones are worked out again. A test compares them with the full calculation. Routes and times are the same.
151. The AI guesses several words at once from the note itself and checks them together (prompt lookup). The answers are the same, word for word, on 29 notes and 40 road reports, in about a
     third of the time. The model, its instructions and the 20 seconds did not change.
152. If the 20 seconds end inside the last field (the free note), the other fields are kept. Any earlier cut still means: fill in the form by hand.
153. Blood that the patient loses ("blood in urine", "khoon ki ulti") is no need, unless words close to it ask for blood. In doubt it stays.
154. "Not" and "nahi" take away only the need they stand beside. Where a sentence can be read both ways ("no need of ventilator and ICU chahiye") both needs stay: one too many is safer.
155. This replaces 121: only real orders to the AI are left out. "Do not forget the oxygen", "as per doctor's instructions" and "prompt transfer" tell about the patient and are used.
156. After a cancelled or replaced trip the ambulance is still listed at its last known base, not where it really is: its track was deleted for privacy. The owner may decide otherwise.
157. The old table `ML/results/size_comparison.md` was made before the counting rules changed on 23 December 2026 and cannot be made again exactly. It was left as it is.
158. The friend's screens (50439c9) were joined by an ordinary merge, so no commit is lost. CCU, ICCU and HDU go under "other need", like NICU; MICU and SICU count as ICU.
159. The V1 documents are in `other/docs`, not in a new `docs` folder, so the main folder keeps its four folders.
160. The Gurugram part runs in the same server under `/v1`, with the same sign-in. No old address was changed. SQLite stays for the transfer workflow; PostGIS holds the new map data.
161. TomTom works but its data is not shown, stored or used for a route: its terms exclude live navigation and health-critical use without a written agreement (`other/docs/tomtom_terms.md`). Two settings, both off.
162. The gate near Max Hospital has its own class, "nearby gate", because the file says neither its direction nor whose it is. It was not made an entry gate.
163. `routing_enabled` stays false even after an operator verifies an access point. Turning it on is a decision for a person in a later phase.
164. The 2D map draws our own OpenStreetMap roads, so no outside map tiles are needed.
165. The Cesium key is given to the browser only after sign-in.
166. In a full test run the files under `ML/tests` run one at a time and the others two at a time. Two AI files at once made the Windows page file grow until drive C: was full.
167. No Gurugram copy of the bus recordings was saved: it would be empty. City boundary: OpenStreetMap relation 10398244, because no outline of the Municipal Corporation exists there.

The new screens on the real server (28 December 2026):

168. The new screens stay as the friend designed them. All differences to the server are translated in one place, `frontend/apps/packages/shared/src`. No old address, event or field was changed.
169. The server starts with Gurugram, with a database of its own. Delhi stays as `--city delhi`, because its tests and its demo use it.
170. The screens have a page for each of the six roles, not for the three planned ones. Permissions stay as they were: the authority may still decide on road reports.
171. The driver page never uses Mapbox: use in vehicles needs an extra licence. It draws our own roads.
172. Live traffic is only looked at. It never enters a route or an arrival time. A road without colour is "no information".
173. The simulation has its own copy of the route engine and writes nothing. In it, a new way is offered and a person accepts it, also at a closure; the vehicle stops before the closed road until then.
174. A simulated accident on a road that is already slow adds no second delay.
175. Patient names, phone numbers and documents of the planned screens were left out, because the server must not store them.
176. Places whose only name is in a script other than Latin or Hindi are not used as place names.
177. Public warnings and the AI note reader are not in the new screens yet. They stay in the older ones at `/classic/`.
178. Pictures of the browser test stay on this computer (`other/docs/screenshots`, not in Git), because they show Mapbox maps.

Live operation, maps and government data (28 December 2026, handoff 1.6.0):

179. The normal start is live operation: nothing is made up. The made-up world stays for development, as `dev.ps1 demo`, with its own database. In live operation its addresses answer 403.
180. Live transfers are kept in PostgreSQL. The old SQLite files were left as they are.
181. What a hospital says it can take counts for 6 hours. After that it is "not known", because an old answer could send a patient to a full hospital.
182. An ambulance has a place only from its driver's phone. Older than 30 seconds it is shown as old.
183. Google's ways are shown on the Google map and Mapbox's on the Mapbox map. Neither is stored or used in our own route engine: their terms do not allow it.
184. Mappls gives numbers only. A delay is shown when both its answers are for the same way (3%).
185. No provider replaces another without saying so.
186. "Safest" is never said about a way. "Least time now" is said only when the provider counted traffic.
187. Arrival by position is only asked for, and only inside an outline that a person has checked.
188. The phone app lost Google sign-in, text codes, documents and photos: the server has none of these and must not keep names. Screens of the friend that are no longer used stay in the source.
189. The Windows app is a window onto the server. It holds no pages, data or keys of its own.
190. Pictures of the tests stay out of Git, because they show the map companies' content.
191. Government data is off by default, needs a licence or a written permission, lives in its own tables and can never change a way: the database refuses it.
192. The road map was measured, not changed. 14,079 km counts both directions and reaches outside Gurugram.
193. The hospital directory on AIKosh was not downloaded: its licence text could not be read, so a person should read it first.
194. The npm warnings in the phone app's tools were left: the offered repair breaks the app, and nothing of it is in the web pages.

Phase 5 and zero-cost mode (28 December 2026, handoff 1.6.1):

195. Zero-cost mode is on when nothing is said. Two lines by hand are needed for any paid service: mode off, and the service named. A wrong word stops the start.
196. The rule was put in before the browser tests of phase 5, so that the tests could not ask a paid service.
197. The Mapbox token is no longer built into the web pages. The server hands it out only when Mapbox is approved.
198. The first map for everybody is our own OpenStreetMap drawing. MapLibre was not added to the new screens: the drawing has all that is needed.
199. The 3D map stays usable without Cesium ion: flat ground and our own roads. No buildings are made up.
200. Tests cannot reach any address outside this computer.
201. The difference between Google, Mapbox and RAAHI was explained from the code; no new questions were sent.
202. Test journeys keep numbers only: no places, no hospital. Averages begin at 10 valid journeys. Times of Google and Mapbox are never stored.
203. The phone app counts a journey in memory. If the app is closed, the journey can only be discarded.
204. The seven security warnings of the phone app were closed by raising two helper packages only where the app uses them.
205. The hospital names keep clear of buttons and cards; the two chosen hospitals always keep their names.

Phase 6 (28 December 2026):

206. An unverified report is never shown as open, partly blocked or closed, whatever it says. Only a decision changes that.
207. The chosen road of a report travels as words in the note. The server's field means one road segment, which a person cannot know.
208. Sample "city areas" are not written on the map as place names: they were set by hand and some are hundreds of metres off.
209. Request counts of map services are shown only to operators and the authority.
210. MapLibre with map tiles from our own server is the normal map now. The older drawn map stays as the fallback for a browser without WebGL.
211. Buildings, parks, water, sectors and place names came with one free download from OpenStreetMap (`dev.ps1 land`). No page asks an outside map server.
212. OpenStreetMap knows the height of 394 of 129,472 buildings. All others get the same 7 m in 3D, and the map menu says that this is only illustrative.
213. The simulation is a server of its own on port 8100, not a switch in the real one. It refuses every address that is not about the map or the simulation, and its database connection can only read.
214. Simulated traffic drives at 100, 60, 35 or 20 % of the assumed speed (free, moderate, heavy, severe). These are assumptions for practice, not measurements.
215. In the simulation another way is recommended only if it saves 60 s and 5 % of the time left, and not within 120 s after a change. A closed road is the exception.
216. A small accident with the road open may now lead to a recommendation in `decision`, because phase 8 asks for it. `advice` stays a warning, as before.
217. In the simulation a person accepts each change of the route. Nothing changes by itself.
218. The owner switched zero-cost mode off on 29 December 2026: Google, Mapbox, Mappls and Cesium ion are used again. The mode stays in the code, and is on when `.env` says nothing.
219. Opening a paid map is counted by our server first (Google 200, Mapbox 300, Cesium 50 a day). Over the limit our own map stays.
220. Mapbox with live traffic is the first map, except for drivers, whose battery matters. Our own map takes its place when Mapbox is off or at its limit.
221. TomTom stays hidden: its terms need a written agreement for ambulance use. HERE has a key but no code.
222. The simulator and all automatic tests never ask an outside service, whatever `.env` says.
223. The 3D city of the redesign is the map of the live page. Mapbox, Google, OpenStreetMap and Cesium stay for "Routes" and as a choice, although the design guide says to remove Mapbox: the owner asked for all of them a few hours earlier. The owner decides.
224. There is no `GET /transfers`. The colours of the way come as an extra field `traffic` of `/v1/cases/{id}/route`; no endpoint was invented.
225. Gurugram has no live speeds of our own, so the way is indigo ("No live traffic") in real use. Colours of Google or Mapbox are not copied onto our map: their terms forbid it.
226. Very slow means below 35 % of the free speed (`heavy_share` in `route.yaml`). This is an assumption.
227. Left out of the new screens because the server has no such data: patient names, readings (oxygen, pulse, blood pressure), allergies, blood group, documents, paramedic, "Call driver", signals and the green path, minutes saved, time of leaving.
228. The line on a transfer card shows the steps of the driver, not the distance driven. A vehicle without a known place is not drawn; an old place is grey and says so.
229. The buildings and trees of the 3D city are decoration, and the map says so. Roads and hospitals are real.
230. The page of capacity shows its note above the form, and page titles are visible again, because the new top bar shows the hospital and not the page.
231. Google Maps is the map that opens first, for every role, as the owner asked. When Google does not load or is switched off, Mapbox takes its place, and our own map is the last one. The daily limits were raised to 300 openings and 150 routes, which stays below Google's free amounts. The simulator keeps our own map, because simulated traffic does not belong on Google's.
232. The strip "Hospital access unverified" was removed from the map at the owner's request. The fact stays in the route details ("Access: Entrances not verified"), and `ambulance_access_verified` stays false.
233. ASSUMPTIONS for Gurugram routes: a turn costs 8 s, a U-turn 30 s, and an unnamed lane is driven at 12 km/h at most. Without them the engine crossed housing areas to save a few metres.
234. Ways to and from Medanta start and end on Chowdhury Baktawar Singh Road, the road in its published address, on either side. This is not an entrance and does not claim to be one.
235. Turn-by-turn directions are read from the map (our engine) or from the provider of the map on the screen (Google, Mapbox), and never mixed. For a real ambulance they start from its real GPS place; only the simulator moves an ambulance by itself.
236. A person who drags the map lets it go; it comes back only with "Re-center".
237. The simulator can be started with a button (`POST /v1/simulator/start`, operator, authority and ambulance service). The command is fixed; nothing from the request is used. It listens only on this computer, like before.
238. Cards no longer lean or tilt, and nothing with words on it sits between two pixels, because both made letters soft. Panels are less transparent. Colours, fonts and the sign-in page are unchanged.
239. The browser keeps files of older builds for 7 days, tries a map again before it gives up, and renews the page once when its files are gone. Before, a new build broke the maps of a page that was open.
240. The simulator opens without a second sign-in. The normal server signs a pass (one use, 60 seconds, only for operator, authority and ambulance service) with a key that only the two servers of this computer can read (`backend/data/app/simulator.key`, not in Git). It travels in the part of the address that browsers never send, and is removed at once. Opened directly, the simulator still asks for a password.
241. The tabs without a map (Patients, Send, Capacity, Ambulances, Overview, Account, Sources, Log) are glass sheets over a calm background. The map stays loaded behind them, so that no provider is asked again when the person goes back, but it cannot be used or focused there.
242. The hospital pictures show a name, age, blood group, readings, documents, a consent upload, "find in records", drafts and the choice of an ambulance by the sender. The server keeps only a patient code and an age group, and the ambulance service chooses the ambulance. These parts are left out. The tick "I checked this" and the single `request_id` of a request are unchanged.
243. The traffic pictures show camera pictures of junctions, blocked lanes, vehicle classes, incident numbers (GP-042) and a page of traffic signals. The backend has none of these: the only camera picture in the code is a drawing with made-up cars, and signal control answers "not part of V1". By the rule "no simulated data in real mode" they are not shown. The code (`traffic/CameraTile.tsx`, `traffic/SignalsPage.tsx`) is kept for later.
244. The four counts of road reports are also filters. "Uncertain" counts every report without a clear decision, also those that nobody has checked. Old and withdrawn reports are in the list but in none of the four counts. "What drivers hear now" uses the same words as the decision form.
245. The activity log shows every report and decision, not only the decisions, as in the picture. "Decisions only" is one tap away.
246. Old look removed: styles that no page uses (found by searching every class name), the click rings and the tilt of the cards. No package of the dashboard is unused. Mapbox stays in the dashboard, because the owner wants every provided map in use. The sign-in page is the same as at the tag `before-redesign`: 0.0 % of the picture points differ at three sizes, day and night.
247. The owner's second request of 29 December replaces 231 for the live, driver and simulation pages: our own 3D city with a 3D ambulance opens there first, on every device. Google opens first on "Routes", where its traffic may be shown.
248. The older screens (`frontend/web`: `/classic/`, `/drive/`, `/ops/`, `/gurugram/`) are removed. What they could do and the new ones could not was moved first: Hindi, spoken directions, detours that may be refused, wrong-way and gate warnings, reports in own words, practice drives, gates, moving ambulances for the operator, reasons of priority, filling in a request from a note, average times, the record with its audit log. The last state is in the local branch `backup/legacy-frontend`. The engine and API for Delhi stay; they have no screens of their own any more.
249. The 58 browser tests of the older screens were replaced, as the owner approved, after the new ones had passed. The new ones start their own servers and a database that is thrown away, and no page may ask another address.
250. A practice drive shows the whole way for 8 seconds when another way is offered: before, the sign with the times was outside the picture.
251. An ended report ("over") is not drawn as a green tick on the map. Green would say "open", and nobody has said so.
252. When AI has filled in a report, the operator sees the words that the driver typed and that a machine read them. The first version of the new screens left this out; a browser test found it.
253. A device that stands still tells the browser nothing. When a job arrives, the page therefore asks for the place again at once.
254. Average times of transfers appear only from five finished transfers on. Fewer would look like a fact and be chance.
255. The README cannot react to the mouse: GitHub removes scripts and styles. It has a moving drawing, charts and a film; the page with 3D and hover effects is `other/showcase/index.html`. It is not put on the internet, because hosting was not approved.
256. Pictures and film in Git show only our own map with made-up test data. Pictures with Google or Mapbox maps stay on this computer.
257. The owner approved the push of `master-build` to GitHub after all work and tests. Local branches and the tag stay local.
258. The list of patients keeps its height and the page scrolls: with five finished transfers the average times had pressed it to one line. Signs on the map move out from under bars and above the sheet of a phone; names of places that would be half covered are left out. The browser tests now measure both.
259. The pictures in `frontend/results/redesign` are WebP: smaller than PNG without changed colours.
260. When a practice drive is ended, the screen first waits for the place that is on its way to the server, and sends no more. Before, a late place was refused and could look like a fault.
261. Simulation on a computer: one row over the time line (colours left, legend right), Re-center alone above it, and signs keep clear of it. The word SIMULATED is no longer repeated in the key, because the badge "SIMULATION ONLY" and the sign of the ambulance say it.
