/**
 * Reviewing the policy of a finished run: edit it, save it as a new version, re-verify it, download it, and the
 * list of warnings. The backend is a fake that keeps the saved versions like the real one.
 */
import { act, fireEvent, screen, within } from '@testing-library/react';
import { EditorView } from '@codemirror/view';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { renderWithTheme } from '../../test/render';
import RunPage from './RunPage';

const POLICY = `package harbour.loan

default allow := false
`;

type Verification = {
  check: { passed: boolean; feedback: string | null } | null;
  citations: Record<string, unknown> | null;
  warnings: string[];
  version: number | null;
};

const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

/** A backend with one finished run R1: it stores saved versions and answers a re-verify with `verified`. */
function serve(verified: Verification = { check: { passed: true, feedback: null }, citations: { rules: [] }, warnings: [], version: 0 }) {
  const versions = [POLICY];
  let verification: Verification = { check: { passed: true, feedback: null }, citations: { rules: [] }, warnings: [], version: 1 };
  const run = () =>
    json({
      id: 'R1',
      name: 'Equipment loan check',
      created: '2026-12-01T10:00:00+01:00',
      state: 'done',
      state_since: '2026-12-01T10:00:00+01:00',
      error: null,
      warnings: [],
      pack: 'harbour',
      task: 't1_loan',
      documents: [{ name: '01_policy.md', lines: 1 }],
      policy: versions[versions.length - 1],
      version: versions.length,
      verification,
    });
  const calls: { path: string; method: string; body: unknown }[] = [];
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const path = String(input);
    const method = init?.method ?? 'GET';
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ path, method, body });
    if (path === '/api/runs/R1' && method === 'GET') return run();
    if (path === '/api/runs/R1/versions' && method === 'POST') {
      versions.push((body as { policy: string }).policy);
      return run();
    }
    if (path === '/api/runs/R1/verify' && method === 'POST') {
      verification = { ...verified, version: versions.length };
      return run();
    }
    if (path.startsWith('/api/runs/R1/documents/')) return new Response('2.1 Only permanent employees may borrow.\n');
    return new Response('{"detail": "not found"}', { status: 404 });
  });
  return calls;
}

function renderRun() {
  return renderWithTheme(
    <MemoryRouter initialEntries={['/runs/R1']}>
      <Routes>
        <Route path="/runs/:id" element={<RunPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

/** Type `text` at the end of the policy, as a user would. */
function typeAtEnd(text: string) {
  const view = EditorView.findFromDOM(document.querySelector('.cm-editor') as HTMLElement)!;
  act(() => view.dispatch({ changes: { from: view.state.doc.length, insert: text }, userEvent: 'input.type' }));
}

const editorText = () => EditorView.findFromDOM(document.querySelector('.cm-editor') as HTMLElement)!.state.doc.toString();

describe('RunPage review', () => {
  it('saves an edit as a new version that a reload of the page shows', async () => {
    const calls = serve();
    const { unmount } = renderRun();
    await screen.findByText('Version 1');
    const save = screen.getByRole('button', { name: 'Save' });
    expect(save).toBeDisabled(); // nothing to save yet

    typeAtEnd('\nallow if input.permanent\n');
    expect(screen.getByText('Unsaved changes')).toBeInTheDocument();
    fireEvent.click(save);

    expect(await screen.findByText('Version 2')).toBeInTheDocument();
    expect(screen.queryByText('Unsaved changes')).toBeNull();
    expect(calls.find((c) => c.method === 'POST')).toEqual({
      path: '/api/runs/R1/versions',
      method: 'POST',
      body: { policy: POLICY + '\nallow if input.permanent\n' },
    });

    unmount();
    renderRun();
    await screen.findByText('Version 2');
    expect(editorText()).toBe(POLICY + '\nallow if input.permanent\n');
  });

  it('re-verifies the saved version and lists the failing checks and the citation warnings', async () => {
    const reason = 'quote not found in the cited lines';
    const invalid = { document: '01_policy.md', from: 1, to: 1, cited_from: 1, cited_to: 1, quote: 'Free on weekends.', status: 'invalid', reason };
    serve({
      check: { passed: false, feedback: '- Example 2: allow: got true, expected false' },
      citations: { rules: [{ rule: 'free_weekend', head: 'free_weekend if input.weekend', line: 7, status: 'invalid', citations: [invalid] }] },
      warnings: [`line 7 free_weekend if input.weekend: [[01_policy.md:1-1]] ${reason}`],
      version: 0,
    });
    renderRun();
    await screen.findByText('Version 1');

    typeAtEnd('\n# edited\n');
    expect(screen.getByRole('button', { name: 'Re-verify' })).toBeDisabled(); // re-verify checks the saved version
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('Version 2 is not verified yet.')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Re-verify' }));

    const results = await screen.findByRole('region', { name: 'Verification' });
    await within(results).findByText('Checks fail');
    expect(within(results).getByText('Verification of version 2', { exact: false })).toBeInTheDocument();
    expect(within(results).getByText('- Example 2: allow: got true, expected false')).toBeInTheDocument();
    const warnings = screen.getByRole('list', { name: 'Rules with citation warnings' });
    expect(within(warnings).getByRole('listitem')).toHaveTextContent(`line 7: free_weekend if input.weekend[[01_policy.md:1-1]] ${reason}`);
    expect(screen.queryByText('Version 2 is not verified yet.')).toBeNull();
  });

  it('downloads the saved policy as a file', async () => {
    serve();
    renderRun();
    const link = await screen.findByRole('link', { name: 'Download' });
    expect(link).toHaveAttribute('href', '/api/runs/R1/policy.rego');
    expect(link).toHaveAttribute('download');
  });
});
