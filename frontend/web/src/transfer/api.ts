import type {
  AiFieldName, AiStatus, AlertIn, AlertOut, AlertsOut, AnswerIn, AssignIn,
  AuditOut, AveragesOut, CaseOut, CasesOut, CaseStatus, ChecklistIn,
  EquipmentIn, EventsOut, FleetOut, FreeOut, GateIn, HelpIn, HospitalIn,
  LoginIn, LoginOut, MeOut, NavigationOut, NotArrivedIn, NoteReading,
  OptionsOut, PositionIn, PositionOut, ReadingIn, ReasonIn, ReferralIn,
  ShortlistIn, ShortlistOut, SimulateIn, SimulateOut, StepIn, TimelineOut,
} from "./types";

const SESSION_KEY = "raahi_transfer_session";
const LANG_KEY = "raahi_transfer_lang";

// Optional override if the frontend is hosted on a different origin than api_run.py.
export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, "") ?? "";

export class TransferApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
    message: string,
    public extra?: Record<string, unknown>,
  ) {
    super(message);
  }
}

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn;
}

function formatError(status: number, rawDetail: unknown): { message: string; extra?: Record<string, unknown> } {
  if (status === 401) return { message: "Session expired or wrong credentials. Please sign in." };
  if (status === 429) return { message: "Too many attempts. Please wait a minute and try again." };
  if (status === 413) return { message: "Request was too large (limit 16 KB)." };
  if (typeof rawDetail === "string") return { message: rawDetail };
  if (Array.isArray(rawDetail)) {
    const msgs = rawDetail.map((e) => {
      const loc = Array.isArray(e?.loc) ? e.loc.filter((p: unknown) => p !== "body").join(".") : "";
      const msg = typeof e?.msg === "string" ? e.msg : "invalid value";
      return loc ? `${loc}: ${msg}` : msg;
    });
    return { message: msgs.join("; ") || "Please check the form fields." };
  }
  if (rawDetail && typeof rawDetail === "object") {
    const obj = rawDetail as Record<string, unknown>;
    const message = typeof obj.message === "string" ? obj.message : `Request refused (${status})`;
    return { message, extra: obj };
  }
  return { message: `Request failed (${status})` };
}

async function request<T>(
  method: "GET" | "POST",
  path: string,
  token?: string,
  body?: unknown,
  timeoutMs = 20000,
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch {
    throw new TransferApiError(0, null, "Cannot reach the Raahi.ai backend. Check that api_run.py is running.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token && onUnauthorized) onUnauthorized();
    const { message, extra } = formatError(res.status, data?.detail);
    throw new TransferApiError(res.status, data?.detail, message, extra);
  }
  return data as T;
}

export function loadSession(): LoginOut | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as LoginOut) : null;
  } catch {
    return null;
  }
}

export function saveSession(session: LoginOut | null) {
  try {
    if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // ignore storage errors
  }
}

export function loadLang(): "en" | "hi" {
  try {
    return localStorage.getItem(LANG_KEY) === "hi" ? "hi" : "en";
  } catch {
    return "en";
  }
}

export function saveLang(lang: "en" | "hi") {
  try {
    localStorage.setItem(LANG_KEY, lang);
  } catch {
    // ignore
  }
}

