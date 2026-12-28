// Made from frontend/handoff/types.ts: the exact shapes of the /api addresses. Copy it again when that file changes.
// A field with ? may be missing: your role may not see it, or it does not apply.

export interface AiField {
  value: string | ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
  known: boolean;
  filled_by: "ai";
  check: "sure" | "please_check"; // sure: the note plainly says so, by simple rules. It does not mean correct: staff still confirm
  why: "medical" | "not_found" | "not_in_note" | "unclear" | "orders_in_note" | null; // why it must be checked; null when sure
}

export interface AiStatus {
  state: "idle" | "loading" | "ready" | "off";
  reason: "failed" | "low_memory" | null;
  message: string | null;
}

export interface AlertIn {
  action: "acknowledge" | "clearing" | "approve_public" | "pause_public" | "resume_public" | "stop_public";
}

/** What the authority sees: nothing about the patient. */
export interface AlertOut {
  id: string;
  ambulance: string;
  state: "informed" | "acknowledged" | "clearing";
  route_area: RouteArea;
  informed_at: string;
  acknowledged_at: string | null;
  clearing_at: string | null;
  ended_at: string | null;
  public_approval: PublicApproval;
  public: PublicAlert[]; // the newest last; at most one is active, and its area moves with the ambulance
  simulated: boolean;
  position: PositionInfo | null;
  eta: Estimate | null;
}

export interface AlertsOut {
  alerts: AlertOut[];
}

export interface AnswerIn {
  answer: "accepted" | "accepted_with_limits" | "declined";
  reason?: string | null; // Do not type the patient's name, phone number or address.
  limits?: string | null; // Do not type the patient's name, phone number or address.
  cannot_provide?: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
}

export interface Area {
  lat: number;
  lon: number;
  radius_m: number;
}

export interface AssignIn {
  ambulance_id: string;
  reason?: string | null; // needed only to replace an ambulance. Do not type the patient's name, phone number or address.
  basic_reason?: string | null; // needed only to give a basic ambulance to a case that asked for an advanced one. Do not type the patient's name, phone number or address.
}

export interface AuditOut {
  entries: AuditRow[];
}

export interface AuditRow {
  at: string;
  actor: string;
  role: string;
  action: string;
  reason: string;
}

export interface Averages {
  cases: number;
  average_minutes: Record<string, number>;
  slowest: string | null;
}

export interface AveragesOut {
  simulated: Averages;
  real: Averages;
  time_saved: null;
  time_saved_note: string;
}

export interface BasicForAdvanced {
  reason: string;
  missing_equipment: ("stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box")[];
  confirmed_by: string;
  at: string;
}

export interface CaseAmbulance {
  id: string;
  type: "basic" | "advanced";
  driver_name: string;
  equipment: ("stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box")[];
  assigned_at: string;
}

/** Fields a role may not see are left out, not null. */
export interface CaseOut {
  id: string;
  status: "open" | "waiting_for_confirmation" | "closed" | "closed_unconfirmed" | "cancelled";
  hospital_answer: HospitalAnswer;
  patient_code?: string | null;
  simulated?: boolean | null;
  created_at?: string | null;
  updated_at?: string | null;
  closed_at?: string | null;
  cancel_reason?: string | null;
  priority?: "critical" | "urgent" | "stable" | null;
  needs?: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[] | null;
  other_need?: string | null;
  ambulance_type?: "basic" | "advanced" | null;
  sending_hospital?: Hospital | null;
  receiving_hospital?: Hospital | null;
  referral?: Referral | null; // hospitals only
  declined?: DeclinedBy[] | null; // sending hospital and ambulance service only
  ambulance?: CaseAmbulance | null;
  driver_step?: "accepted" | "started" | "reached_patient" | "patient_on_board" | "on_the_way" | "reached_hospital" | "handover_done" | null;
  next_step?: "accepted" | "started" | "reached_patient" | "patient_on_board" | "on_the_way" | "reached_hospital" | "handover_done" | null; // driver only
  next_action?: string | null; // the one thing this user should do now
  equipment_needed?: Option[] | null; // driver only
  equipment_check?: EquipmentCheck | null;
  help?: HelpCall | null;
  confirmation?: Confirmation | null;
  basic_for_advanced?: BasicForAdvanced | null; // not for the driver
  release?: Release | null; // null unless the driver is late with "Handover done"
  checklist?: CheckItem[] | null;
  readiness?: Readiness | null;
  position?: PositionInfo | null;
  eta?: Estimate | null;
  warnings?: string[] | null; // only in the reply to assign
  repeated?: boolean | null; // only in the reply to a step: it had been done already
}

