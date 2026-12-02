import type { RunProgress, RunState } from '../../api/types';

/** One line under the run name: what the state means for the reviewer. */
export const STATE_HINT: Record<RunState, string> = {
  queued: 'Waiting for a free worker…',
  running: 'The model is writing the policy…',
  done: 'The policy can be reviewed, edited and downloaded',
  error: 'Something failed: open the details',
};

/** Label of the row's action (what a click does). */
export const STATE_ACTION: Record<RunState, string> = {
  queued: 'Show progress',
  running: 'Show progress',
  done: 'Open run',
  error: 'Show error',
};

/** How long a run has been going: 45 s, 4 min 12 s, 1 h 04 min. */
export function formatElapsed(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  if (s < 60) return `${s} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`;
  return `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, '0')} min`;
}

export const formatDate = (iso: string) => {
  const d = new Date(iso);
  return isNaN(d.getTime()) ? iso : d.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' });
};

/**
 * How far a run is, 0..1: the finished stages, plus half of the current one, of which the turns taken so far of a
 * feedback loop count as part (so the bar moves while the model answers again).
 */
export function progressValue(progress: RunProgress | null | undefined): number {
  if (!progress || !progress.stage || progress.stages.length === 0) return 0;
  const index = progress.stages.indexOf(progress.stage);
  if (index < 0) return 0;
  const inStage = progress.turn && progress.max_turns ? (progress.turn - 0.5) / progress.max_turns : 0.5;
  return (index + inStage) / progress.stages.length;
}
