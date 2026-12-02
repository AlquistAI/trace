import type { DocumentInfo, Run } from './types';

/** Thin fetch wrappers over the backend API (see types.ts). Dev: Vite proxies /api to :8000. */
const BASE = '/api';

/** A non-2xx answer of the API. */
export class HttpError extends Error {
  constructor(
    readonly status: number,
    detail: string,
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
  listRuns: () => request<Run[]>('/runs'),

  /** Upload norm documents (Markdown) and start a run on them. */
  createRun: (files: File[], name?: string) => {
    const form = new FormData();
    files.forEach((f) => form.append('files', f, f.name));
    if (name) form.append('name', name);
    return request<Run>('/runs', { method: 'POST', body: form });
  },

  getRun: (id: string) => request<Run>(`/runs/${encodeURIComponent(id)}`),

  listDocuments: (id: string) => request<DocumentInfo[]>(`/runs/${encodeURIComponent(id)}/documents`),

  /** Text of a norm document; line n of the text is line n of every citation. */
  getDocument: async (id: string, name: string): Promise<string> =>
    (await check(await fetch(`${BASE}/runs/${encodeURIComponent(id)}/documents/${encodeURIComponent(name)}`))).text(),
};
