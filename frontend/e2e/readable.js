// What is hard to read or to use on the page as it stands now. Returns [number of texts that were measured, what is wrong].
() => {
  const out = new Set();
  const paint = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgb = c => {
    paint.clearRect(0, 0, 1, 1); paint.fillStyle = '#000'; paint.fillStyle = c; paint.fillRect(0, 0, 1, 1);
    const d = paint.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const light = c => {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const contrast = (a, b) => { const x = light(a), y = light(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const seen = e => e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && e.getBoundingClientRect().width > 2;
  const name = e => (e.getAttribute('aria-label') || e.innerText || e.name || e.outerHTML).slice(0, 40);

  // contrast: 4.5 to 1, and 3 to 1 for large letters
  let n = 0;
  const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t; (t = texts.nextNode());) {
    const e = t.parentElement;
    if (!t.textContent.trim() || !seen(e) || e.closest('script, style, option, button:disabled, .maptags')) continue;
    const s = getComputedStyle(e), stack = [];
    let gradient = null;
    for (let p = e; p; p = p.parentElement) {
      const q = getComputedStyle(p);
      if (q.backgroundImage.startsWith('linear-gradient') && !p.classList.contains('app')) { gradient = [...q.backgroundImage.matchAll(/rgba?\([^)]+\)/g)].map(m => rgb(m[0])); break; }
      const c = rgb(q.backgroundColor);
      if (c[3] > 0) { stack.push(c); if (c[3] >= 1) break; }
    }
    const ground = gradient ?? [stack.length && stack.at(-1)[3] >= 1 ? stack.pop() : rgb(getComputedStyle(document.body).backgroundColor)];
    const ink = rgb(s.color), px = parseFloat(s.fontSize), large = px >= 24 || (px >= 18.66 && +s.fontWeight >= 700);
    for (let b of ground) {
      for (const c of [...stack].reverse()) b = over(c, b);
      n++;
      const r = contrast(over(ink, b), b);
      if (r < (large ? 3 : 4.5)) out.add(`contrast ${r.toFixed(2)}: ${t.textContent.trim().slice(0, 40)}`);
    }
  }

  // every control has a name, and is large enough for a finger
  for (const e of document.querySelectorAll('button, a, input, select, textarea, summary')) {
    if (!seen(e) || e.closest('[inert], .maplibregl-ctrl-attrib')) continue;
    if (!(e.innerText || e.getAttribute('aria-label') || e.labels?.length || e.placeholder)) out.add(`no name: ${e.outerHTML.slice(0, 80)}`);
    const high = (e.closest('label') ?? e).getBoundingClientRect().height;
    if (innerWidth < 1000 && high < 43.5 && !e.matches('.mapname, p a')) out.add(`small ${Math.round(high)}: ${name(e)}`);
    if (e.matches('button') && e.scrollWidth > e.clientWidth + 1 && !e.closest('.maptags')) out.add(`cut: ${name(e)}`);
  }

  // bars and buttons do not cover each other, and nothing is wider than the screen
  const bars = [...document.querySelectorAll('.topbar > *, .zoom, .dock, .mapkey, .banner, .grab')].filter(seen);
  bars.forEach((a, i) => bars.slice(i + 1).forEach(b => {
    const p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    if (Math.min(p.right, q.right) - Math.max(p.left, q.left) > 1 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 1 && !a.contains(b) && !b.contains(a)) out.add(`overlap: ${a.className} and ${b.className}`);
  }));
  // the signs on the map can be read: none is half under a bar
  const above = [...document.querySelectorAll('.topbar > *, .zoom, .dock, .traffickey, .demo, .simonly, .turnbar, .cols')].filter(e => seen(e) && (innerWidth < 900 || !e.matches('.cols')));
  for (const s of document.querySelectorAll('.maptags > *')) {
    const p = s.getBoundingClientRect();
    if (!seen(s) || p.right < 0 || p.left > innerWidth) continue;
    for (const b of above) {
      const q = b.getBoundingClientRect();
      if (Math.min(p.right, q.right) - Math.max(p.left, q.left) > 3 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 3) out.add(`sign under a bar: ${s.innerText.trim().slice(0, 30)} and ${b.className}`);
    }
  }
  if (document.documentElement.scrollWidth > innerWidth + 1) out.add('wider than the screen');
  if (/undefined|NaN|\[object/.test(document.body.innerText)) out.add('a value that is no word');
  for (const i of document.images) if (seen(i) && i.complete && !i.naturalWidth) out.add(`missing picture: ${i.src}`);
  return [n, [...out]];
}
