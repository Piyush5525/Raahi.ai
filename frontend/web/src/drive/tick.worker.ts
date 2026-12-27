// A browser slows or stops the timers of a page that is hidden or behind another window. A worker's are not slowed,
// so the SIMULATED ambulance keeps driving while someone uses the operator screen.
setInterval(() => postMessage(0), 1000);
