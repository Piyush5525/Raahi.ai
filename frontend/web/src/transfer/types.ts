// Generated from frontend/handoff/types.ts — exact contract with backend/src/workflow_api.py (API 1.5.1).
// Do not add extra fields to *In payloads: the backend uses extra="forbid".

export type Priority = "critical" | "urgent" | "stable";
export type Need = "icu_bed" | "ventilator" | "oxygen" | "blood" | "specialist" | "cath_lab" | "operation_theatre" | "other";
export type AgeGroup = "newborn" | "child" | "teen" | "adult" | "senior" | "unknown";
export type AmbulanceType = "basic" | "advanced";
export type Equipment = "stretcher" | "oxygen" | "ventilator" | "monitor" | "blood_box";
export type Role = "sending_hospital" | "ambulance_service" | "driver" | "receiving_hospital" | "authority" | "operator";
export type DriverStep = "accepted" | "started" | "reached_patient" | "patient_on_board" | "on_the_way" | "reached_hospital" | "handover_done";
export type CheckState = "not_started" | "arranging" | "ready";
export type CaseStatus = "open" | "waiting_for_confirmation" | "closed" | "closed_unconfirmed" | "cancelled";
export type AiFieldName = "reason" | "needs" | "other_need" | "ambulance_type" | "age_group" | "contact_person" | "note";
export type Lang = "en" | "hi";

export interface Text {
  en: string;
  hi: string;
}

export interface Option {
  id: string;
  label: Text;
}

export interface TextHelp {
  form: string;
  field: string;
  text: Text;
}

export interface AiField {
  value: string | Need[];
  known: boolean;
  filled_by: "ai";
  check: "sure" | "please_check";
  why: "medical" | "not_found" | "not_in_note" | "unclear" | "orders_in_note" | null;
}

export interface AiStatus {
  state: "idle" | "loading" | "ready" | "off";
  reason: "failed" | "low_memory" | null;
  message: string | null;
}

export interface AlertIn {
  action: "acknowledge" | "clearing" | "approve_public" | "pause_public" | "resume_public" | "stop_public";
}

export interface Area {
  lat: number;
  lon: number;
  radius_m: number;
}

export interface Sent {
  channel: string;
  simulated: boolean;
  people_reached: number;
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
  moved_at?: string | null;
  moves?: number;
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

export interface Direction {
  key: string;
  text: Text;
}

export interface RouteArea {
  roads: string[];
  direction: Direction | null;
  note: string;
}

export interface PositionInfo {
  lat: number;
  lon: number;
  at: string;
  age_s: number;
  stale: boolean;
  simulated: boolean;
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
  live_position?: boolean | null;
}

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
  public: PublicAlert[];
  simulated: boolean;
  position: PositionInfo | null;
  eta: Estimate | null;
}

export interface AlertsOut {
  alerts: AlertOut[];
}

export interface AnswerIn {
  answer: "accepted" | "accepted_with_limits" | "declined";
  reason?: string | null;
  limits?: string | null;
  cannot_provide?: Need[];
}

export interface AssignIn {
  ambulance_id: string;
  reason?: string | null;
  basic_reason?: string | null;
}

export interface AuditRow {
  at: string;
  actor: string;
  role: string;
  action: string;
  reason: string;
}

export interface AuditOut {
  entries: AuditRow[];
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
  missing_equipment: Equipment[];
  confirmed_by: string;
  at: string;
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
  cannot_provide?: Need[];
  reminders?: number;
  reminded_at?: string | null;
}

export interface CaseAmbulance {
  id: string;
  type: AmbulanceType;
  driver_name: string;
  equipment: Equipment[];
  assigned_at: string;
}

export interface CheckItem {
  id: string;
  label: Text;
  status: CheckState;
  who: string | null;
  updated_at: string | null;
}

export interface ChecklistIn {
  status: CheckState;
  who?: string | null;
}

