// Typed client for the FastAPI backend. All paths are relative (/api/...).

export type ProbKind = "measured" | "experimental";
export type ProfileKey = "driver" | "influencer" | "stabilizer" | "analyzer" | "unknown";
export type Dist = Record<string, number>;

export interface BehaviorProfile { primary: ProfileKey; secondary: ProfileKey; basis?: string }

export interface Character {
  id: number; name: string; kind: string; age?: number | null; occupation?: string | null;
  traits: Record<string, number | null>; resources: Record<string, number | null>;
  habits: string[]; goals: string[]; fears: string[]; triggers: string[]; values: string[];
  previous_decisions: string[]; known_patterns: string[];
  behavior_profile: BehaviorProfile; completeness: number;
}

export interface Variable { key: string; question: string; why: string; answers: string[]; impact: number; change_kind: string }
export interface CategoryMeta { label: string; outcomes: { key: string; label: string }[]; stages: string[]; variables: Variable[] }
export interface ProfileMeta { type: string; label: string; traits: string[]; motivated_by: string[]; note?: string }
export interface Meta {
  engine_version: string; weights_version: string; categories: Record<string, CategoryMeta>;
  profiles: Record<ProfileKey, ProfileMeta>; engines: string[]; horizons: string[];
  history_dataset: { status: string; cases: number; notes: string[] };
  probability_kinds: Record<ProbKind, string>;
}

export interface OutcomePick { role: string; key: string; label: string; probability: number; probability_kind: ProbKind; explanation: string; plausible?: boolean }
export interface CaseMatch { case_id: string; title: string; outcome: string; similarity: number; summary: string; stages: string[]; sources: { title: string; url: string }[]; divergence: { shared_in_order: number; only_in_case: string[]; only_in_situation: string[] } }
export interface EngineResult { engine: string; distribution: Dist; top: string; abstained: boolean; reason: string; probability_kind: ProbKind; basis: string; details: Record<string, any> }
export interface UnknownItem { key: string; type: string; question: string; why: string; impact: number; answers: string[]; status: "known" | "unknown"; answer: string | null; basis: string }
export interface Change { change_type: "real_world" | "new_evidence" | "user_action"; description: string; change: Record<string, any>; impact: number; flips_most_probable: boolean; recalculated: { most_probable: string; label: string; probability: number; distribution: Dist; probability_kind: ProbKind } }
export interface Forecast {
  engine_version: string; weights_version: string; question: string; category: string; stages: string[];
  outcomes: { key: string; label: string }[];
  prediction: { most_probable: OutcomePick; alternative: OutcomePick; unexpected_but_plausible: OutcomePick };
  distribution: Dist; probability_kind: ProbKind; engines: Record<string, EngineResult>;
  unknown_variables: { items: UnknownItem[]; missing: UnknownItem[]; confidence_reduction: number; known_facts: UnknownItem[]; assumptions: string[] };
  confidence: { level: string; engines_active: number; engines_agreeing_on_top: number; top_probability: number; confidence_reduction_from_unknowns: number };
  calibration_note: { text: string; probability_kind: ProbKind } | null;
  what_would_change?: Change[]; disclaimer: string;
}
export interface ForecastReq {
  question: string; category: string; stages: string[]; character_ids: number[];
  known_variables: Record<string, string>; profile_overrides?: Record<number, BehaviorProfile>; horizon: string;
}
export interface Sealed {
  id: number; kind: "forecast" | "self"; category: string; title: string; blind: boolean; hidden: boolean;
  sealed_at: string; expires_at: string; hash: string; prev_hash: string; nonce: string | null;
  weights_version: string; engine_version: string; status: "open" | "awaiting_verification" | "resolved";
  payload: any; outcome: { actual_key: string; notes: string | null; overlooked: string[]; recorded_at: string; hash: string } | null;
  analysis?: any;
}
export interface Verify { valid: boolean; hash_matches: boolean; chain_intact: boolean; verdict: string; stored_hash: string; recomputed_hash: string }
export interface TreeNode { id: string; kind: string; label: string; probability: number | null; path_probability: number | null; outcome?: string; children: TreeNode[] }
export interface Tree { category: string; stages: string[]; note: string; probability_kind: ProbKind; root: TreeNode }
export interface LegalDoc { id: string; version: string; order: number; title: string; body: string; checkbox_label: string; sha256: string; full_text: string }

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(path, { ...init, headers: { "Content-Type": "application/json", ...(init.headers || {}) } });
  if (r.status === 204) return undefined as T;
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body));
  return body as T;
}
const post = <T,>(path: string, data: unknown) => req<T>(path, { method: "POST", body: JSON.stringify(data) });

export const api = {
  meta: () => req<Meta>("/api/v2/meta"),
  characters: () => req<Character[]>("/api/characters"),
  createCharacter: (c: Partial<Character>) => post<Character>("/api/characters", c),
  updateCharacter: (id: number, c: Partial<Character>) => req<Character>(`/api/characters/${id}`, { method: "PUT", body: JSON.stringify(c) }),
  deleteCharacter: (id: number) => req<void>(`/api/characters/${id}`, { method: "DELETE" }),
  forecast: (f: ForecastReq) => post<Forecast>("/api/v2/forecast", f),
  seal: (f: ForecastReq & { title?: string; expires_at?: string }) => post<Sealed>("/api/v2/sealed", f),
  sealed: () => req<Sealed[]>("/api/v2/sealed"),
  sealedOne: (id: number) => req<Sealed>(`/api/v2/sealed/${id}`),
  verify: (id: number) => req<Verify>(`/api/v2/sealed/${id}/verify`),
  chain: () => req<{ records: number; valid: boolean; invalid_ids: number[] }>("/api/v2/sealed/chain"),
  recordOutcome: (id: number, actual_key: string, notes?: string, overlooked: string[] = []) =>
    post<Sealed>(`/api/v2/sealed/${id}/outcome`, { actual_key, notes, overlooked }),
  analysis: (id: number) => req<any>(`/api/v2/sealed/${id}/analysis`),
  tree: (t: { category: string; stages: string[]; depth: number; branching: number; decision?: string | null }) => post<Tree>("/api/v2/tree", t),
  accuracy: () => req<any>("/api/v2/accuracy"),
  weights: () => req<any>("/api/v2/weights"),
  tune: () => post<any>("/api/v2/learning/tune", {}),
  selfPredict: (b: unknown) => post<Sealed>("/api/v2/self/predict", b),
  legal: () => req<LegalDoc[]>("/api/legal"),
  acceptLegal: (client_id: string, document: string, version: string) =>
    post<{ accepted_at: string; sha256: string }>("/api/legal/accept", { client_id, document, version }),
};

export const pct = (p: number | null | undefined, d = 0) => (p == null ? "–" : `${(p * 100).toFixed(d)}%`);
export const pretty = (s: string) => s.replace(/_/g, " ");
