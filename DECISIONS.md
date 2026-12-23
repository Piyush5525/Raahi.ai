# Decisions taken without asking

Each is reversible. Newest at the bottom.

1. (M0) No `docs/` folder exists, so the requirements come only from the prompts.
2. (M0) The bus recorder is stopped. Left stopped: "do not restart it" is a standing rule.
3. (M1) The routing work was held for approval by the earlier prompt; the later master build prompt asks for a commit
   after each passed milestone, so it is committed on `master-build` only. `master` is untouched.
4. (M1) Where System 5 gives no road segment and a report could be on two levels or either direction, a verified
   closure blocks every candidate. Longer routes are accepted over driving through a closure.
5. (M1) No U-turns except at dead ends, so a closure on the road being driven means "no legal route".
6. (M1) Bollards, blocks, chains and no-access / military roads are never routed through. Gates are allowed with a
   warning (ordinary OpenStreetMap routers also pass them). **Please check this one:** about half of routes pass one.
7. (M1) Turn restrictions apply to the ambulance with no exceptions, including conditional ones at all times.
8. (M1) ETA uses bus speed with likely bus-stop time taken out.
