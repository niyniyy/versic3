export type Instrument = "keys" | "guitar";

export interface Note {
  id: number;
  name: string;
  pitch_midi: number;
  start_s: number;
  end_s: number;
  confidence: number;
  string?: number | null;
  fret?: number | null;
}

export interface TabEvent {
  step: number;
  string: number;
  fret: number;
  length: number;
  midi: number;
  name: string;
  note_id: number;
  start_s: number;
}

export interface TabMeasure {
  index: number;
  events: TabEvent[];
}

export interface TabData {
  version: number;
  title: string;
  instrument: Instrument;
  tuning: { id: string; names: string[]; midi: number[] };
  bpm: number;
  beats_per_bar: number;
  steps_per_beat: number;
  steps_per_bar: number;
  offset_s: number;
  n_measures: number;
  n_events: number;
  unplaced: number;
  measures: TabMeasure[];
}

export interface KeyAlt {
  tonic: string;
  mode: string;
  score: number;
}

export interface KeyResult extends KeyAlt {
  alternatives: KeyAlt[];
  ambiguous: boolean;
}

export interface ScaleResult {
  tonic: string;
  name: string;
  pitch_classes: string[];
  coverage: number;
  unused: string[];
  match: number;
  alternatives: { name: string; match: number }[];
}

export interface PitchClass {
  name: string;
  weight: number;
  in_scale: boolean;
}

export interface Chroma {
  hop_s: number;
  frames: number;
  data: number[][]; // frames x 12, C first
}

export interface SongEducation {
  song_summary?: string | null;
  artist_summary?: string | null;
  wiki_url?: string | null;
  tags?: string[];
}

export interface SongInfo {
  title?: string | null;
  artist?: string | null;
  album?: string | null;
  release_date?: string | null;
  label?: string | null;
  genres?: string[];
  cover_art?: string | null;
  shazam_url?: string | null;
  identified_by?: string;
  education?: SongEducation;
}

export interface ChordSegment {
  chord: string;
  start_s: number;
  end_s: number;
  confidence: number;
}

export interface ChordSummary {
  timeline: ChordSegment[];
  top_chords: { chord: string; share: number }[];
  progression: string;
  roman_progression?: string;
}

export interface SongAnalytics {
  harmonic_ratio: number;
  percussive_ratio: number;
  brightness_hz: number;
  dynamic_range_db: number;
  note_density: number;
  pitch_range?: string | null;
  energy_curve: { t_s: number; energy: number }[];
}

export interface Analysis {
  analysis_id: string;
  kind?: "practice" | "song";
  filename?: string | null;
  source_url?: string | null;
  instrument: Instrument;
  notes: Note[];
  duration_s: number;
  warnings: string[];
  tab: TabData | null;
  tuning: { id: string; names: string[]; midi: number[] } | null;
  tempo?: { bpm: number; fit_bpm: number | null; stability?: number; beats?: number };
  key: KeyResult | null;
  scale: ScaleResult | null;
  pitch_classes: PitchClass[];
  chroma: Chroma;
  song?: SongInfo;
  chords?: ChordSummary;
  analytics?: SongAnalytics;
  processing_s: number;
  created_at?: string;
}

export interface AnalysisSummary {
  analysis_id: string;
  filename?: string | null;
  instrument: string;
  kind: "practice" | "song";
  song?: { title?: string | null; artist?: string | null } | null;
  key: string;
  scale: string;
  bpm?: number | null;
  notes: number;
  created_at: string;
}

export interface AskResult {
  answer: string;
  evidence: string[];
  sources: string[];
  mode: "llm" | "offline";
}

export interface AgentClaim {
  claim: string;
  event_ids?: Array<string | number>;
  tool?: string;
  evidence?: string[];
}

export interface AgentAnswer {
  observed: AgentClaim[];
  inferred: AgentClaim[];
  suggestions: string[];
  limitations: string[];
}

export interface AgentTraceStep {
  step: number;
  action: string;
  name?: string;
  thought?: string;
  args?: unknown;
  result?: unknown;
  ok?: boolean;
  error?: string;
  problems?: string[];
  validated?: boolean;
}

export interface AgentResult {
  answer: AgentAnswer;
  text: string;
  trace: AgentTraceStep[];
  tool_calls: number;
  mode: "llm" | "fallback" | "offline-policy";
  validated: boolean;
}

export interface HealthStatus {
  ok: boolean;
  chunks: number;
  transcriber?: {
    requested: string;
    active: string;
    fallback: boolean;
    checkpoint?: string;
    reason?: string;
  };
  agent?: {
    llm_configured: boolean;
    provider: "gemini" | "openai" | "offline-policy";
    model: string | null;
    max_steps: number;
    tools: string[];
  };
}
