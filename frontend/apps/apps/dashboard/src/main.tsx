import '@fontsource-variable/figtree';
import '@fontsource-variable/jost';
import 'mapbox-gl/dist/mapbox-gl.css';
import './styles.css';
import './glass.css';
import './hospital/live/live.css';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { renew } from './fresh';
import './sheets.css';
import './traffic/traffic.css';

addEventListener('vite:preloadError', () => { renew(); });

createRoot(document.getElementById('root')!).render(<App />);