export function wsUrl(): string {
  if (API_BASE) {
    const u = new URL(API_BASE, window.location.origin);
    u.protocol = u.protocol === "https:" ? "wss:" : "ws:";
    return `${u.origin}/api/live`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/api/live`;
}

export const transferApi = {
  // Auth & metadata
  login: (body: LoginIn) => request<LoginOut>("POST", "/api/login", undefined, body),
  me: (token: string) => request<MeOut>("GET", "/api/me", token),
  options: (token: string) => request<OptionsOut>("GET", "/api/options", token),
  roads: (token: string) => request<unknown>("GET", "/map/roads", token, undefined, 30000),
  events: (token: string, after = 0) => request<EventsOut>("GET", `/api/events?after=${after}`, token),
  times: (token: string) => request<AveragesOut>("GET", "/api/times", token),

  // Sending hospital
  aiStatus: (token: string) => request<AiStatus>("GET", "/api/ai", token),
  startNoteReading: (token: string, body: ReadingIn) =>
    request<NoteReading>("POST", "/api/referrals/note-readings", token, body),
  pollNoteReading: (token: string, readingId: string, typed: AiFieldName[]) => {
    const qs = new URLSearchParams();
    typed.forEach((f) => qs.append("typed", f));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<NoteReading>("GET", `/api/referrals/note-readings/${encodeURIComponent(readingId)}${suffix}`, token);
  },
  shortlist: (token: string, body: ShortlistIn) =>
    request<ShortlistOut>("POST", "/api/hospitals/shortlist", token, body),
  createCase: (token: string, body: ReferralIn) =>
    request<CaseOut>("POST", "/api/cases", token, body),
  changeHospital: (token: string, caseId: string, body: HospitalIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/hospital`, token, body),
  cancelCase: (token: string, caseId: string, body: ReasonIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/cancel`, token, body),

  // Shared cases
  cases: (token: string, status?: CaseStatus) =>
    request<CasesOut>("GET", status ? `/api/cases?status=${encodeURIComponent(status)}` : "/api/cases", token),
  getCase: (token: string, caseId: string) =>
    request<CaseOut>("GET", `/api/cases/${encodeURIComponent(caseId)}`, token),
  timeline: (token: string, caseId: string) =>
    request<TimelineOut>("GET", `/api/cases/${encodeURIComponent(caseId)}/timeline`, token),
  audit: (token: string, caseId: string) =>
    request<AuditOut>("GET", `/api/cases/${encodeURIComponent(caseId)}/audit`, token),

  // Ambulance service (dispatcher)
  fleet: (token: string) => request<FleetOut>("GET", "/api/ambulances", token),
  freeAmbulances: (token: string, caseId: string) =>
    request<FreeOut>("GET", `/api/cases/${encodeURIComponent(caseId)}/ambulances`, token),
  assign: (token: string, caseId: string, body: AssignIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/assign`, token, body),
  helpSeen: (token: string, caseId: string) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/help/seen`, token, {}),
  freeAmbulance: (token: string, caseId: string, body: ReasonIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/free-ambulance`, token, body),

  // Driver
  step: (token: string, caseId: string, body: StepIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/steps`, token, body),
  equipmentCheck: (token: string, caseId: string, body: EquipmentIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/equipment-check`, token, body),
  askHelp: (token: string, caseId: string, body: HelpIn = {}) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/help`, token, body),
  navigation: (token: string, caseId: string) =>
    request<NavigationOut>("GET", `/api/cases/${encodeURIComponent(caseId)}/navigation`, token),
  sendPosition: (token: string, caseId: string, body: PositionIn) =>
    request<PositionOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/position`, token, body),

  // Receiving hospital
  answer: (token: string, caseId: string, body: AnswerIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/answer`, token, body),
  checklist: (token: string, caseId: string, itemId: string, body: ChecklistIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/checklist/${encodeURIComponent(itemId)}`, token, body),
  gate: (token: string, caseId: string, body: GateIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/gate`, token, body),
  received: (token: string, caseId: string) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/received`, token, {}),
  notArrived: (token: string, caseId: string, body: NotArrivedIn) =>
    request<CaseOut>("POST", `/api/cases/${encodeURIComponent(caseId)}/not-arrived`, token, body),

  // Authority
  alerts: (token: string, openOnly = true) =>
    request<AlertsOut>("GET", `/api/alerts?open_only=${openOnly}`, token),
  alert: (token: string, alertId: string) =>
    request<AlertOut>("GET", `/api/alerts/${encodeURIComponent(alertId)}`, token),
  alertAction: (token: string, alertId: string, body: AlertIn) =>
    request<AlertOut>("POST", `/api/alerts/${encodeURIComponent(alertId)}/action`, token, body),

  // Demo simulation helper
  demoDrive: (token: string, caseId: string, body: SimulateIn) =>
    request<SimulateOut>("POST", `/api/demo/cases/${encodeURIComponent(caseId)}/drive`, token, body),
};