export interface CasesOut {
  cases: CaseOut[];
}

export interface CheckItem {
  id: string;
  label: Text;
  status: "not_started" | "arranging" | "ready";
  who: string | null;
  updated_at: string | null;
}

export interface ChecklistIn {
  status: "not_started" | "arranging" | "ready";
  who?: string | null; // hospital staff or team. Do not type the patient's name, phone number or address.
}

/** The two taps of a handover. */
export interface Confirmation {
  state: "waiting" | "confirmed" | "confirmed_late" | "not_confirmed" | "not_arrived" | null; // null before the driver's tap
  driver_at: string | null; // Handover done
  hospital_at: string | null; // Patient received
  reminders: number;
  reminded_at: string | null;
  not_arrived_at: string | null;
  note: string | null;
}

export interface DeclinedBy {
  hospital: Hospital;
  reason: string;
  at: string;
}

export interface Direction {
  key: string;
  text: Text;
}

export interface EquipmentCheck {
  items: Record<string, boolean>;
  missing: string[];
  at: string;
  blocks: false;
}

export interface EquipmentIn {
  items: Partial<Record<"stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box", boolean>>;
}

export interface Estimate {
  label: string;
  minutes: number;
  minutes_low: number;
  minutes_high: number;
  distance_m: number;
  arrive_at: string;
  calculated_at: string;
  method: "road_map" | "straight_line";
  how: string;
  speed_sources: Record<string, number>;
  live_bus_age_min: number[] | null;
  bus_data_until: string | null;
  bus_data_age_h: number | null;
  to?: "pickup" | "receiving_hospital" | null;
  live_position?: boolean | null; // only for a case or emergency. false: worked out from an old position, or from none. Say so
}

export interface EventsOut {
  events: LiveEvent[];
  last_id: number;
}

export interface FleetAmbulance {
  id: string;
  type: "basic" | "advanced";
  equipment: ("stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box")[];
  driver_name: string;
  lat: number | null; // null: nobody knows where it is, because the driver's phone has not shared it
  lon: number | null;
  free: boolean;
  case_id: string | null;
  tracking?: Tracking | null; // only in live operation, not in the demo
}

export interface FleetOut {
  ambulances: FleetAmbulance[];
}

export interface FreeAmbulance {
  id: string;
  type: "basic" | "advanced";
  equipment: ("stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box")[];
  driver_name: string;
  lat: number | null; // null: nobody knows where it is, because the driver's phone has not shared it
  lon: number | null;
  free: boolean;
  case_id: string | null;
  tracking?: Tracking | null; // only in live operation, not in the demo
  right_type: boolean;
  missing_equipment: ("stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box")[];
  warnings: string[];
  estimate: Estimate | null; // null when nobody knows where the ambulance is
}

export interface FreeOut {
  ambulances: FreeAmbulance[];
}

export interface GateIn {
  gate: string; // Do not type the patient's name, phone number or address.
}

export interface HandoverTimes {
  driver_at: string | null;
  hospital_at: string | null;
  state: string | null;
}

export interface HelpCall {
  kind: string;
  at: string;
  seen_at: string | null;
}

export interface HelpIn {
  kind?: "breakdown" | "medical" | "blocked" | "other";
}

export interface Hospital {
  id: string;
  name: string;
  lat: number;
  lon: number;
}

export interface HospitalAnswer {
  state: "waiting" | "accepted" | "accepted_with_limits" | "declined";
  asked_at?: string | null;
  answered_at?: string | null;
  reason?: string | null;
  limits?: string | null;
  cannot_provide?: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
  reminders?: number;
  reminded_at?: string | null;
}

export interface HospitalIn {
  receiving_hospital: string;
  reason?: string | null; // Do not type the patient's name, phone number or address.
}

export interface LiveEvent {
  id: number;
  type: string;
  at: string;
  urgent: boolean;
  text: Text;
  data: Record<string, unknown>;
  simulated: boolean;
  case_id?: string | null;
  missed?: boolean | null; // only live, and only true: it happened while you were not connected
}

export interface LoginIn {
  username: string;
  password: string;
}

export interface LoginOut {
  token: string;
  role: "sending_hospital" | "ambulance_service" | "driver" | "receiving_hospital" | "authority" | "operator";
  username: string;
}

export interface MeOut {
  username: string;
  role: "sending_hospital" | "ambulance_service" | "driver" | "receiving_hospital" | "authority" | "operator";
  hospital: Hospital | null;
  ambulance: string | null;
}

