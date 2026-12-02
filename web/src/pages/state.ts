import type { BadgeTone } from '../components/ui/Badge';
import type { RunState } from '../api/types';

export const STATE_LABEL: Record<RunState, string> = { queued: 'Queued', running: 'Running', done: 'Done', error: 'Error' };
export const STATE_TONE: Record<RunState, BadgeTone> = { queued: 'neutral', running: 'warning', done: 'accent', error: 'danger' };
export const isActive = (state: RunState) => state === 'queued' || state === 'running';

/** How often a page asks for the status of a run that is still going. */
export const POLL_MS = 1500;
