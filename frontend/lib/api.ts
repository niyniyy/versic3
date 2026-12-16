import type { AgentResult, Analysis, AnalysisSummary, AskResult, HealthStatus, Instrument, TabData } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export type Stage = "uploading" | "analysing";

const UNREACHABLE = "Cannot reach the versic backend. Is uvicorn running on port 8000?";

function messageFrom(status: number, text: string): string {
  try {
    const body = JSON.parse(text);
    if (body?.detail) {
      return typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    }
  } catch {
    // not JSON
  }
  return `Request failed (${status})`;
}

export function analyzeFile(
  file: File,
  instrument: Instrument,
  tuning: string,
  onStage?: (stage: Stage, percent?: number) => void
): Promise<Analysis> {
  const form = new FormData();
  form.append("file", file);
  form.append("instrument", instrument);
  form.append("tuning", tuning);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/analyze`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onStage?.("uploading", Math.round((e.loaded / e.total) * 100));
    };
    xhr.upload.onload = () => onStage?.("analysing");
    xhr.onerror = () => reject(new Error(UNREACHABLE));
    xhr.ontimeout = () => reject(new Error("The server took too long. Try a shorter clip."));
    xhr.timeout = 300000;
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as Analysis);
        } catch {
          reject(new Error("The server sent back something unreadable."));
        }
      } else {
        reject(new Error(messageFrom(xhr.status, xhr.responseText)));
      }
    };
    onStage?.("uploading", 0);
    xhr.send(form);
  });
}

export function analyzeSong(
  params: { file?: File | null; url?: string; instrument: Instrument; tuning: string },
  onStage?: (stage: Stage, percent?: number) => void
): Promise<Analysis> {
  const form = new FormData();
  if (params.file) form.append("file", params.file);
  if (params.url) form.append("url", params.url);
  form.append("instrument", params.instrument);
  form.append("tuning", params.tuning);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/song/analyze`);
    xhr.upload.onprogress = (e) => {
      if (params.file && e.lengthComputable) {
        onStage?.("uploading", Math.round((e.loaded / e.total) * 100));
      }
    };
    xhr.upload.onload = () => onStage?.("analysing");
    xhr.onerror = () => reject(new Error(UNREACHABLE));
    xhr.ontimeout = () => reject(new Error("Song analysis timed out. Try a shorter video or clip."));
    xhr.timeout = 300000;
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as Analysis);
        } catch {
          reject(new Error("The server sent back something unreadable."));
        }
      } else {
        reject(new Error(messageFrom(xhr.status, xhr.responseText)));
      }
    };
    onStage?.(params.file ? "uploading" : "analysing", 0);
    xhr.send(form);
  });
}

export async function listAnalyses(): Promise<AnalysisSummary[]> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/analyses`);
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  const data = await res.json();
  return data.items ?? [];
}

export async function getAnalysis(id: string): Promise<Analysis> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/analysis/${encodeURIComponent(id)}`);
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  return res.json();
}

export async function rebuildTab(id: string, bpm: number): Promise<TabData> {
  const form = new FormData();
  form.append("bpm", String(bpm));
  let res: Response;
  try {
    res = await fetch(`${API_URL}/analysis/${encodeURIComponent(id)}/tab`, { method: "POST", body: form });
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  return res.json();
}

export async function ask(question: string, analysisId: string): Promise<AskResult> {
  const form = new FormData();
  form.append("question", question);
  form.append("analysis_id", analysisId);
  let res: Response;
  try {
    res = await fetch(`${API_URL}/ask`, { method: "POST", body: form });
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  return res.json();
}

export async function askAgent(question: string, analysisId: string): Promise<AgentResult> {
  const form = new FormData();
  form.append("question", question);
  form.append("analysis_id", analysisId);
  let res: Response;
  try {
    res = await fetch(`${API_URL}/agent`, { method: "POST", body: form });
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  return res.json();
}

export async function getHealth(): Promise<HealthStatus> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/health`);
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  return res.json();
}

export async function seedDemos(): Promise<{ seeded_ids: string[]; items: AnalysisSummary[] }> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/demo/seed`, { method: "POST" });
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!res.ok) throw new Error(messageFrom(res.status, await res.text()));
  return res.json();
}
