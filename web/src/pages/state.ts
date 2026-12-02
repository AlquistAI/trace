import type { BadgeTone } from '../components/ui/Badge';
import type { Progress, RunState } from '../api/types';

export const STATE_LABEL: Record<RunState, string> = { queued: 'Queued', running: 'Running', done: 'Done', error: 'Error' };
export const STATE_TONE: Record<RunState, BadgeTone> = { queued: 'neutral', running: 'warning', done: 'accent', error: 'danger' };
export const isActive = (state: RunState) => state === 'queued' || state === 'running';

/** How often a page asks for the status of a run that is still going. */
export const POLL_MS = 1500;

/** The progress of a running run in words, e.g. "Stage 3 of 4: generate, model turn 2"; null without a stage. */
export function progressLabel(progress: Progress | null): string | null {
  if (!progress?.stage) return null;
  const stage = `Stage ${progress.stages.indexOf(progress.stage) + 1} of ${progress.stages.length}: ${progress.stage}`;
  return progress.turn ? `${stage}, model turn ${progress.turn}` : stage;
}
