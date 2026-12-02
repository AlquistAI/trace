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
}

/** A norm document of a run: its file name and number of lines. */
export interface DocumentInfo {
  name: string;
  lines: number;
}
