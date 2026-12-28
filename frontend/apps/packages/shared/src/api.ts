import type { GpsFix, Incident, Place, LngLat, Report, ReportReceipt, Session, Signal, SignalMode, StatusDecision, Trip, TripEvent } from './types';

export interface TripStream { onEvent(e: TripEvent): void; onConnection(online: boolean): void }

/** Every backend call in one place. HttpApi talks to FastAPI. */
export interface RaahiApi {
  setToken(token: string | null): void;

  signIn(phone: string, password: string): Promise<Session>;
  signUp(phone: string, password: string): Promise<Session>;
  signInWithGoogle(idToken: string): Promise<Session>;
  requestResetCode(phone: string): Promise<void>;
  verifyResetCode(phone: string, code: string): Promise<{ resetToken: string }>;
  setPassword(resetToken: string, password: string): Promise<Session>;

  createTrip(origin: LngLat, destination: Place): Promise<Trip>;
  getTrip(id: string): Promise<Trip>;
  chooseRoute(id: string, routeId: string): Promise<Trip>;
  sendLocation(id: string, fix: GpsFix): Promise<void>;
  endTrip(id: string): Promise<void>;
  subscribe(id: string, stream: TripStream): () => void;
  submitReport(report: Report): Promise<ReportReceipt>;

  listIncidents(): Promise<Incident[]>;
  publishStatus(id: string, decision: StatusDecision): Promise<Incident>;
  requestEvidence(id: string): Promise<Incident>;
  listSignals(): Promise<Signal[]>;
  setSignal(id: string, mode: SignalMode, confirmedBy?: string): Promise<Signal>;
}

export class ApiError extends Error { constructor(public status: number, message: string) { super(message); this.name = 'ApiError'; } }
/** Another reviewer published first. Reload and look again. */
export class ConflictError extends ApiError { constructor(message = 'Another reviewer published first. Showing the latest decision.') { super(409, message); this.name = 'ConflictError'; } }
export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : 'Could not reach RAAHI. Check your internet and try again.');
