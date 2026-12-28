const KEY = 'raahi.fresh';
/** RAAHI was updated while this page was open, and a file of the old version is gone: the page loads itself again, with the same sign-in and the same tab.
 *  Not while somebody is writing in a form, and not twice in a minute. */
export function renew() {
  const writing = [...document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('main input:not([type=search],[type=checkbox],[type=radio]), main textarea')].some(e => e.value && e.value !== e.defaultValue);
  try {
    if (writing || !navigator.onLine || Date.now() - Number(sessionStorage.getItem(KEY) ?? 0) < 60000) return false;
    sessionStorage.setItem(KEY, String(Date.now()));
  } catch { return false; }
  location.reload();
  return true;
}
