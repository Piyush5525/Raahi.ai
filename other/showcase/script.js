// The page that explains Raahi.ai. No library, and nothing is loaded from another address.
const $ = id => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const make = (tag, props = {}, ...inside) => { const e = Object.assign(document.createElement(tag), props); e.append(...inside); return e; };

// ---- the city ----------------------------------------------------------------------------------------------------------
const city = $('city'), CELL = 40, ROADS = [4, 9];
const put = (e, x, y, w, h) => { Object.assign(e.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` }); city.append(e); return e; };
for (const r of ROADS) { put(make('i', { className: 'street' }), r * CELL, 0, CELL, 520); put(make('i', { className: 'street' }), 0, r * CELL, 520, CELL); }
const mid = n => n * CELL + CELL / 2;
// the way: along the lower road, up, along the upper road, up again
const WAY = [[20, mid(9)], [mid(4), mid(9)], [mid(4), mid(4)], [mid(9), mid(4)], [mid(9), 20]];
const pieces = WAY.slice(1).map((b, n) => {
  const a = WAY[n], x = Math.min(a[0], b[0]) - 5, y = Math.min(a[1], b[1]) - 5;
  return put(make('i', { className: 'track' }), x, y, Math.abs(a[0] - b[0]) + 10, Math.abs(a[1] - b[1]) + 10);
});
let seed = 7;
const chance = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const LOOK = [['#7a82f0', '#4a52bd', '#3b43a5'], ['#8fd0ff', '#4a86c9', '#3a6cab'], ['#6971e2', '#4149ae', '#343b94']];
for (let x = 0; x < 13; x++) for (let y = 0; y < 13; y++) {
  if (ROADS.includes(x) || ROADS.includes(y)) continue;
  const home = (x === 0 && y === 10) || (x === 10 && y === 0);
  if (!home && chance() < 0.28) continue;
  const b = make('div', { className: `block${home ? ' home' : ''}` }, ...['north', 'west', 'east', 'south', 'roof'].map(c => make('i', { className: c }))), [a, s, d] = LOOK[Math.floor(chance() * 3)];
  b.style.setProperty('--h', `${home ? 46 : 14 + Math.floor(chance() * 5) * 9}px`);
  if (!home) { b.style.setProperty('--a', a); b.style.setProperty('--b', s); b.style.setProperty('--d', d); }
  put(b, x * CELL + 5, y * CELL + 5, 30, 30);
}
const car = make('div', { className: 'car' }, ...['side2', 'back', 'side1', 'front', 'top1', 'red', 'blue'].map(c => make('i', { className: c })));
city.append(car);
const LONG = WAY.slice(1).map((b, n) => Math.hypot(b[0] - WAY[n][0], b[1] - WAY[n][1])), WHOLE = LONG.reduce((a, b) => a + b);
const PACE = { clear: 1, slow: 0.5, heavy: 0.22 }, NIGHT = { clear: 'var(--clear)', slow: 'var(--slow)', heavy: 'var(--heavy)' };
let gone = 0, before = 0, levels = ['clear', 'clear', 'clear', 'clear'], round = 0;
const paint = () => pieces.forEach((p, n) => p.style.setProperty('--c', NIGHT[levels[n]]));
function drive(now) {
  const passed = Math.min(0.05, (now - before) / 1000); before = now;
  let left = gone, n = 0;
  while (n < LONG.length - 1 && left > LONG[n]) left -= LONG[n++];
  gone += passed * 95 * PACE[levels[n]];
  if (gone >= WHOLE) { gone = 0; round++; levels = [['clear', 'slow', 'heavy', 'clear'], ['clear', 'clear', 'slow', 'clear'], ['slow', 'heavy', 'clear', 'clear']][round % 3]; paint(); }
  const a = WAY[n], b = WAY[n + 1], part = Math.min(1, left / LONG[n]);
  car.style.transform = `translate3d(${a[0] + (b[0] - a[0]) * part}px, ${a[1] + (b[1] - a[1]) * part}px, 2px) rotateZ(${Math.atan2(b[1] - a[1], b[0] - a[0])}rad)`;
  if (!calm) requestAnimationFrame(drive);
}
gone = calm ? WHOLE * 0.45 : 0; levels = ['clear', 'slow', 'heavy', 'clear']; paint();
requestAnimationFrame(t => { before = t; drive(t); });
if (!calm) $('stage').addEventListener('pointermove', e => {
  const r = e.currentTarget.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
  city.style.setProperty('--rz', `${-42 + x * 34}deg`); city.style.setProperty('--rx', `${58 - y * 18}deg`);
});

// ---- the workflow ------------------------------------------------------------------------------------------------------------
const STEPS = [
  ['Ask', 'The sending hospital asks', 'Urgency, main problem, age group and what the next hospital must have. An existing note can fill in the form, and staff check every line. Then staff choose the hospital.'],
  ['Accept', 'The receiving hospital answers', 'Accept, accept with limits, or decline with a reason. A silent request is brought up again, and after a decline the sender asks another hospital from the same screen.'],
  ['Send', 'The ambulance service sends a vehicle', 'The free ambulances are listed with their crew, equipment and minutes to the pickup. If the vehicle does not fit what was asked for, the service must say why.'],
  ['Pick up', 'The driver reaches the patient', 'Seven large buttons, one after the other. The phone shares its real place only while its driver has switched that on.'],
  ['Drive', 'Everybody sees the same ambulance', 'Directions on the screen and spoken, in English or Hindi. A closed road, a gate that may be locked, a lost signal or a wrong direction is said at once.'],
  ['Prepare', 'The team gets ready meanwhile', 'Bed, ventilator, blood, specialist and entry gate are ticked off while the arrival time counts down.'],
  ['Hand over', 'Both sides confirm', 'The driver hands over, and the hospital confirms. The times of each step and who did what stay in the record.'],
];
let step = 0, timer = 0;
const showStep = (n, byHand) => {
  step = n; if (byHand) clearInterval(timer);
  [...$('steps').children].forEach((li, i) => { li.className = i < n ? 'did' : ''; li.firstChild.toggleAttribute('aria-current', i === n); });
  $('told').replaceChildren(make('h3', { textContent: STEPS[n][1] }), make('p', { textContent: STEPS[n][2] }));
};
STEPS.forEach(([name], n) => { const b = make('button', { type: 'button', onclick: () => showStep(n, true) }, make('b', { textContent: n + 1 }), make('span', { textContent: name })); $('steps').append(make('li', {}, b)); });
showStep(0);
if (!calm) new IntersectionObserver(([e]) => { clearInterval(timer); if (e.isIntersecting) timer = setInterval(() => showStep((step + 1) % STEPS.length), 4200); }, { threshold: 0.4 }).observe($('steps'));

// ---- the people -------------------------------------------------------------------------------------------------------------------
const PEOPLE = [
  ['Sending hospital', 'asks for a transfer', 'Sees the whole transfer and its record. Can change the hospital or cancel.', '#565ff0'],
  ['Receiving hospital', 'answers and prepares', 'Sees the medical reason, the arrival and a checklist. Tells the driver which entrance to use.', '#0f8f80'],
  ['Ambulance service', 'sends the ambulance', 'Sees vehicles, crews and places. It does not see the medical reason.', '#b45f06'],
  ['Driver', 'drives, step by step', 'Sees the next step, the way and warnings, and can call for help with one tap. It does not see the medical reason.', '#a83279'],
  ['Traffic operator', 'checks road reports', 'Decides if a road is open, partly blocked or closed. Only a checked closure changes a route.', '#a83232'],
  ['Traffic authority', 'watches emergencies', 'Sees the moving ambulances and the roads on their way. It sees no patient.', '#3a6cab'],
];
PEOPLE.forEach(([who, what, sees, k]) => {
  const front = make('span', { className: 'face a' }, make('b', { textContent: who }), make('em', { textContent: what })), back = make('span', { className: 'face z' }, make('b', { textContent: who }), make('span', { textContent: sees }));
  front.style.setProperty('--k', k);
  const card = make('button', { type: 'button', className: 'turn', onclick: () => card.setAttribute('aria-pressed', card.getAttribute('aria-pressed') !== 'true') }, make('span', {}, front, back));
  card.setAttribute('aria-pressed', 'false'); $('cards').append(card);
});

// ---- traffic -------------------------------------------------------------------------------------------------------------------------
const LEVELS = [
  ['clear', 'Clear', 'var(--clear)', 'Green: the road runs at its usual speed.'], ['slow', 'Slow', 'var(--slow)', 'Yellow: slower than usual. The arrival time grows, and other ways are compared.'],
  ['heavy', 'Very slow', 'var(--heavy)', 'Red: hardly moving. If another way is clearly faster, it is offered with both times. The driver can keep the old one.'],
  ['closed', 'Closed', 'repeating-linear-gradient(115deg,#fff 0 4px,#e5383b 4px 8px)', 'An operator has checked the closure. The way must change, and the driver hears why.'], ['none', 'No data', '#6a70f2', 'Indigo: no live speeds. The app says so and never paints a guess green.'],
];
const showLevel = ([k, , , words]) => { $('lane').dataset.level = k; $('level').textContent = words; [...$('levels').children].forEach(b => b.setAttribute('aria-pressed', b.value === k)); };
LEVELS.forEach(l => { const dot = make('i'); dot.style.background = l[2]; $('levels').append(make('button', { type: 'button', value: l[0], onclick: () => showLevel(l) }, dot, l[1])); });
showLevel(LEVELS[0]);

// ---- architecture ------------------------------------------------------------------------------------------------------------------------
const LAYERS = [
  ['Screens', 'One web app for all six roles, with a 3D city drawn by three.js. A phone app (Expo) for hospitals and drivers, and a desktop window (Electron). All of them share one typed client.', '#565ff0'],
  ['Server', 'FastAPI in Python. It checks every sign-in and every right again, whatever a screen shows. Changes reach open pages through one live connection.', '#4149c4'],
  ['Rules', 'The transfer, its order and its deadlines. A route engine of our own on the real road network, with closures, gates, turns and traffic. Fixed rules, so every decision can be explained.', '#0f7f86'],
  ['Records', 'PostgreSQL with PostGIS for transfers, reports, positions and the audit log. Redis for limits. OSRM as a second opinion on routes. All of it runs in Docker on one computer.', '#8a4bb0'],
  ['Helpers', 'A small AI model on the same computer reads notes and road reports into a form. It only suggests, and a person sends. Google, Mapbox and Mappls are asked only within daily limits, or not at all in zero-cost mode.', '#b04a62'],
];
const showLayer = n => { [...$('layers').children].forEach((b, i) => b.toggleAttribute('aria-current', i === n)); $('layer').replaceChildren(make('h3', { textContent: LAYERS[n][0] }), make('p', { textContent: LAYERS[n][1] })); };
LAYERS.forEach(([name, , k], n) => {
  const b = make('button', { type: 'button', textContent: name, onmouseenter: () => showLayer(n), onfocus: () => showLayer(n), onclick: () => showLayer(n) });
  b.style.setProperty('--k', k); b.style.setProperty('--n', n); b.style.zIndex = LAYERS.length - n; $('layers').append(b);
});
showLayer(0);

// ---- pictures --------------------------------------------------------------------------------------------------------------------------------
const AT = '../../frontend/results/redesign/';
const PICTURES = [
  ['pc/simulation-traffic.webp', 'Simulation: heavy traffic, and a better way is offered'], ['phone/driver-practice.webp', 'Driver on a phone: the next turn and the colours of the way'],
  ['pc/dispatcher-live.webp', 'Ambulance service: every running transfer'], ['phone/driver-hindi.webp', 'The same drive in Hindi, at night'], ['pc/receiver-follow.webp', 'Receiving hospital: following the ambulance'],
  ['pc/operator-roads.webp', 'Traffic operator: road reports waiting for a decision'], ['phone/receiver-live.webp', 'Receiving hospital on a phone'], ['pc/sender-send.webp', 'Sending hospital: a new request'],
];
let shown = 0;
const showPicture = n => {
  shown = (n + PICTURES.length) % PICTURES.length;
  [...$('flow').children].forEach((b, i) => {
    let at = i - shown; if (at > PICTURES.length / 2) at -= PICTURES.length; if (at < -PICTURES.length / 2) at += PICTURES.length;
    b.style.setProperty('--at', at); b.style.setProperty('--far', Math.abs(at)); b.style.zIndex = 20 - Math.abs(at); b.style.opacity = Math.abs(at) > 2 ? 0 : 1; b.toggleAttribute('aria-current', at === 0); b.tabIndex = Math.abs(at) > 2 ? -1 : 0;
  });
  $('caption').textContent = PICTURES[shown][1];
};
PICTURES.forEach(([src, alt], n) => $('flow').append(make('button', { type: 'button', onclick: () => showPicture(n) }, make('img', { src: AT + src, alt, loading: 'lazy' }))));
$('before').onclick = () => showPicture(shown - 1); $('after').onclick = () => showPicture(shown + 1);
showPicture(0);
