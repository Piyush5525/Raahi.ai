import path from 'node:path';
import { config as loadEnv } from 'dotenv';
import type { ExpoConfig } from 'expo/config';

// The one .env file lives in the project root and is shared with the dashboard.
loadEnv({ path: path.resolve(__dirname, '../../.env'), quiet: true });
const e = process.env, token = e.RAAHI_MAPBOX_TOKEN ?? '', apiUrl = e.RAAHI_API_URL || 'http://localhost:8000', iosClient = e.RAAHI_GOOGLE_IOS_CLIENT_ID ?? '';
if (token.startsWith('sk.')) throw new Error('RAAHI_MAPBOX_TOKEN is a secret (sk.) token. Use a public token that starts with pk.');
const plugins: NonNullable<ExpoConfig['plugins']> = [
  '@rnmapbox/maps', 'expo-secure-store', 'expo-font',
  ['expo-location', { locationWhenInUsePermission: 'RAAHI uses your location during a trip to guide you and warn you about what is ahead.' }],
  ['expo-image-picker', { cameraPermission: 'RAAHI uses the camera to scan patient documents.', photosPermission: false, microphonePermission: false }],
  // Plain http is allowed only while you test against a backend on your own computer.
  ['expo-build-properties', { android: { usesCleartextTraffic: apiUrl.startsWith('http://') } }],
];
if (iosClient) plugins.push(['@react-native-google-signin/google-signin', { iosUrlScheme: iosClient.split('.').reverse().join('.') }]);

const config: ExpoConfig = {
  name: 'RAAHI', slug: 'raahi', version: '0.1.0', scheme: 'raahi', orientation: 'portrait', userInterfaceStyle: 'automatic', icon: './assets/icon.png',
  ios: { bundleIdentifier: 'in.raahi.driver', supportsTablet: true },
  android: { package: 'in.raahi.driver', adaptiveIcon: { foregroundImage: './assets/adaptive.png', backgroundColor: '#ffffff' } },
  plugins,
  extra: { mapboxToken: token, apiUrl, googleWebClientId: e.RAAHI_GOOGLE_WEB_CLIENT_ID ?? '', googleIosClientId: iosClient },
};
export default config;
