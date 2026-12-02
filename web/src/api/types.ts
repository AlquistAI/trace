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

/**
 * The status of a citation in the citation map (Status in src/alquist_trace/citations/rego.py): valid as cited,
 * repaired (line numbers fixed from the quote) or invalid; 'uncited' is a rule's only, for one without citations.
 */
export type CitationStatus = 'valid' | 'repaired' | 'invalid' | 'uncited';

/** One checked citation: `from`/`to` are where the quote really is, `cited_from`/`cited_to` what the policy says. */
export interface Citation {
  document: string;
  from: number;
  to: number;
  cited_from: number;
  cited_to: number;
  quote: string;
  status: Exclude<CitationStatus, 'uncited'>;
  reason: string;
}

/** A rule of the policy with its citations; its status is the worst of them, uncited without any. */
export interface RuleCitations {
  rule: string;
  head: string;
  /** 1-based line of the policy where the rule starts. */
  line: number;
  status: CitationStatus;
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
 * Where a running run is: the stage going on (null between the last stage and the end), all stages in order, and the
 * model turn while it generates out of the most it may take (both null outside the generate stage). While the model
 * writes, `answer` is that turn's answer so far and `reasoning` how many characters of reasoning it sent (when the
 * server sends reasoning apart); each null until a streaming provider sends some.
 */
export interface Progress {
  stage: string | null;
  stages: string[];
  turn: number | null;
  max_turns: number | null;
  answer: string | null;
  reasoning: number | null;
}

/** A run with what the review page shows: its norm documents, current policy and verification results. */
export interface RunDetail extends Run {
  documents: DocumentInfo[];
  policy: string | null;
  /** The number of the current policy version (1: as generated); null without a policy. */
  version: number | null;
  verification: Verification;
  /** Null unless the run is running. */
  progress: Progress | null;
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
  origin: 'bundled' | 'uploaded';
  tasks: TaskInfo[];
}
