import { act, fireEvent, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderWithTheme } from '../../test/render';
import { POLL_MS } from '../state';
import RunPage from './RunPage';

const POLICY = `package harbour.loan

import rego.v1

# Policy 2.1: only permanent employees borrow
default allow := false
`;

const DOCUMENTS: Record<string, string> = {
  '01_policy.md': '# Equipment policy\n\n2.1 Only permanent employees may borrow.\n',
  '02_definitions.md': '# Definitions\n\nPermanent employee: on an open-ended contract.\n',
};

const RUN = {
  id: 'R1',
  name: 'Equipment loan check',
  created: '2026-12-01T10:00:00+01:00',
  state_since: '2026-12-01T10:00:00+01:00',
  error: null,
  warnings: [],
  pack: 'harbour',
  task: 't1_loan',
  documents: [
    { name: '01_policy.md', lines: 3 },
    { name: '02_definitions.md', lines: 3 },
  ],
  version: 1,
  verification: { check: null, citations: null, warnings: [], version: null },
};

const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

/** A backend whose run R1 answers each poll with the next of `states` (the last one repeats). */
function serve(states: { state: string; policy: string | null; error?: string }[]) {
  let polls = 0;
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const path = decodeURIComponent(String(input));
    const doc = path.match(/^\/api\/runs\/R1\/documents\/(.+)$/);
    if (doc) return new Response(DOCUMENTS[doc[1]]);
    if (path === '/api/runs/R1') return json({ ...RUN, ...states[Math.min(polls++, states.length - 1)] });
    return new Response('{"detail": "not found"}', { status: 404 });
  });
}

function renderRun() {
  renderWithTheme(
    <MemoryRouter initialEntries={['/runs/R1']}>
      <Routes>
        <Route path="/runs/:id" element={<RunPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

const editor = () => document.querySelector('.cm-content');

afterEach(() => vi.useRealTimers());

describe('RunPage', () => {
  it('shows the progress of a running run, then its policy beside the norm documents', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'], shouldAdvanceTime: true }); // the poll; the editor keeps real frames
    serve([
      { state: 'running', policy: null },
      { state: 'done', policy: POLICY },
    ]);
    renderRun();

    expect(await screen.findByText('Running')).toBeInTheDocument();
    expect(editor()).toBeNull();
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS));

    expect(await screen.findByText('Done')).toBeInTheDocument();
    expect(editor()?.textContent).toContain('default allow := false');
    expect(await screen.findByText('2.1 Only permanent employees may borrow.')).toBeInTheDocument();
    const options = screen.getByRole('combobox', { name: 'Norm document' }).querySelectorAll('option');
    expect(Array.from(options, (o) => o.value)).toEqual(['01_policy.md', '02_definitions.md']);
  });

  it('highlights the policy as Rego', async () => {
    serve([{ state: 'done', policy: POLICY }]);
    renderRun();
    await screen.findByText('Done');

    const tokens = (cls: string) => Array.from(document.querySelectorAll(`.cm-content .${cls}`), (e) => e.textContent);
    expect(tokens('tok-keyword')).toEqual(expect.arrayContaining(['package', 'import', 'default']));
    expect(tokens('tok-comment')).toEqual(['# Policy 2.1: only permanent employees borrow']);
    expect(tokens('tok-bool')).toEqual(['false']);
  });

  it('shows citations as plain comment text', async () => {
    const cited = `package p\n\n# [[01_policy.md:3-3]] "Only permanent employees may borrow."\nallow if input.permanent\n`;
    serve([{ state: 'done', policy: cited }]);
    renderRun();
    await screen.findByText('Done');

    expect(editor()?.textContent).toContain('# [[01_policy.md:3-3]] "Only permanent employees may borrow."');
  });

  it('resizes the panes with the divider', async () => {
    serve([{ state: 'done', policy: POLICY }]);
    renderRun();
    const divider = await screen.findByRole('separator', { name: 'Resize the panes' });
    const before = Number(divider.getAttribute('aria-valuenow'));

    fireEvent.keyDown(divider, { key: 'ArrowLeft' });

    expect(Number(divider.getAttribute('aria-valuenow'))).toBeLessThan(before);
  });

  it('says why a run failed and still shows its norm documents', async () => {
    serve([{ state: 'error', policy: null, error: 'ProviderError: LLM_API_KEY is not set' }]);
    renderRun();

    expect(await screen.findByRole('alert')).toHaveTextContent('LLM_API_KEY is not set');
    expect(await screen.findByText('2.1 Only permanent employees may borrow.')).toBeInTheDocument();
    expect(screen.getByText('No policy in this run.')).toBeInTheDocument();
  });
});
