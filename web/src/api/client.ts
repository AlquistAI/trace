import type { Pack, Run, RunDetail } from './types';

/** Thin fetch wrappers over the backend API (see types.ts). Dev: Vite proxies /api to :8000. */
const BASE = '/api';

/** A non-2xx answer of the API. */
export class HttpError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(`${status}: ${detail}`);
  }
}

async function check(res: Response): Promise<Response> {
  if (res.ok) return res;
  let detail = res.statusText;
  try {
    const body = await res.json();
    detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail ?? body);
  } catch {
    /* not JSON */
  }
  throw new HttpError(res.status, detail);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  return (await check(await fetch(BASE + path, init))).json() as Promise<T>;
}

export const api = {
  listPacks: () => request<Pack[]>('/packs'),

  /** Upload the files of a chosen pack folder, each named by its path (pack.json, docs/…, tasks/…). */
  uploadPack: (files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append('files', f, f.webkitRelativePath || f.name));
    return request<Pack>('/packs', { method: 'POST', body: form });
  },

  listRuns: () => request<Run[]>('/runs'),

  /** Start a run on a task of a norm pack; it runs in the background (poll getRun). */
  createRun: (pack: string, task: string) =>
    request<Run>('/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pack, task }) }),

  getRun: (id: string) => request<RunDetail>(`/runs/${encodeURIComponent(id)}`),

  /** Save an edited policy as a new version of the run; it becomes the current policy. */
  saveVersion: (id: string, policy: string) =>
    request<RunDetail>(`/runs/${encodeURIComponent(id)}/versions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ policy }),
    }),

  /** Verify the current policy version again: compile check, public examples and citations. */
  verify: (id: string) => request<RunDetail>(`/runs/${encodeURIComponent(id)}/verify`, { method: 'POST' }),

  /** Where the current policy version downloads from, as a .rego file. */
  policyUrl: (id: string) => `${BASE}/runs/${encodeURIComponent(id)}/policy.rego`,

  /** Text of a norm document; line n of the text is line n of every citation. */
  getDocument: async (id: string, name: string): Promise<string> =>
    (await check(await fetch(`${BASE}/runs/${encodeURIComponent(id)}/documents/${encodeURIComponent(name)}`))).text(),
};
