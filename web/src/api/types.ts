/** The contract with the backend (src/alquist_trace/api/main.py; the full schema is at /openapi.json). */

export type RunState = 'queued' | 'running' | 'done' | 'error';

export interface Run {
  id: string;
  name: string;
  created: string;
  state: RunState;
  state_since: string;
  error: string | null;
  warnings: string[];
  pack: string | null;
  task: string | null;
}

/** A norm document of a run: its file name and number of lines. */
export interface DocumentInfo {
  name: string;
  lines: number;
}

/** The verification of the current policy: the check of the last answer and the citation map. */
export interface Verification {
  check: { passed: boolean; feedback: string | null } | null;
  citations: Record<string, unknown> | null;
}

/** A run with what the review page shows: its norm documents, current policy and verification results. */
export interface RunDetail extends Run {
  documents: DocumentInfo[];
  policy: string | null;
  verification: Verification;
}

export interface TaskInfo {
  id: string;
  title: string;
}

/** A norm pack a run can start from: bundled with the app or uploaded. */
export interface Pack {
  id: string;
  title: string;
  organisation: string;
  source: 'bundled' | 'uploaded';
  tasks: TaskInfo[];
}
