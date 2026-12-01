// The music journal lives in this browser (localStorage). The analyses themselves are in the backend database.
export interface JournalEntry {
  id: string;
  filename: string;
  key: string;
  scale: string;
  notes: number;
  savedAt: string;
}

const KEY = "versic-journal-v1";

export function loadJournal(): JournalEntry[] {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as JournalEntry[]) : [];
  } catch {
    return [];
  }
}

export function addToJournal(e: JournalEntry): void {
  try {
    const list = loadJournal().filter((x) => x.id !== e.id);
    list.unshift(e);
    localStorage.setItem(KEY, JSON.stringify(list.slice(0, 50)));
  } catch {
    // storage blocked: the journal just stays empty
  }
}

export function clearJournal(): void {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // ignore
  }
}

/** Simple achievements derived from the journal. */
export function badges(entries: JournalEntry[]): { name: string; earned: boolean; hint: string }[] {
  const keys = new Set(entries.map((e) => e.key));
  return [
    { name: "First upload", earned: entries.length >= 1, hint: "Analyse one recording" },
    { name: "Practice streak", earned: entries.length >= 5, hint: "Analyse 5 recordings" },
    { name: "Key explorer", earned: keys.size >= 3, hint: "Find 3 different keys" },
  ];
}
