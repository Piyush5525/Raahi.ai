import { useEffect, useRef, useState } from "react";
import {
  ArcType, buildModuleUrl, Cartesian2, Cartesian3, CesiumWidget, Cesium3DTileset, ClassificationType, Color, createOsmBuildingsAsync, createWorldTerrainAsync,
  ClockRange, ColorGeometryInstanceAttribute, defined, Entity, GeometryInstance, GroundPolylineGeometry, GroundPolylinePrimitive, HeightReference, Ion, LabelStyle,
  Math as CesiumMath, PolylineColorAppearance, PolylineDashMaterialProperty, ScreenSpaceEventHandler, ScreenSpaceEventType, VerticalOrigin,
} from "cesium";
import "cesium/Build/Cesium/Widgets/CesiumWidget/CesiumWidget.css";
import { homeColour, homeMark, KINDS, MapProps, picture } from "./marks";

(buildModuleUrl as any).setBaseUrl("/cesium/");
const FAR = Number.POSITIVE_INFINITY;
const colour = (c: string, a = 1) => Color.fromCssColorString(c).withAlpha(a);

/** 3D map: ground heights and buildings from Cesium ion, our own OpenStreetMap roads on top. */
export default function Map3D(p: MapProps) {
  const box = useRef<HTMLDivElement>(null), credits = useRef<HTMLDivElement>(null), view = useRef<CesiumWidget | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading"), [note, setNote] = useState(""), [drawing, setDrawing] = useState(true);
  const now = useRef(p);
  now.current = p;

  useEffect(() => {
    let v: CesiumWidget, gone = false;
    try {
      if (p.config.cesium_token) Ion.defaultAccessToken = p.config.cesium_token;
      v = new CesiumWidget(box.current!, { baseLayer: false, creditContainer: credits.current!, scene3DOnly: true, shouldAnimate: false, requestRenderMode: true, maximumRenderTimeChange: FAR });
    } catch { setState("failed"); return; }
    view.current = v;
    v.clock.clockRange = ClockRange.UNBOUNDED;
    v.scene.globe.baseColor = colour("#e9ecf1");
    v.scene.globe.depthTestAgainstTerrain = false;
    v.camera.setView({ destination: Cartesian3.fromDegrees(77.066, 28.375, 7500), orientation: { heading: 0, pitch: CesiumMath.toRadians(-42), roll: 0 } });
    const taps = new ScreenSpaceEventHandler(v.scene.canvas);
    taps.setInputAction((e: { position: Cartesian2 }) => {
      const at = v.camera.getPickRay(e.position), ground = at && v.scene.globe.pick(at, v.scene);
      if (ground) { const c = v.scene.globe.ellipsoid.cartesianToCartographic(ground); now.current.onPlace(CesiumMath.toDegrees(c.latitude), CesiumMath.toDegrees(c.longitude)); }
      // points lie on top of areas, so they win
      const ids = v.scene.drillPick(e.position, 12).filter((x) => x.id instanceof Entity).map((x) => String(x.id.id));
      const id = ids.find((x) => x.startsWith("home:")) ?? ids.find((x) => x.startsWith("point:")) ?? ids.find((x) => x.startsWith("area:"));
      if (id) now.current.onPick(id.startsWith("home:") ? { hospital: id.slice(5) } : { feature: Number(id.split(":")[1]) });
    }, ScreenSpaceEventType.LEFT_CLICK);
    const main = ["motorway", "trunk", "primary", "secondary"];
    GroundPolylinePrimitive.initializeTerrainHeights().then(() => {
      if (gone) return;
      const lines = p.roads.features.filter((f) => main.includes(f.properties!.kind)).flatMap((f) => {
        const c = (f.geometry as any).coordinates as number[][];
        return c.length < 2 ? [] : [new GeometryInstance({
          geometry: new GroundPolylineGeometry({ positions: Cartesian3.fromDegreesArray(c.flat()), width: f.properties!.kind === "secondary" ? 2 : 4, arcType: ArcType.GEODESIC }),
          attributes: { color: ColorGeometryInstanceAttribute.fromColor(colour(f.properties!.kind === "secondary" ? "#9aa5b8" : "#d09a35")) } })];
      });
      v.scene.groundPrimitives.add(new GroundPolylinePrimitive({ geometryInstances: lines, appearance: new PolylineColorAppearance() }));
      v.scene.requestRender();
    }).catch(() => setNote("The roads could not be drawn."));
    Promise.allSettled([createWorldTerrainAsync(), createOsmBuildingsAsync()]).then(([ground, buildings]) => {
      if (gone) return;
      if (ground.status === "fulfilled") v.terrainProvider = ground.value;
      if (buildings.status === "fulfilled") v.scene.primitives.add(buildings.value as Cesium3DTileset);
      if (ground.status === "rejected" || buildings.status === "rejected") setNote("Ground heights or buildings from Cesium ion did not load. Check the token and the connection; the rest still works.");
      setState("ready");
      const seen = v.scene.globe.tileLoadProgressEvent.addEventListener((waiting) => { if (waiting === 0) { seen(); setDrawing(false); } });
      v.scene.requestRender();
    });
    return () => { gone = true; taps.destroy(); v.destroy(); view.current = null; };
  }, [p.roads, p.config]);

  useEffect(() => {
    const v = view.current;
    if (!v) return;
    v.entities.removeAll();
    const mark = (id: string, lon: number, lat: number, image: HTMLCanvasElement, size: number, text?: string) => v.entities.add({
      id, position: Cartesian3.fromDegrees(lon, lat),
      billboard: { image: image as any, width: size, height: size, heightReference: HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: FAR },
      ...(text ? { label: { text, font: "600 14px system-ui, sans-serif", fillColor: colour("#12294a"), outlineColor: Color.WHITE, outlineWidth: 5, style: LabelStyle.FILL_AND_OUTLINE,
        verticalOrigin: VerticalOrigin.TOP, pixelOffset: new Cartesian2(0, size / 2 + 2), heightReference: HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: FAR } } : {}),
    });
    for (const f of p.features.features) {
      const q = f.properties!, k = KINDS[q.kind], on = p.picked && "feature" in p.picked && p.picked.feature === q.id;
      if (!p.layers[k.layer]) continue;
      if (f.geometry.type === "Point") mark(`point:${q.id}`, f.geometry.coordinates[0], f.geometry.coordinates[1], picture(k.mark, k.colour, k.shape, on ? "#ffb454" : "#fff"), 30);
      else if (f.geometry.type === "Polygon") {
        const ring = Cartesian3.fromDegreesArray(f.geometry.coordinates[0].flat());
        v.entities.add({ id: `area:${q.id}`, polygon: { hierarchy: ring as any, material: colour(k.colour, q.kind === "hospital_building" ? 0.45 : 0.25), classificationType: ClassificationType.TERRAIN } });
        v.entities.add({ id: `area:${q.id}:line`, polyline: { positions: ring, width: 3, clampToGround: true, classificationType: ClassificationType.TERRAIN,
          material: q.kind === "possible_enclosure" ? new PolylineDashMaterialProperty({ color: colour(k.colour) }) : colour(k.colour) } });
      }
    }
    for (const h of p.hospitals) mark(`home:${h.hospital_id}`, h.campus.lon, h.campus.lat, picture(homeMark(h.hospital_id, p.from, p.to), homeColour(h.hospital_id, p.from, p.to), "home",
      p.picked && "hospital" in p.picked && p.picked.hospital === h.hospital_id ? "#ffb454" : "#fff"), 40, h.name);
    p.route?.routes.slice(0, 1).forEach((r) => v.entities.add({ id: "route", polyline: { positions: Cartesian3.fromDegreesArray(r.geometry.coordinates.flat()), width: 7, clampToGround: true,
      material: new PolylineDashMaterialProperty({ color: colour("#7a4fd0"), dashLength: 24 }) } }));
    v.scene.requestRender();
  }, [p.features, p.hospitals, p.layers, p.from, p.to, p.picked, p.route]);

  useEffect(() => {
    const v = view.current, h = p.picked && "hospital" in p.picked ? p.hospitals.find((x) => x.hospital_id === (p.picked as any).hospital) : null;
    if (v && h) { v.camera.setView({ destination: Cartesian3.fromDegrees(h.campus.lon, h.campus.lat - 0.0062, 900), orientation: { heading: 0, pitch: CesiumMath.toRadians(-45), roll: 0 } }); v.scene.requestRender(); }
  }, [p.picked]);

  return <>
    {(state === "loading" || (state === "ready" && drawing)) && <p className="map-note" role="status">Loading the 3D map…</p>}
    {state === "failed" && <p className="map-note error" role="alert">The 3D map cannot be drawn on this device. The 2D map still works.</p>}
    {note && <p className="map-note error" role="alert">{note}</p>}
    <div ref={box} className="map cesium" role="region" aria-label="3D map of Gurugram" data-ready={state === "ready"} />
    <div ref={credits} className="cesium-credits" />
  </>;
}
