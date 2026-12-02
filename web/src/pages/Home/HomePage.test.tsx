import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { renderWithTheme } from '../../test/render';
import HomePage from './HomePage';

const PACKS = [
  {
    id: 'harbour',
    title: 'Equipment loan norms',
    organisation: 'Harbourlight',
    origin: 'bundled',
    tasks: [
      { id: 't1_loan', title: 'Equipment loan check' },
      { id: 't2_return', title: 'Late return fee' },
    ],
  },
  { id: 'travel', title: 'Travel norms', organisation: '', origin: 'uploaded', tasks: [{ id: 'flights', title: 'Flight class' }] },
];

const EARLIER = {
  id: '20261201-100000-abcd',
  name: 'Equipment loan check',
  created: '2026-12-01T10:00:00+01:00',
  state: 'done',
  state_since: '2026-12-01T10:00:05+01:00',
  error: null,
  warnings: [],
  pack: 'harbour',
  task: 't1_loan',
};

const RUNNING = { ...EARLIER, id: 'RUNNING', name: 'Late return fee', state: 'running', task: 't2_return' };

const detail = (run: object, more: object = {}) => ({
  ...run,
  documents: [],
  policy: null,
  version: null,
  verification: { check: null, citations: null, warnings: [], version: null },
  ...more,
});

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const MINE = { id: 'mine', title: 'My norms', organisation: '', origin: 'uploaded', tasks: [{ id: 'x', title: 'X task' }] };

/**
 * A backend with PACKS and the runs `runs`; GET /api/runs/{id} answers from `details` (by id); POST /api/packs answers
 * `upload` (default: the pack MINE); records what is posted.
 */
function serve({
  runs = [EARLIER] as object[],
  details = {} as Record<string, object | object[]>,
  upload = () => json(MINE),
}: { runs?: object[]; details?: Record<string, object | object[]>; upload?: () => Response } = {}) {
  const posted: { path: string; body: BodyInit | null | undefined }[] = [];
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const path = String(input);
    if (init?.method === 'POST') {
      posted.push({ path, body: init.body });
      if (path === '/api/runs') return json({ ...EARLIER, id: 'NEW', state: 'queued' });
      if (path === '/api/packs') return upload();
    }
    if (path === '/api/packs') return json(PACKS);
    if (path === '/api/runs') return json(runs);
    const id = path.match(/^\/api\/runs\/([^/]+)$/)?.[1];
    const found = id && details[id];
    // a list of answers is served one after another, the last one again and again
    if (Array.isArray(found)) return json(found.length > 1 ? found.shift() : found[0]);
    if (found) return json(found);
    return json({ detail: 'not found' }, 404);
  });
  return posted;
}

function OpenedRun() {
  return <p>run page {useParams().id}</p>;
}

