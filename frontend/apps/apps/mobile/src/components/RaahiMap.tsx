import { CITY_BOUNDARY, CITY_CENTER, JUNCTIONS, type AlertCard, type Geo, type LngLat, type Route } from '@raahi/shared';
import Mapbox, { Camera, LineLayer, MapView, MarkerView, ShapeSource, StyleImport } from '@rnmapbox/maps';
import { useEffect, useMemo, useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, G, Path, Polygon, Polyline, Text as SvgText } from 'react-native-svg';
import { MAPBOX_TOKEN, roads } from '../config';
import { FONT, STATUS_COLOR, useTheme } from '../theme';

if (MAPBOX_TOKEN) void Mapbox.setAccessToken(MAPBOX_TOKEN);
export interface MapProps { mode: 'city' | 'route' | 'drive'; route?: Route; /** The points of `route` only choose the view; no line is drawn. */ hideRoute?: boolean; others?: Route[]; position?: LngLat; heading?: number; destination?: LngLat; pin?: LngLat; alert?: AlertCard | null; vehicle?: boolean; label?: string; top?: number; bottom?: number; onPress?(p: LngLat): void }
export const RaahiMap = (p: MapProps) => (MAPBOX_TOKEN ? <MapboxView {...p} /> : <PlainMap {...p} />);

const line = (coordinates: LngLat[]) => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'LineString' as const, coordinates } });
function fit(points: LngLat[]) { const x = points.map(p => p[0]), y = points.map(p => p[1]); return { sw: [Math.min(...x), Math.min(...y)] as LngLat, ne: [Math.max(...x), Math.max(...y)] as LngLat }; }
const PIN = require('../../assets/pin.png'), CAR = require('../../assets/ambulance.png');
const Pin = ({ vehicle }: { vehicle?: boolean }) => <Image source={vehicle ? CAR : PIN} style={{ width: 64, height: 64, marginBottom: vehicle ? 0 : 58 }} />;
const Target = ({ color }: { color: string }) => <Svg width={34} height={46} viewBox="0 0 34 46" style={{ marginBottom: 44 }}><Path d="M17 44C-2 26 1 2 17 2s19 24 0 42z" fill={color} stroke="#fff" strokeWidth={2.5} /><Circle cx={17} cy={16} r={5} fill="#fff" /></Svg>;

