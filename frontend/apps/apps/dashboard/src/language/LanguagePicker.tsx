import { Icon } from '../components/icons';
import { choose, useLanguage, type Lang } from './store';
import { useVoice } from './voice';

const NAME: Record<Lang, string> = { en: 'English', hi: 'हिन्दी' };
const T = {
  en: { group: 'Language', voice: 'Spoken alerts', none: 'This device has no English voice installed. Messages are shown only.', check: '' },
  hi: { group: 'भाषा', voice: 'बोलकर सूचना', none: 'इस डिवाइस पर हिंदी आवाज़ नहीं है। सूचनाएँ सिर्फ़ दिखाई जाएँगी।', check: 'हिंदी पाठ और आवाज़ की अभी किसी व्यक्ति ने जाँच नहीं की है।' },
};

/** The language of this device, and whether it speaks. */
export function LanguagePicker() {
  const { lang, muted } = useLanguage(), there = useVoice(lang), t = T[lang];
  return (
    <div className="language">
      <div className="pick" role="group" aria-label={t.group}>
        {(Object.keys(NAME) as Lang[]).map(l => <button key={l} lang={l} aria-pressed={l === lang} onClick={() => choose({ lang: l })}>{NAME[l]}</button>)}
      </div>
      <button className="layer" role="switch" aria-checked={!muted} onClick={() => choose({ muted: !muted })}><span>{t.voice}</span><i /></button>
      {!there && !muted && <p className="soft small">{t.none}</p>}
      {t.check && <p className="soft small">{t.check}</p>}
    </div>
  );
}

/** One tap to be quiet. */
export function MuteButton() {
  const { lang, muted } = useLanguage();
  const name = lang === 'hi' ? (muted ? 'आवाज़ चालू करें' : 'आवाज़ बंद करें') : muted ? 'Turn spoken alerts on' : 'Turn spoken alerts off';
  return <button className="glass-panel bar square mute" aria-label={name} title={name} aria-pressed={muted} onClick={() => choose({ muted: !muted })}><Icon name={muted ? 'muted' : 'sound'} /></button>;
}