export interface Confirmation {
  state: "waiting" | "confirmed" | "confirmed_late" | "not_confirmed" | "not_arrived" | null;
  driver_at: string | null;
  hospital_at: string | null;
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

export interface EquipmentCheck {
  items: Record<string, boolean>;
  missing: string[];
  at: string;
  blocks: false;
}

export interface EquipmentIn {
  items: Partial<Record<Equipment, boolean>>;
}

export interface HelpCall {
  kind: string;
  at: string;
  seen_at: string | null;
}

export interface HelpIn {
  kind?: "breakdown" | "medical" | "blocked" | "other";
}

export interface Readiness {
  ready: boolean;
  missing: string[];
  missing_text: Text[];
  entry_gate: string;
}

export interface Referral {
  priority: Priority;
  reason: string;
  needs: Need[];
  other_need: string | null;
  age_group: AgeGroup;
  ambulance_type: AmbulanceType;
  contact_person: string;
  note: string;
  ai_filled: string[];
  confirmed_by: string;
}

export interface Release {
  driver_reminded_at: string | null;
  service_told_at: string | null;
  freed_at: string | null;
  freed_by?: string | null;
  reason?: string | null;
}

export interface CaseOut {
  id: string;
  status: CaseStatus;
  hospital_answer: HospitalAnswer;
  patient_code?: string | null;
  simulated?: boolean | null;
  created_at?: string | null;
  updated_at?: string | null;
  closed_at?: string | null;
  cancel_reason?: string | null;
  priority?: Priority | null;
  needs?: Need[] | null;
  other_need?: string | null;
  ambulance_type?: AmbulanceType | null;
  sending_hospital?: Hospital | null;
  receiving_hospital?: Hospital | null;
  referral?: Referral | null;
  declined?: DeclinedBy[] | null;
  ambulance?: CaseAmbulance | null;
  driver_step?: DriverStep | null;
  next_step?: DriverStep | null;
  next_action?: string | null;
  equipment_needed?: Option[] | null;
  equipment_check?: EquipmentCheck | null;
  help?: HelpCall | null;
  confirmation?: Confirmation | null;
  basic_for_advanced?: BasicForAdvanced | null;
  release?: Release | null;
  checklist?: CheckItem[] | null;
  readiness?: Readiness | null;
  position?: PositionInfo | null;
  eta?: Estimate | null;
  warnings?: string[] | null;
  repeated?: boolean | null;
}

export interface CasesOut {
  cases: CaseOut[];
}

export interface FleetAmbulance {
  id: string;
  type: AmbulanceType;
  equipment: Equipment[];
  driver_name: string;
  lat: number;
  lon: number;
  free: boolean;
  case_id: string | null;
}

export interface FleetOut {
  ambulances: FleetAmbulance[];
}

export interface FreeAmbulance extends FleetAmbulance {
  right_type: boolean;
  missing_equipment: Equipment[];
  warnings: string[];
  estimate: Estimate;
}

export interface FreeOut {
  ambulances: FreeAmbulance[];
}

export interface GateIn {
  gate: string;
}

export interface HandoverTimes {
  driver_at: string | null;
  hospital_at: string | null;
  state: string | null;
}

export interface HospitalIn {
  receiving_hospital: string;
  reason?: string | null;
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
  missed?: boolean | null;
}

export interface EventsOut {
  events: LiveEvent[];
  last_id: number;
}

export interface LoginIn {
  username: string;
  password: string;
}

export interface LoginOut {
  token: string;
  role: Role;
  username: string;
}

export interface MeOut {
  username: string;
  role: Role;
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
  note?: string | null;
}

export interface NoteIn {
  text: string;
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
  id: string | null;
  ai: "reading" | "ready" | "loading" | "off";
  message: string;
  seconds: number;
  limit_s: number;
  fields: Record<string, AiField> | null;
  not_filled: Record<string, AiField>;
  staff_must_choose: string[];
  staff_must_confirm: boolean;
  model: string | null;
}

export interface SampleReferral {
  priority: Priority;
  reason: string;
  needs: Need[];
  age_group: AgeGroup;
  ambulance_type: AmbulanceType;
  other_need?: string | null;
  note?: string | null;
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
  sample_referrals: SampleReferral[];
  text_help: TextHelp[];
  confirm_remind_s: number;
  confirm_close_s: number;
  driver_remind_s: number;
  driver_late_s: number;
  hindi_checked: boolean;
}

export interface PositionIn {
  lat: number;
  lon: number;
  seq?: number | null;
  age_s?: number | null;
}

export interface PositionOut {
  case_id: string;
  position: PositionInfo | null;
  eta: Estimate | null;
  ignored?: "older" | "jump" | null;
}

export interface ReadingIn {
  text: string;
  typed?: AiFieldName[];
}

export interface ReasonIn {
  reason: string;
}

export interface ReferralIn {
  priority: Priority;
  reason: string;
  needs: Need[];
  other_need?: string | null;
  age_group: AgeGroup;
  ambulance_type: AmbulanceType;
  receiving_hospital: string;
  contact_person: string;
  note?: string | null;
  ai_filled?: AiFieldName[];
  staff_confirmed: boolean;
  request_id?: string | null;
}

export interface ShortlistHospital {
  id: string;
  name: string;
  lat: number;
  lon: number;
  matches: boolean;
  missing: Need[];
  missing_text: Text[];
  ask_hospital: string[];
  status: Record<string, number>;
  status_note: string;
  estimate: Estimate;
}

export interface ShortlistIn {
  needs: Need[];
  case_id?: string | null;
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
  step: DriverStep;
}

export interface TimelineStep {
  step: string;
  at: string;
  attempt: number;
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

export type EventType =
  | "referral_received" | "hospital_reminder" | "hospital_no_answer"
  | "hospital_accepted" | "hospital_accepted_with_limits" | "hospital_declined"
  | "hospital_changed" | "request_withdrawn" | "job_assigned" | "job_withdrawn"
  | "ambulance_assigned" | "step_done" | "equipment_warning" | "help_needed"
  | "help_seen" | "ambulance_left" | "ambulance_near" | "ambulance_arrived"
  | "readiness_changed" | "hospital_ready" | "emergency_started" | "emergency_updated"
  | "emergency_ended" | "authority_acknowledged" | "authority_clearing"
  | "public_alerts_changed" | "public_approval_needed" | "public_alert_started"
  | "public_alert_moved" | "public_alert_ended" | "basic_ambulance_assigned"
  | "handover_reminder" | "driver_handover_reminder" | "ambulance_still_busy"
  | "ambulance_freed" | "patient_received" | "patient_not_arrived"
  | "case_closed" | "case_closed_unconfirmed" | "case_cancelled";

export type LiveMessage =
  | { type: "hello"; last_id: number }
  | { type: "ping" }
  | { type: "position"; case_id?: string; alert_id?: string; position: PositionInfo | null; eta: Estimate | null }
  | (Omit<LiveEvent, "type"> & { type: EventType });
