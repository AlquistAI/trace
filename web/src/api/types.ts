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

/** One checked citation: `from`/`to` are where the quote really is, `cited_from`/`cited_to` what the policy says. */
export interface Citation {
  document: string;
  from: number;
  to: number;
  cited_from: number;
  cited_to: number;
  quote: string;
  status: 'valid' | 'repaired' | 'invalid';
  reason: string;
}

/** A rule of the policy with its citations; its status is the worst of them, uncited without any. */
export interface RuleCitations {
  rule: string;
  head: string;
  /** 1-based line of the policy where the rule starts. */
  line: number;
  status: Citation['status'] | 'uncited';
  citations: Citation[];
}

export interface CitationMap {
  rules: RuleCitations[];
}

/**
 * The verification of a policy version: its check (compile, package, public examples), the citation map and one
 * warning per invalid citation. `version` is the policy version they are for; after a save it lags until re-verify.
 */
export interface Verification {
  check: { passed: boolean; feedback: string | null } | null;
  citations: CitationMap | null;
  warnings: string[];
  version: number | null;
}

/**
 * Where a run is in the pipeline: the stage that runs now (null before the first), all stages in order, and the turn
 * of the feedback loop out of the most it may take (null outside the generate stage).
 */
export interface RunProgress {
  stage: string | null;
  stages: string[];
  turn: number | null;
  max_turns: number | null;
}

/** A run with what the review page shows: its norm documents, current policy and verification results. */
export interface RunDetail extends Run {
  /** Present while the run goes; absent from a backend that does not report it. */
  progress?: RunProgress | null;
  documents: DocumentInfo[];
  policy: string | null;
  /** The number of the current policy version (1: as generated); null without a policy. */
  version: number | null;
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