/** Mapbox Standard: tilted, with 3D buildings and day or night light. The map stays Mapbox's; the route comes from the backend. */
function MapboxView({ mode, route, hideRoute, others = [], position, heading, destination, pin, alert, vehicle, top = 60, bottom = 320, onPress }: MapProps) {
  const t = useTheme(), drive = mode === 'drive' && position;
  const area = useMemo(() => fit(mode === 'route' && route ? [route, ...others].flatMap(r => r.geometry) : CITY_BOUNDARY), [mode, route, others]);
  const pad = { paddingTop: top + 30, paddingBottom: bottom + 20, paddingLeft: 40, paddingRight: 40 };
  return <MapView style={StyleSheet.absoluteFill} styleURL="mapbox://styles/mapbox/standard" scaleBarEnabled={false} compassEnabled={false} logoPosition={{ bottom: bottom + 6, left: 8 }} attributionPosition={{ bottom: bottom + 6, right: 8 }} onPress={f => { if (f.geometry.type === 'Point') onPress?.(f.geometry.coordinates as LngLat); }}>
    <StyleImport id="basemap" existing config={{ lightPreset: t.night ? 'night' : 'day', theme: 'faded' }} />
    {drive ? <Camera centerCoordinate={position} zoomLevel={16.6} pitch={62} heading={heading ?? 0} padding={{ ...pad, paddingTop: top + 160 }} animationMode="easeTo" animationDuration={900} />
      : pin ? <Camera centerCoordinate={pin} zoomLevel={14.5} pitch={0} padding={pad} animationMode="easeTo" animationDuration={500} />
      : <Camera bounds={{ ...area, ...pad }} pitch={0} heading={0} animationMode="easeTo" animationDuration={700} defaultSettings={{ centerCoordinate: CITY_CENTER, zoomLevel: 11.3 }} />}
    <ShapeSource id="city" shape={line([...CITY_BOUNDARY, CITY_BOUNDARY[0]])}><LineLayer id="city-line" slot="top" style={{ lineColor: '#3d7cc4', lineWidth: 2, lineDasharray: [2, 2], lineEmissiveStrength: 1 }} /></ShapeSource>
    <ShapeSource id="others" shape={{ type: 'FeatureCollection', features: others.map(r => line(r.geometry)) }}><LineLayer id="others-line" slot="middle" style={{ lineColor: '#8e95bd', lineWidth: 6, lineCap: 'round', lineJoin: 'round', lineEmissiveStrength: 1 }} /></ShapeSource>
    <ShapeSource id="route" shape={{ type: 'FeatureCollection', features: route && !hideRoute && !alert?.noRoute ? [line(route.geometry)] : [] }}><LineLayer id="route-edge" slot="middle" style={{ lineColor: '#ffffff', lineWidth: drive ? 15 : 11, lineCap: 'round', lineJoin: 'round', lineEmissiveStrength: 1 }} /><LineLayer id="route-line" slot="middle" style={{ lineColor: t.path, lineWidth: drive ? 10 : 7, lineCap: 'round', lineJoin: 'round', lineEmissiveStrength: 1 }} /></ShapeSource>
    <ShapeSource id="alert" shape={{ type: 'FeatureCollection', features: alert?.segment ? [line(alert.segment)] : [] }}><LineLayer id="alert-line" slot="middle" style={{ lineColor: STATUS_COLOR[alert?.status ?? 'open'], lineWidth: 6, lineCap: 'round', lineEmissiveStrength: 1 }} /></ShapeSource>
    {destination && <MarkerView coordinate={destination} allowOverlap><Target color="#ee4748" /></MarkerView>}
    {pin && <MarkerView coordinate={pin} allowOverlap><Target color="#3d7cc4" /></MarkerView>}
    {position && <MarkerView coordinate={position} allowOverlap><Pin vehicle={vehicle} /></MarkerView>}
  </MapView>;
}

