import type { FeatureCollection } from "geojson";

export type Access = {
  kind: string; lat: number | null; lon: number | null; label: string | null; status: "unverified" | "verified" | "rejected";
  from_feature: number | null; verification_source: string | null; verified_on: string | null; notes: string | null; version: number;
};
export type Hospital = {
  hospital_id: string; name: string; address: string | null; campus: { lat: number; lon: number; note: string };
  contact_phone: string | null; contact_type: string | null; emergency_phone: string | null; published_service: string | null;
  contact_url: string | null; service_url: string | null; campus_source_url: string | null; extra_source_url: string | null; reviewed_on: string | null;
  gate_status: string; bed_availability: string; transfer_acceptance: string; ambulance_routing: string; access: Record<string, Access | null>;
};
export type Feature = {
  id: number; hospital_id: string; hospital_name: string; kind: string; source: string; road_source: string | null; reviewed_on: string | null; notes: string | null;
  routing_enabled: boolean; ambulance_access_verified: boolean; on_foot_only: boolean;
};
export type Preview = {
  label: string; state: string; why: string; origin: string; destination: string; warnings: string[]; times: string;
  routes: { distance_m: number; duration_s: number; geometry: { type: "LineString"; coordinates: [number, number][] } }[];
};
export type Config = { centre: { lat: number; lon: number }; cesium_token: string | null; attribution: { text: string; url: string } };
export type Layers = { boundaries: boolean; buildings: boolean; access: boolean };
export type Picked = { hospital: string } | { feature: number } | null;
export type MapProps = {
  config: Config; roads: FeatureCollection; hospitals: Hospital[]; features: FeatureCollection; layers: Layers;
  from: string; to: string; route: Preview | null; picked: Picked; onPick: (p: Picked) => void; onPlace: (lat: number, lon: number) => void;
};

/** Each kind has its own letter, shape and colour, so that colour is never the only difference. */
export const KINDS: Record<string, { name: string; mark: string; colour: string; shape: "square" | "round" | "diamond"; layer: keyof Layers }> = {
  hospital_site: { name: "Hospital site (mapped area)", mark: "", colour: "#0b6b3a", shape: "square", layer: "boundaries" },
  possible_enclosure: { name: "Possible surrounding enclosure", mark: "", colour: "#8a5300", shape: "square", layer: "boundaries" },
  hospital_building: { name: "Hospital building", mark: "", colour: "#1757a6", shape: "square", layer: "buildings" },
  candidate_entry_gate: { name: "Candidate entry gate", mark: "IN", colour: "#1757a6", shape: "square", layer: "access" },
  candidate_exit_gate: { name: "Candidate exit gate", mark: "OUT", colour: "#6a3fb5", shape: "square", layer: "access" },
  nearby_gate: { name: "Nearby gate, direction unknown", mark: "G?", colour: "#5c6470", shape: "square", layer: "access" },
  emergency_ward_entrance: { name: "Emergency ward door (on foot)", mark: "E", colour: "#b00020", shape: "round", layer: "access" },
  service_road_junction: { name: "Service road junction", mark: "J", colour: "#8a5300", shape: "diamond", layer: "access" },
  driveway_endpoint: { name: "Driveway endpoint", mark: "D", colour: "#4a5a75", shape: "diamond", layer: "access" },
};
export const ACCESS: Record<string, string> = {
  entry_gate: "Ambulance entry gate", exit_gate: "Ambulance exit gate", emergency_dropoff: "Emergency drop-off point", approach_road: "Approach road",
};

/** The same mark as a picture, for the 3D map. */
export function picture(mark: string, colour: string, shape: "square" | "round" | "diamond" | "home", ring = "#ffffff") {
  const c = document.createElement("canvas"), size = shape === "home" ? 72 : 56;
  c.width = c.height = size;
  const g = c.getContext("2d")!, m = size / 2, r = m - 5;
  g.beginPath();
  if (shape === "round") g.arc(m, m, r, 0, 7);
  else if (shape === "diamond") { g.moveTo(m, 3); g.lineTo(size - 3, m); g.lineTo(m, size - 3); g.lineTo(3, m); g.closePath(); }
  else g.roundRect(5, 5, size - 10, size - 10, shape === "home" ? 14 : 5);
  g.fillStyle = colour; g.fill(); g.lineWidth = 5; g.strokeStyle = ring; g.stroke();
  g.fillStyle = "#fff"; g.font = `800 ${shape === "home" ? 38 : mark.length > 2 ? 17 : 22}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
  g.fillText(mark, m, m + 1);
  return c;
}
export const homeColour = (id: string, from: string, to: string) => (id === from ? "#1757a6" : id === to ? "#b35c00" : "#0b6b3a");
export const homeMark = (id: string, from: string, to: string) => (id === from ? "A" : id === to ? "B" : "H");
