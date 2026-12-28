import type { RoadStatus } from '@raahi/shared';
import { createContext, useContext } from 'react';

/* The same indigo and lavender theme as the web dashboard. */
const day = { page: '#eceefc', bg: '#ffffff', ink: '#1d2147', soft: '#5b6088', fill: '#f0f1fe', line: '#dfe2fa', edge: '#8288b3', blue: '#4549cf', land: '#eef0f7', road: '#ffffff', error: '#b82020', path: '#0b8f55', gone: '#8e95bd', status: { open: ['#0b6b47', '#dff4ea'], partial: ['#7a4200', '#ffecd0'], closed: ['#9c1c1c', '#fde2e1'], uncertain: ['#1b5290', '#e0edfb'] } as Record<RoadStatus, [string, string]> };
const night: typeof day = { page: '#0e1027', bg: '#1b1e3f', ink: '#eef0ff', soft: '#a9aed8', fill: '#272b56', line: '#363b70', edge: '#7e85bd', blue: '#b1b5ff', land: '#152744', road: '#42567c', error: '#ff9d98', path: '#2fc98a', gone: '#7682b5', status: { open: ['#7fe0b5', '#123f31'], partial: ['#ffcd80', '#4a3410'], closed: ['#ffb3ae', '#54201f'], uncertain: ['#a5cffb', '#173a5e'] } };
export const GRADIENT = ['#5d63e9', '#4348d2'] as const, SOLID = '#4a50d9', RED = '#b82626', GREEN = '#0b7a49';
export const DEEP = '#1d2147', AMBER = '#ffc93c';
export const STATUS_COLOR: Record<RoadStatus, string> = { open: '#1c9a69', partial: '#ee9b1d', closed: '#d93636', uncertain: '#3d7cc4' };
export const FONT = { regular: 'Figtree_500Medium', bold: 'Figtree_700Bold', head: 'Jost_700Bold' };
export type Theme = typeof day & { night: boolean };
export const themeFor = (isNight: boolean): Theme => ({ ...(isNight ? night : day), night: isNight });
export const ThemeContext = createContext<Theme>(themeFor(false));
export const useTheme = () => useContext(ThemeContext);