const KX = 0.879, FINE = 1e4;
/** The roads as three drawings, big to small, in one fixed scale: moving the map only changes the frame around them. */
let drawn: Promise<string[]> | null = null;
const draw = (g: Geo) => [['motorway', 'trunk'], ['primary', 'secondary'], ['tertiary']].map(kinds => g.features.filter(f => kinds.includes(String(f.properties.kind))).flatMap(f => (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.type === 'MultiLineString' ? f.geometry.coordinates : []) as LngLat[][]).map(l => `M${l.map(p => `${((p[0] - 77) * KX * FINE).toFixed(1)} ${((28.4 - p[1]) * FINE).toFixed(1)}`).join('L')}`).join(''));
function useRoads() {
  const [d, setD] = useState<string[] | null>(null), [bad, setBad] = useState(false);
  useEffect(() => { let over = false; (drawn ??= roads().then(draw).catch(e => { drawn = null; throw e; })).then(x => { if (!over) setD(x); }).catch(() => { if (!over) setBad(true); }); return () => { over = true; }; }, []);
  return { d, bad };
}
/** The map of zero-cost mode: the real roads of OpenStreetMap from our own server. No map service is asked. */
function PlainMap({ mode, route, hideRoute, others = [], position, destination, pin, alert, vehicle, top = 60, bottom = 320, onPress }: MapProps) {
  const { d, bad } = useRoads(), t = useTheme(), [size, setSize] = useState({ w: 0, h: 0 });
  const pts = mode === 'route' && route ? [route, ...others].flatMap(r => r.geometry) : mode === 'drive' && position ? ([[-0.012, -0.007], [0.012, 0.016]] as LngLat[]).map(d => [position[0] + d[0], position[1] + d[1]] as LngLat) : pin ? ([[-0.02, -0.015], [0.02, 0.015]] as LngLat[]).map(d => [pin[0] + d[0], pin[1] + d[1]] as LngLat) : CITY_BOUNDARY;
  const { sw, ne } = fit(pts), kx = KX, vh = Math.max(80, size.h - top - bottom - 80), k = Math.min((size.w - 90) / Math.max(0.01, (ne[0] - sw[0]) * kx), vh / Math.max(0.01, ne[1] - sw[1])), mx = (sw[0] + ne[0]) / 2, my = (sw[1] + ne[1]) / 2, cy = top + 40 + vh / 2;
  const P = (p: LngLat) => [size.w / 2 + (p[0] - mx) * kx * k, cy - (p[1] - my) * k], S = (l: LngLat[]) => l.map(p => P(p).join()).join(' ');
  return <Pressable accessibilityLabel="Map of Gurugram" style={[StyleSheet.absoluteFill, { backgroundColor: t.line }]} onLayout={e => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })} onPress={e => onPress?.([mx + (e.nativeEvent.locationX - size.w / 2) / k / kx, my - (e.nativeEvent.locationY - cy) / k])}>
    {size.w > 0 && <View pointerEvents="none" style={StyleSheet.absoluteFill}><Svg width={size.w} height={size.h}>
      <Polygon points={S(CITY_BOUNDARY)} fill={t.land} stroke="#3d7cc4" strokeWidth={2} strokeDasharray="8 6" />
      {d && <G transform={`translate(${size.w / 2 - (mx - 77) * kx * k} ${cy + (my - 28.4) * k}) scale(${k / FINE})`}>{[2, 1, 0].filter(i => i < 2 || k > 9000).map(i => <Path key={i} d={d[i]} fill="none" stroke={i === 0 ? '#e9b44c' : t.road} strokeWidth={([3.5, 2.5, 1.5][i] * (mode === 'drive' ? 2 : 1) * FINE) / k} strokeLinecap="round" strokeLinejoin="round" />)}</G>}
      {others.map(r => <Polyline key={r.id} points={S(r.geometry)} fill="none" stroke="#8e95bd" strokeWidth={6} strokeLinejoin="round" />)}
      {route && !hideRoute && !alert?.noRoute && <Polyline points={S(route.geometry)} fill="none" stroke={t.path} strokeWidth={8} strokeLinejoin="round" strokeLinecap="round" />}
      {alert?.segment && <Polyline points={S(alert.segment)} fill="none" stroke={STATUS_COLOR[alert.status]} strokeWidth={6} strokeLinecap="round" />}
      {JUNCTIONS.filter(j => mode !== 'city' || pin || ['CYB', 'IFF', 'RAJ', 'VAT', 'S56'].includes(j.id)).map(j => { const [x, y] = P(j.position); return x > 0 && x < size.w && <SvgText key={j.id} x={x} y={y - 9} fontSize={14} fontFamily={FONT.bold} fill={t.ink} textAnchor="middle">{j.name}</SvgText>; })}
      {[destination && [destination, '#ee4748'] as const, pin && [pin, '#3d7cc4'] as const].map(m => { if (!m) return null; const [x, y] = P(m[0]); return <Circle key={m[1]} cx={x} cy={y} r={11} fill={m[1]} stroke="#fff" strokeWidth={3} />; })}
    </Svg>{position && <Image source={vehicle ? CAR : PIN} style={{ position: 'absolute', width: 56, height: 56, left: P(position)[0] - 28, top: P(position)[1] - (vehicle ? 28 : 52) }} />}<Text style={{ position: 'absolute', right: 8, top: Math.max(0, size.h - bottom - 20), fontSize: 11, color: t.ink }}>{bad ? 'The roads could not be loaded' : '© OpenStreetMap contributors'}</Text></View>}
  </Pressable>;
}
