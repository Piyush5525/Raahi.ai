import type { GpsFix } from '@raahi/shared';
import * as Location from 'expo-location';

const toFix = (l: Location.LocationObject): GpsFix => ({ position: [l.coords.longitude, l.coords.latitude], accuracyM: l.coords.accuracy ?? 999, timestamp: new Date(l.timestamp).toISOString(), speedKmh: l.coords.speed != null && l.coords.speed >= 0 ? l.coords.speed * 3.6 : undefined, heading: l.coords.heading != null && l.coords.heading >= 0 ? l.coords.heading : undefined });
/** Asked for only when it is needed, and only while the app is open. */
export const askForLocation = async () => (await Location.requestForegroundPermissionsAsync()).granted;
export async function whereAmI(): Promise<GpsFix | null> { try { return toFix(await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High })); } catch { return null; } }
/** Every five seconds while moving. Standing still sends less, which saves battery. */
export async function watchPosition(onFix: (f: GpsFix) => void) { const w = await Location.watchPositionAsync({ accuracy: Location.Accuracy.BestForNavigation, timeInterval: 5000, distanceInterval: 8 }, l => onFix(toFix(l))); return () => w.remove(); }
