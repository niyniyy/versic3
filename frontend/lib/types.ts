export type Instrument = "keys" | "guitar" | "bass";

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

export interface Analysis {
  analysis_id: string;
  filename?: string | null;
  instrument: Instrument;
  notes: Note[];
  duration_s: number;
  warnings: string[];
  tab: TabData | null;
  tuning: { id: string; names: string[]; midi: number[] } | null;
  tempo?: { bpm: number; fit_bpm: number | null };
  key: KeyResult | null;
  scale: ScaleResult | null;
  pitch_classes: PitchClass[];
  chroma: Chroma;
  processing_s: number;
  created_at?: string;
}

export interface AskResult {
  answer: string;
  evidence: string[];
  sources: string[];
  mode: "llm" | "offline";
}