function renderHome(at = '/') {
  renderWithTheme(
    <MemoryRouter initialEntries={[at]}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/runs/:id" element={<OpenedRun />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('HomePage', () => {
  it('starts a run on the chosen task of the chosen norm pack and shows its status', async () => {
    const posted = serve({ details: { NEW: detail({ ...EARLIER, id: 'NEW', name: 'Late return fee', state: 'queued' }) } });
    renderHome();

    const pack = await screen.findByRole('combobox', { name: 'Norm pack' });
    await screen.findByRole('option', { name: /Travel norms/ }); // the select is there before the packs are
    await userEvent.selectOptions(pack, 'travel');
    expect(screen.getByRole('combobox', { name: 'Task' })).toHaveValue('flights');
    await userEvent.selectOptions(pack, 'harbour');
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Task' }), 't2_return');
    await userEvent.click(screen.getByRole('button', { name: /start run/i }));

    const panel = await screen.findByRole('region', { name: 'Late return fee' });
    expect(within(panel).getByText('Queued')).toBeInTheDocument();
    expect(posted).toHaveLength(1);
    expect(JSON.parse(String(posted[0].body))).toEqual({ pack: 'harbour', task: 't2_return' });
  });

  it('shows the stage and turn of a running run', async () => {
    serve({
      runs: [RUNNING, EARLIER],
      details: { RUNNING: detail(RUNNING, { progress: { stage: 'generate', stages: ['load', 'retrieve', 'generate', 'verify'], turn: 2, max_turns: 3 } }) },
    });
    renderHome('/?r=RUNNING');

    const panel = await screen.findByRole('region', { name: 'Late return fee' });
    expect(await within(panel).findByText(/stage 3 of 4: generate/i)).toBeInTheDocument();
    expect(within(panel).getByText(/turn 2 of 3/i)).toBeInTheDocument();
    expect(within(panel).getByRole('progressbar')).toBeInTheDocument();
  });

  it('opens the run page when it watched the run finish', async () => {
    serve({ runs: [RUNNING], details: { RUNNING: [detail(RUNNING), detail({ ...RUNNING, state: 'done' })] } });
    renderHome('/?r=RUNNING');
    await screen.findByRole('region', { name: 'Late return fee' });
    // the next poll (POLL_MS) finds it done
    expect(await screen.findByText('run page RUNNING', {}, { timeout: 4000 })).toBeInTheDocument();
  });

  it('shows why a run failed', async () => {
    const failed = { ...EARLIER, id: 'FAILED', state: 'error', error: 'RuntimeError: no policy in the answer' };
    serve({ runs: [failed], details: { FAILED: detail(failed) } });
    renderHome('/?r=FAILED');

    const panel = await screen.findByRole('region', { name: 'Equipment loan check' });
    expect(await within(panel).findByText('RuntimeError: no policy in the answer')).toBeInTheDocument();
  });

  it('lists earlier runs with their state; a finished one links to its run page, a running one to its status', async () => {
    serve({ runs: [RUNNING, EARLIER], details: { RUNNING: detail(RUNNING) } });
    renderHome();

    const done = await screen.findByRole('link', { name: /Equipment loan check/ });
    expect(done).toHaveAttribute('href', '/runs/20261201-100000-abcd');
    expect(done).toHaveTextContent('Done');
    const running = screen.getByRole('link', { name: /Late return fee/ });
    expect(running).toHaveTextContent('Running');
    await userEvent.click(running);
    expect(await screen.findByRole('region', { name: 'Late return fee' })).toBeInTheDocument();
  });

  it('names each norm pack by its id (the folder name) as well as its title, and tells uploaded from bundled', async () => {
    serve();
    renderHome();
    expect(await screen.findByRole('option', { name: 'harbour · Equipment loan norms (bundled)' })).toHaveValue('harbour');
    expect(screen.getByRole('option', { name: 'travel · Travel norms (uploaded)' })).toHaveValue('travel');
  });

  it('uploads a norm pack folder, shows that it is uploading, then selects the pack and confirms it', async () => {
    const posted = serve();
    renderHome();
    await screen.findByRole('option', { name: /Travel norms/ }); // the packs are listed before the upload

    await chooseFolder(fileAt('mine/pack.json', '{"id": "mine"}'), fileAt('mine/docs/a.md'), fileAt('mine/docs/b.md'));
    expect(screen.getByText('mine/pack.json')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /upload norm pack/i }));

    // the upload answers at once, yet the uploading state stays long enough to be seen
    expect(await screen.findByText(/Uploading 3 files/)).toBeInTheDocument();
    const done = await screen.findByRole('status', {}, { timeout: 2000 });
    expect(done).toHaveTextContent('Uploaded My norms: 2 norm documents, 1 task');
    expect(screen.getByRole('combobox', { name: 'Norm pack' })).toHaveValue('mine');
    expect(screen.getByRole('combobox', { name: 'Task' })).toHaveValue('x');
    const form = posted.find((p) => p.path === '/api/packs')!.body as FormData;
    expect((form.getAll('files') as File[]).map((f) => f.name)).toEqual(['mine/docs/a.md', 'mine/docs/b.md', 'mine/pack.json']);

    await userEvent.click(within(done).getByRole('button', { name: /dismiss/i }));
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('shows in the drop zone why a folder is not a norm pack', async () => {
    serve({ upload: () => json({ detail: 'pack.json missing' }, 422) });
    renderHome();
    await screen.findByRole('option', { name: /Travel norms/ });

    await chooseFolder(fileAt('notes/readme.md'));
    await userEvent.click(screen.getByRole('button', { name: /upload norm pack/i }));

    const alert = await screen.findByRole('alert', {}, { timeout: 2000 });
    expect(alert).toHaveTextContent('This folder is not a norm pack: pack.json missing');
    expect(screen.getByRole('combobox', { name: 'Norm pack' })).toHaveValue('harbour');
  });

  it('says a norm pack is uploaded already and selects it', async () => {
    serve({ upload: () => json({ detail: "norm pack 'travel' exists already" }, 409) });
    renderHome();
    await screen.findByRole('option', { name: /Travel norms/ });

    await chooseFolder(fileAt('travel_copy/pack.json', '{"id": "travel", "title": "Travel norms"}'), fileAt('travel_copy/docs/a.md'));
    await userEvent.click(screen.getByRole('button', { name: /upload norm pack/i }));

    const note = await screen.findByRole('status', {}, { timeout: 2000 });
    expect(note).toHaveTextContent('Travel norms is uploaded already (travel); it is selected above.');
    expect(screen.getByRole('combobox', { name: 'Norm pack' })).toHaveValue('travel');
    expect(screen.getByRole('combobox', { name: 'Task' })).toHaveValue('flights');
  });
});

function fileAt(path: string, text = 'text') {
  const file = new File([text], path.split('/').pop()!);
  Object.defineProperty(file, 'webkitRelativePath', { value: path });
  return file;
}

async function chooseFolder(...files: File[]) {
  await userEvent.upload(screen.getByLabelText('Choose a norm pack folder'), files);
}
