import { useEffect, useState } from 'react';
import { api, HttpError } from '../../api/client';
import type { RunDetail } from '../../api/types';
import { isActive, POLL_MS } from '../state';

/** Fetches a run and polls it while it goes (queued, running); keeps polling through errors other than
 * an unknown run (the backend may restart). */
export function useRunStatus(id: string) {
  const [run, setRun] = useState<RunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setRun(null);
    setError(null);
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const r = await api.getRun(id);
        if (cancelled) return;
        setRun(r);
        setError(null);
        if (isActive(r.state)) timer = setTimeout(load, POLL_MS);
      } catch (e) {
        if (cancelled) return;
        setError((e as Error).message);
        if (!(e instanceof HttpError && e.status === 404)) timer = setTimeout(load, POLL_MS);
      }
    };
    load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [id]);

  return { run, error };
}
