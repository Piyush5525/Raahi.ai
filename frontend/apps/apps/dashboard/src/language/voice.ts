import { useEffect, useState } from 'react';
import { choice, type Lang } from './store';

const can = () => 'speechSynthesis' in window;
export const hasVoice = (lang: Lang) => can() && speechSynthesis.getVoices().some(v => v.lang.toLowerCase().startsWith(lang));

/** Says one sentence in the language of this device, unless the voice is off. `urgent` stops what is being said. */
export function say(text: string | { en: string; hi: string }, urgent = false) {
  const { lang, muted } = choice();
  if (muted || !can()) return;
  if (urgent) speechSynthesis.cancel();
  const words = new SpeechSynthesisUtterance(typeof text === 'string' ? text : text[lang]);
  words.lang = lang === 'hi' ? 'hi-IN' : 'en-IN';
  speechSynthesis.speak(words);
}

/** Whether this device can speak the language. The list of voices comes a moment after the page. */
export function useVoice(lang: Lang) {
  const [there, setThere] = useState(() => hasVoice(lang));
  useEffect(() => {
    if (!can()) return;
    const look = () => setThere(hasVoice(lang));
    look();
    speechSynthesis.addEventListener('voiceschanged', look);
    return () => speechSynthesis.removeEventListener('voiceschanged', look);
  }, [lang]);
  return there;
}

let sound: AudioContext | null = null;
/** Two short tones before an urgent message, for a room where nobody looks at the screen. */
export function chime() {
  if (choice().muted) return;
  try {
    sound ??= new AudioContext();
    if (sound.state === 'suspended') void sound.resume();
    const tone = sound.createOscillator(), loud = sound.createGain(), at = sound.currentTime;
    tone.type = 'triangle';
    tone.frequency.setValueAtTime(784, at);
    tone.frequency.setValueAtTime(1046, at + 0.14);
    loud.gain.setValueAtTime(0.18, at);
    loud.gain.exponentialRampToValueAtTime(0.001, at + 0.45);
    tone.connect(loud).connect(sound.destination);
    tone.start();
    tone.stop(at + 0.46);
  } catch { /* the browser allows no sound before the first tap */ }
}