export interface NavigationOut {
  to: "pickup" | "receiving_hospital";
  hospital: Hospital;
  entry_gate: string | null;
  google_maps_url: string;
  hospital_has_accepted: boolean | null;
}

export interface NotArrivedIn {
  note?: string | null; // Do not type the patient's name, phone number or address.
}

export interface NoteIn {
  text: string; // Do not type the patient's name, phone number or address.
}

export interface NoteOut {
  ai: "ready" | "loading" | "off";
  message: string;
  fields: Record<string, AiField> | null;
  staff_must_choose: string[];
  staff_must_confirm: boolean;
  model: string | null;
}

export interface NoteReading {
  id: string | null; // ask with this; null when the AI is not there
  ai: "reading" | "ready" | "loading" | "off";
  message: string;
  seconds: number; // since the reading began
  limit_s: number;
  fields: Record<string, AiField> | null; // only fields that no person has touched
  not_filled: Record<string, AiField>; // what the AI found for fields that a person has touched. Show it beside them, never fill it in
  staff_must_choose: string[];
  staff_must_confirm: boolean;
  model: string | null;
}

export interface Option {
  id: string;
  label: Text;
}

export interface OptionsOut {
  priorities: Option[];
  needs: Option[];
  age_groups: Option[];
  ambulance_types: Option[];
  equipment: Option[];
  help_kinds: Option[];
  checklist_states: Option[];
  driver_steps: Option[];
  city: Text;
  hospital_answer_s: number;
  demo_mode: boolean;
  sample_referrals: Record<string, unknown>[];
  text_help: TextHelp[]; // show it beside every field that a person types in
  confirm_remind_s: number;
  confirm_close_s: number;
  driver_remind_s: number;
  driver_late_s: number;
  hindi_checked: boolean;
}

export interface PositionIn {
  lat: number;
  lon: number;
  seq?: number | null; // rising number, for example Date.now(); older ones are ignored
  age_s?: number | null; // seconds since the phone measured it: (Date.now() - position.timestamp) / 1000. Left out: just now
  accuracy_m?: number | null; // coords.accuracy, only as the phone gives it
  speed_kmh?: number | null; // coords.speed * 3.6, only if the phone gives it
  heading?: number | null; // coords.heading, only if the phone gives it
}

export interface PositionInfo {
  lat: number;
  lon: number;
  at: string;
  age_s: number;
  stale: boolean;
  simulated: boolean;
  accuracy_m?: number | null; // as the phone gave it; null if it did not
  speed_kmh?: number | null;
  heading?: number | null;
  received_at?: string | null; // when the server got it; `at` is when the phone measured it
}

export interface PositionOut {
  case_id: string;
  position: PositionInfo | null;
  eta: Estimate | null;
  inside_hospital?: string | null; // the ambulance is inside the verified edge of the receiving hospital: ask the driver "are you there?". Never a step by itself
  ignored?: "older" | "jump" | null; // why the position just sent was not used: older than the last one, or a jump no vehicle can make
}

export interface PublicAlert {
  id: string;
  state: "active" | "ended";
  simulated: boolean;
  label: string;
  road: string | null;
  area: Area;
  text: Text;
  approved_by: string;
  started_at: string;
  moved_at?: string | null; // when the area last moved on
  moves?: number; // how often this alert has moved on with the ambulance
  ended_at: string | null;
  end_reason: string | null;
  sent: Sent;
  nearest_m?: number | null;
}

export interface PublicApproval {
  state: "not_approved" | "approved" | "paused" | "stopped" | "needs_approval";
  approved_at: string | null;
  approved_by: string | null;
}

export interface Readiness {
  ready: boolean;
  missing: string[];
  missing_text: Text[];
  entry_gate: string;
}

export interface ReadingIn {
  text: string; // Do not type the patient's name, phone number or address.
  typed?: ("reason" | "needs" | "other_need" | "ambulance_type" | "age_group" | "contact_person" | "note")[]; // fields that a person has already touched, also if they emptied them
}

export interface ReasonIn {
  reason: string; // Do not type the patient's name, phone number or address.
}

export interface Referral {
  priority: "critical" | "urgent" | "stable";
  reason: string;
  needs: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
  other_need: string | null;
  age_group: "newborn" | "child" | "teen" | "adult" | "senior" | "unknown";
  ambulance_type: "basic" | "advanced";
  contact_person: string;
  note: string;
  ai_filled: string[];
  confirmed_by: string;
}

