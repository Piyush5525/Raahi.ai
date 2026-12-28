import type { Spot } from './engine';

type Rect = Pick<DOMRect, 'left' | 'right' | 'top' | 'bottom'>;
const over = (a: Rect, b: Rect) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
/** Everything that lies over the map now, as it is on the screen: head, cards, buttons, warning, bar at the bottom. */
export const obstacles = (): DOMRect[] => [...document.querySelectorAll('.head > *, .zoom, .dock, .edge, .turnbar, .mapkey, .banner, .simonly, .simline, .sheet > .col > .card, .grab')].map(e => {
  // a card that is scrolled away is still there above the sheet, but nobody sees it
  const r = e.getBoundingClientRect(), s = e.classList.contains('card') ? e.closest('.sheet')?.getBoundingClientRect() : null; if (!s) return r; const y = Math.max(r.top, s.top), x = Math.max(r.left, s.left); return new DOMRect(x, y, Math.max(0, Math.min(r.right, s.right) - x), Math.max(0, Math.min(r.bottom, s.bottom) - y));
}).filter(r => r.width > 0 && r.height > 0);
/** The mark of a hospital with its whole name. The name is moved round the mark by `untangle`. */
export const spotHtml = (h: Spot): string => { const name = document.createElement('span'); name.textContent = h.name; return `<i class="dot"><b>${h.tone === 'from' ? 'A' : h.tone === 'to' ? 'B' : 'H'}</b>${name.outerHTML}</i>`; };
/**
 * Names that would lie over another name, a mark or something on the screen are tried on the other sides. The two ends of the route and the chosen
 * hospital always keep their name, on the side where it is covered least; another hospital loses its name first, and its mark if that is under a card.
 * way: points of the route on the screen; a name lies over them only if every other side is worse.
 */
export function untangle(box: HTMLElement, way: { x: number; y: number }[] = []) {
  const all = [...box.querySelectorAll<HTMLElement>('.gm')], solid = obstacles(), mark = new Map(all.map(e => [e, (e.querySelector('b') ?? e).getBoundingClientRect()] as const)), taken: Rect[] = [...solid, ...mark.values()], main = (e: HTMLElement) => /\b(from|to|on)\b/.test(e.className);
  for (const e of all.filter(x => x.classList.contains('spot')).sort((a, b) => Number(main(b)) - Number(main(a)))) {
    const name = e.querySelector('span')!, own = mark.get(e)!; e.classList.toggle('under', !main(e) && solid.some(o => over(own, o) > 0));
    if (e.classList.contains('under')) continue;
    let best = '', least = Infinity;
    for (const side of ['', 'above', 'right', 'left']) { name.className = side; const r = name.getBoundingClientRect(), covered = taken.reduce((n, t) => n + (t === own ? 0 : over(r, t)), 0) + (r.left < 4 || r.right > innerWidth - 4 ? 1e5 : 0) + way.reduce((n, p) => n + (p.x > r.left - 5 && p.x < r.right + 5 && p.y > r.top - 5 && p.y < r.bottom + 5 ? 60 : 0), 0); if (covered < least) { least = covered; best = side; } if (!covered) break; }
    if (least > 0 && !main(e)) name.className = 'gone'; else { name.className = best; taken.push(name.getBoundingClientRect()); }
  }
}
