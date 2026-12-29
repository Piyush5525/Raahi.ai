import type { Raw } from '@raahi/shared';
import { useEffect, useMemo, useState } from 'react';
import { server } from '../config';
import { HELP, KIT, NEED, stage, STEP, type Case } from '../hospital/care';
import { useLanguage } from '../language/store';

let kept: Promise<Raw.OptionsOut> | null = null;
const options = () => (kept ??= server.options().catch(e => { kept = null; throw e; }));

/** Where a job stands, in Hindi. NOT CHECKED BY A PERSON. */
const STAGE: Record<string, string> = {
  Accepted: 'काम स्वीकार किया', 'On the way to the pickup': 'मरीज़ को लेने जा रहे हैं', 'At the pickup': 'मरीज़ के पास', 'Patient on board': 'मरीज़ गाड़ी में है', 'On the way to the hospital': 'अस्पताल जा रहे हैं', 'At the hospital': 'अस्पताल पर', 'Handed over': 'मरीज़ सौंप दिया',
  'Confirm arrival': 'अस्पताल की पुष्टि बाकी', Finished: 'पूरा हुआ', 'Finished, not confirmed': 'पूरा हुआ, पुष्टि नहीं', Cancelled: 'रद्द', Declined: 'अस्पताल ने मना किया', 'Waiting for the hospital': 'अस्पताल के जवाब का इंतज़ार', 'Ambulance chosen': 'एम्बुलेंस चुनी गई', 'Accepted, no ambulance yet': 'स्वीकार हुआ, एम्बुलेंस बाकी',
};

/** The names of steps, needs, equipment and help. The Hindi ones come from the server, which speaks them too. */
export function useLabels() {
  const { lang } = useLanguage(), [all, setAll] = useState<Raw.OptionsOut | null>(null);
  useEffect(() => { let over = false; if (lang === 'hi') options().then(o => { if (!over) setAll(o); }).catch(() => {}); return () => { over = true; }; }, [lang]);
  return useMemo(() => {
    const hindi = (list: Raw.Option[] | undefined, id: string, english: string) => (lang === 'hi' ? list?.find(o => o.id === id)?.label.hi ?? english : english);
    return {
      step: (s: keyof typeof STEP) => hindi(all?.driver_steps, s, STEP[s].todo),
      did: (s: keyof typeof STEP) => (lang === 'hi' ? STAGE[STEP[s].done] : STEP[s].done),
      need: (n: string) => hindi(all?.needs, n, NEED[n] ?? n),
      kit: (k: string, english: string) => hindi(all?.equipment, k, KIT[k] ?? english),
      help: Object.keys(HELP).map(k => [k, hindi(all?.help_kinds, k, HELP[k])] as const),
      stage: (c: Case) => { const [text] = stage(c); return lang === 'hi' ? STAGE[text] ?? text : text; },
    };
  }, [lang, all]);
}
