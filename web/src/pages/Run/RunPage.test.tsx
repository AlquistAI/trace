import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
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
  '03_memo.md': '# Memo\n\nFrom June, loans over 1500\nneed the approval of a manager.\n\nNothing else changes.\n',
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
    { name: '03_memo.md', lines: 6 },
  ],
  version: 1,
  verification: { check: null, citations: null, warnings: [], version: null },
};

const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

type Served = { state: string; policy: string | null; error?: string; verification?: unknown; progress?: unknown };

/** A backend whose run R1 answers each poll with the next of `states` (the last one repeats). */
function serve(states: Served[]) {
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

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** Fake polls and fake animation frames; time also runs on by itself, so the page's promises settle. */
const fakeFrames = () =>
  vi.useFakeTimers({
    toFake: ['setTimeout', 'clearTimeout', 'requestAnimationFrame', 'cancelAnimationFrame', 'performance'],
    shouldAdvanceTime: true,
  });

const STAGES = ['load', 'retrieve', 'generate', 'verify'];
const generating = (answer: string | null, reasoning: number | null = null) => ({
  state: 'running',
  policy: null,
  progress: { stage: 'generate', stages: STAGES, turn: 1, max_turns: 4, answer, reasoning },
});
const ANSWER = 'Here you go. ```rego package harbour.loan';
const MORE = ' default allow := false'.repeat(8);
const caret = () => document.querySelector('.cm-typing-caret');
const shown = () => editor()?.textContent?.length ?? 0;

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
    expect(Array.from(options, (o) => o.value)).toEqual(['01_policy.md', '02_definitions.md', '03_memo.md']);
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

  it('resizes the panes with the divider', async () => {
    serve([{ state: 'done', policy: POLICY }]);
    renderRun();
    const divider = await screen.findByRole('separator', { name: 'Resize the panes' });
    const before = Number(divider.getAttribute('aria-valuenow'));

    fireEvent.keyDown(divider, { key: 'ArrowLeft' });

    expect(Number(divider.getAttribute('aria-valuenow'))).toBeLessThan(before);
  });

  it('shows the stage a running run is in and the model turn while it generates', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'], shouldAdvanceTime: true });
    const stages = ['load', 'retrieve', 'generate', 'verify'];
    serve([
      { state: 'running', policy: null, progress: { stage: 'retrieve', stages, turn: null } },
      { state: 'running', policy: null, progress: { stage: 'generate', stages, turn: 2 } },
    ]);
    renderRun();

    expect(await screen.findByText('Stage 2 of 4: retrieve')).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
    expect(await screen.findByText('Stage 3 of 4: generate, model turn 2')).toBeInTheDocument();
  });

  it('says how far the model has reasoned before it writes any answer', async () => {
    serve([generating(null, 1200)]);
    renderRun();

    const thinking = await screen.findByRole('status', { name: 'The model is reasoning' });
    expect(thinking).toHaveTextContent('1,200 characters so far');
    expect(editor()).toBeNull();
  });

  it('types the new part of the answer out between polls, with a caret at its end', async () => {
    fakeFrames();
    serve([generating(ANSWER), generating(ANSWER + MORE)]);
    renderRun();
    await waitFor(() => expect(editor()?.textContent).toBe(ANSWER)); // what is there on opening shows at once
    expect(editor()?.getAttribute('contenteditable')).toBe('false');
    expect(caret()).not.toBeNull();

    await act(() => vi.advanceTimersByTimeAsync(POLL_MS)); // the next poll brings more
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS / 3));
    expect(shown()).toBeGreaterThan(ANSWER.length);
    expect(shown()).toBeLessThan((ANSWER + MORE).length);

    await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
    expect(editor()?.textContent).toBe(ANSWER + MORE);
  });

  it('shows the whole policy at once when the run is done, even in the middle of typing', async () => {
    fakeFrames();
    serve([generating(ANSWER), generating(ANSWER + MORE), { state: 'done', policy: POLICY }]);
    renderRun();
    await waitFor(() => expect(editor()?.textContent).toBe(ANSWER));
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS / 3));
    expect(shown()).toBeLessThan((ANSWER + MORE).length);

    await act(() => vi.advanceTimersByTimeAsync(POLL_MS * (2 / 3)));

    expect(await screen.findByText('Done')).toBeInTheDocument();
    expect(editor()?.textContent).toContain('default allow := false');
    expect(editor()?.textContent).not.toContain('Here you go.');
    expect(caret()).toBeNull();
  });

  it('shows the answer without typing or a caret to a reviewer who asks for reduced motion', async () => {
    const listeners = { addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} };
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce'), media: query, ...listeners }));
    fakeFrames();
    serve([generating(ANSWER), generating(ANSWER + MORE)]);
    renderRun();
    await waitFor(() => expect(editor()?.textContent).toBe(ANSWER));

    await act(() => vi.advanceTimersByTimeAsync(POLL_MS));

    expect(editor()?.textContent).toBe(ANSWER + MORE);
    expect(caret()).toBeNull();
  });

  it('says why a run failed and still shows its norm documents', async () => {
    serve([{ state: 'error', policy: null, error: 'ProviderError: LLM_API_KEY is not set' }]);
    renderRun();

    expect(await screen.findByRole('alert')).toHaveTextContent('LLM_API_KEY is not set');
    expect(await screen.findByText('2.1 Only permanent employees may borrow.')).toBeInTheDocument();
    expect(screen.getByText('No policy in this run.')).toBeInTheDocument();
  });

  describe('citations', () => {
    const MEMO_QUOTE = 'From June, loans over 1500 need the approval of a manager.';
    const CITED = `package p

# [[03_memo.md:3-4]] "${MEMO_QUOTE}"
needs_approval if input.value > 1500
`;
    const citation = (over: Record<string, unknown> = {}) => ({
      document: '03_memo.md',
      from: 3,
      to: 4,
      cited_from: 3,
      cited_to: 4,
      quote: MEMO_QUOTE,
      status: 'valid',
      reason: '',
      ...over,
    });
    const mapped = (...citations: ReturnType<typeof citation>[]) => ({
      check: null,
      citations: {
        rules: [
          {
            rule: 'needs_approval',
            head: 'needs_approval if input.value > 1500',
            line: 4,
            status: citations.reduce((s, c) => (c.status === 'invalid' || s === 'invalid' ? 'invalid' : c.status), 'valid'),
            citations,
          },
        ],
      },
    });
    /** The line numbers of the norm document highlighted for the opened citation. */
    const highlighted = () => Array.from(document.querySelectorAll<HTMLElement>('.ln-focus'), (e) => Number(e.dataset.line));

    it('opens the cited norm document at a click on a citation and highlights exactly the cited lines', async () => {
      serve([{ state: 'done', policy: CITED, verification: mapped(citation()) }]);
      renderRun();
      await screen.findByText('2.1 Only permanent employees may borrow.');

      await userEvent.click(await screen.findByRole('button', { name: /03_memo\.md:3-4/ }));

      expect(screen.getByRole('combobox', { name: 'Norm document' })).toHaveValue('03_memo.md');
      await waitFor(() => expect(highlighted()).toEqual([3, 4]));
    });

    it('highlights where the quote really is for a citation whose line numbers were repaired', async () => {
      const shifted = CITED.replace('03_memo.md:3-4', '03_memo.md:1-2');
      const repaired = citation({ cited_from: 1, cited_to: 2, status: 'repaired', reason: 'cited lines 1-2, the quote is on lines 3-4' });
      serve([{ state: 'done', policy: shifted, verification: mapped(repaired) }]);
      renderRun();

      await userEvent.click(await screen.findByRole('button', { name: /03_memo\.md:1-2/ }));

      await waitFor(() => expect(highlighted()).toEqual([3, 4]));
    });

    it('shows an invalid or out-of-range citation as plain text with a warning, and the page keeps working', async () => {
      const policy = `${CITED}
# [[03_memo.md:40-41]] "Loans are free."
free if true

# [[missing.md:1-1]] "Anything."
other if true
`;
      const invalid = citation({ from: 40, to: 41, cited_from: 40, cited_to: 41, quote: 'Loans are free.', status: 'invalid', reason: 'lines 40-41 are outside 03_memo.md' });
      serve([{ state: 'done', policy, verification: mapped(citation(), invalid) }]); // missing.md is not in the map
      renderRun();
      await screen.findByText('2.1 Only permanent employees may borrow.');

      const warnings = await screen.findAllByRole('img', { name: /Invalid citation/ });
      expect(warnings.map((w) => w.getAttribute('aria-label'))).toEqual([
        'Invalid citation: lines 40-41 are outside 03_memo.md',
        'Invalid citation: no norm document missing.md',
      ]);
      expect(screen.queryByRole('button', { name: /03_memo\.md:40-41|missing\.md/ })).toBeNull();
      await userEvent.click(within(editor() as HTMLElement).getByText(/03_memo\.md:40-41/));
      expect(highlighted()).toEqual([]);

      await userEvent.click(screen.getByRole('button', { name: /03_memo\.md:3-4/ })); // the valid one still opens
      await waitFor(() => expect(highlighted()).toEqual([3, 4]));
    });

    it('shows a policy without citations side by side with the norm documents', async () => {
      serve([{ state: 'done', policy: POLICY }]); // the citation map of the run: none
      renderRun();
      await screen.findByText('2.1 Only permanent employees may borrow.');

      expect(editor()?.textContent).toContain('# Policy 2.1: only permanent employees borrow');
      expect(screen.queryByRole('button', { name: /\[\[/ })).toBeNull();
      expect(screen.queryByRole('img', { name: /Invalid citation/ })).toBeNull();
    });

    it('previews the cited text when hovering a citation', async () => {
      serve([{ state: 'done', policy: CITED, verification: mapped(citation()) }]);
      renderRun();
      const link = await screen.findByRole('button', { name: /03_memo\.md:3-4/ });

      await userEvent.hover(link);
      expect(screen.getByRole('tooltip')).toHaveTextContent(`03_memo.md:3-4 "${MEMO_QUOTE}"`);

      await userEvent.unhover(link);
      expect(screen.queryByRole('tooltip')).toBeNull();
    });

    it('lists the rules with citation warnings and takes the reviewer to each in the policy', async () => {
      const policy = `${CITED}
# [[03_memo.md:40-41]] "Loans are free."
free if true
`;
      const verification = {
        check: null,
        citations: {
          rules: [
            { rule: 'needs_approval', head: 'needs_approval if input.value > 1500', line: 4, status: 'valid', citations: [citation()] },
            {
              rule: 'free',
              head: 'free if true',
              line: 7,
              status: 'invalid',
              citations: [citation({ cited_from: 40, cited_to: 41, status: 'invalid', reason: 'quote not found in 03_memo.md' })],
            },
            { rule: 'p', head: 'p := 1', line: 9, status: 'uncited', citations: [] },
          ],
        },
      };
      serve([{ state: 'done', policy, verification }]);
      renderRun();

      const list = await screen.findByRole('list', { name: 'Rules with citation warnings' });
      const items = Array.from(list.querySelectorAll('li'), (li) => li.textContent);
      expect(items).toEqual([expect.stringContaining('free if true')]);
      expect(items[0]).toContain('quote not found in 03_memo.md');

      await userEvent.click(screen.getByRole('button', { name: /free if true/ }));

      expect(document.querySelector('.cm-rule-focus')?.textContent).toBe('free if true');
    });

    it('lists the rules citing lines selected in a norm document and takes the reviewer to one in the policy', async () => {
      serve([{ state: 'done', policy: CITED, verification: mapped(citation()) }]);
      renderRun();
      await screen.findByText('2.1 Only permanent employees may borrow.');
      await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Norm document' }), '03_memo.md');
      const line = (await screen.findByText('need the approval of a manager.')).firstChild!;

      await userEvent.pointer([
        { keys: '[MouseLeft>]', target: line.parentElement!, node: line, offset: 0 },
        { target: line.parentElement!, node: line, offset: line.textContent!.length },
        { keys: '[/MouseLeft]' },
      ]);
      const list = screen.getByRole('region', { name: 'Rules citing line 4' });
      await userEvent.click(within(list).getByRole('button', { name: /needs_approval if input.value > 1500/ }));

      expect(document.querySelector('.cm-rule-focus')?.textContent).toBe('needs_approval if input.value > 1500');
    });
  });
});
