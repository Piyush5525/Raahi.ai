import { CATEGORY_LABEL, type Incident } from '@raahi/shared';
import { useEffect, useRef } from 'react';
import { usePoll, useToast } from '../components/ui';
import { api } from '../config';
import { chime, say } from '../language/voice';

/** Tells the people who watch the roads about a new report, on whatever page they are. */
export function ReportWatch() {
  const { data } = usePoll(() => api.listIncidents(), 10000, []), toast = useToast(), known = useRef<Map<string, number> | null>(null);
  useEffect(() => {
    if (!data) return;
    const was = known.current, waiting = data.filter(i => i.needsReview);
    known.current = new Map(data.map(i => [i.id, i.evidence.length]));
    if (!was) return; // what was there before this person signed in is not news
    const fresh = waiting.filter(i => !was.has(i.id)), more = waiting.filter(i => was.has(i.id) && i.evidence.length > was.get(i.id)!);
    const news = fresh[0] ?? more[0];
    if (!news) return;
    const text = wordsOf(news, !fresh.length), rest = fresh.length + more.length - 1;
    toast(`${text.en}${rest ? ` And ${rest} more.` : ''}`);
    chime();
    say(text);
  }, [data, toast]);
  return null;
}
/** The Hindi has not been checked by a person. */
const HINDI: Record<Incident['category'], string> = { crash: 'दुर्घटना', congestion: 'भारी ट्रैफ़िक', signal: 'सिग्नल खराब', blockage: 'सड़क पर रुकावट', breakdown: 'वाहन खराब', other: 'समस्या' };
const wordsOf = (i: Incident, again: boolean) => ({
  en: `${again ? 'Another report' : 'New report'}: ${CATEGORY_LABEL[i.category].toLowerCase()} on ${i.road}. Not verified.`,
  hi: `${again ? 'एक और सूचना' : 'नई सूचना'}: ${i.road} पर ${HINDI[i.category] ?? 'समस्या'}। अभी पुष्टि नहीं हुई।`,
});