export interface ReferralIn {
  priority: "critical" | "urgent" | "stable";
  reason: string; // Do not type the patient's name, phone number or address.
  needs: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
  other_need?: string | null; // Do not type the patient's name, phone number or address.
  age_group: "newborn" | "child" | "teen" | "adult" | "senior" | "unknown";
  ambulance_type: "basic" | "advanced";
  receiving_hospital: string;
  contact_person: string; // hospital staff or desk. Do not type the patient's name, phone number or address.
  note?: string | null; // Do not type the patient's name, phone number or address.
  ai_filled?: ("reason" | "needs" | "other_need" | "ambulance_type" | "age_group" | "contact_person" | "note")[];
  staff_confirmed: boolean; // true once a member of staff has checked the form
  request_id?: string | null; // made by the screen; the same one never makes two cases
}

/** The hospital has confirmed the patient, but the driver has not tapped "Handover done". */
export interface Release {
  driver_reminded_at: string | null;
  service_told_at: string | null; // from now on the ambulance service may free the ambulance
  freed_at: string | null;
  freed_by?: string | null; // ambulance service and sending hospital only
  reason?: string | null; // ambulance service and sending hospital only
}

export interface RouteArea {
  roads: string[];
  direction: Direction | null;
  note: string;
}

export interface Sent {
  channel: string;
  simulated: boolean;
  people_reached: number;
}

export interface ShortlistHospital {
  id: string;
  name: string;
  lat: number;
  lon: number;
  matches: boolean;
  missing: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
  missing_text: Text[];
  unknown?: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[]; // the hospital has not said whether it has these: call them. Not the same as missing
  ask_hospital: string[];
  status: Record<string, number>;
  status_note: string;
  estimate: Estimate;
}

export interface ShortlistIn {
  needs: ("icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other")[];
  case_id?: string | null; // leaves out hospitals that declined this case
}

export interface ShortlistOut {
  hospitals: ShortlistHospital[];
  how: string;
}

export interface SimulateIn {
  action: "start" | "stop";
  speed?: number;
  auto_steps?: boolean;
}

export interface SimulateOut {
  case_id: string;
  running: boolean;
  speed: number;
  auto_steps: boolean;
  simulated: boolean;
}

export interface StepIn {
  step: "accepted" | "started" | "reached_patient" | "patient_on_board" | "on_the_way" | "reached_hospital" | "handover_done";
}

export interface Text {
  en: string;
  hi: string;
}

export interface TextHelp {
  form: string;
  field: string;
  text: Text;
}

export interface TimelineOut {
  case_id: string;
  patient_code: string;
  simulated: boolean;
  steps: TimelineStep[];
  minutes: Record<string, number>;
  total_minutes: number | null;
  slowest: string | null;
  handover: HandoverTimes;
  note: string;
  time_saved: null;
  time_saved_note: string;
}

export interface TimelineStep {
  step: string;
  at: string;
  attempt: number;
}

export interface Tracking {
  state: "live" | "stale" | "off" | "never"; // off: the driver stopped sharing; never: no place was ever shared
  age_s: number | null;
  accuracy_m: number | null;
  connected: boolean; // the driver's screen has a live connection
}

export type EventType = "referral_received" | "hospital_reminder" | "hospital_no_answer" | "hospital_accepted" | "hospital_accepted_with_limits" | "hospital_declined" | "hospital_changed" | "request_withdrawn" | "job_assigned" | "job_withdrawn" | "ambulance_assigned" | "step_done" | "equipment_warning" | "help_needed" | "help_seen" | "ambulance_left" | "ambulance_near" | "ambulance_arrived" | "readiness_changed" | "hospital_ready" | "emergency_started" | "emergency_updated" | "emergency_ended" | "authority_acknowledged" | "authority_clearing" | "public_alerts_changed" | "public_approval_needed" | "public_alert_started" | "public_alert_moved" | "public_alert_ended" | "basic_ambulance_assigned" | "handover_reminder" | "driver_handover_reminder" | "ambulance_still_busy" | "ambulance_freed" | "patient_received" | "patient_not_arrived" | "case_closed" | "case_closed_unconfirmed" | "case_cancelled";

/** What /api/live sends. */
export type LiveMessage =
  | { type: "hello"; last_id: number }
  | { type: "ping" }
  | { type: "presence"; drivers: Record<string, string> }
  | { type: "position"; case_id?: string; alert_id?: string; position: PositionInfo | null; eta: Estimate | null }
  | (Omit<LiveEvent, "type"> & { type: EventType });
