import { screen, waitFor } from '@testing-library/react';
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
    source: 'bundled',
    tasks: [
      { id: 't1_loan', title: 'Equipment loan check' },
      { id: 't2_return', title: 'Late return fee' },
    ],
  },
  { id: 'travel', title: 'Travel norms', organisation: '', source: 'uploaded', tasks: [{ id: 'flights', title: 'Flight class' }] },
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

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

/** A backend with PACKS and one earlier run; records what is posted. */
function serve() {
  const posted: { path: string; body: BodyInit | null | undefined }[] = [];
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const path = String(input);
    if (init?.method === 'POST') {
      posted.push({ path, body: init.body });
      if (path === '/api/runs') return json({ ...EARLIER, id: 'NEW', state: 'queued' });
      if (path === '/api/packs') return json({ id: 'mine', title: 'My norms', organisation: '', source: 'uploaded', tasks: [{ id: 'x', title: 'X task' }] });
    }
    if (path === '/api/packs') return json(PACKS);
    if (path === '/api/runs') return json([EARLIER]);
    return json({ detail: 'not found' }, 404);
  });
  return posted;
}

function OpenedRun() {
  return <p>run page {useParams().id}</p>;
}

function renderHome() {
  renderWithTheme(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/runs/:id" element={<OpenedRun />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('HomePage', () => {
  it('starts a run on the chosen task of the chosen norm pack and opens it', async () => {
    const posted = serve();
    renderHome();

    const pack = await screen.findByRole('combobox', { name: 'Norm pack' });
    await screen.findByRole('option', { name: /Travel norms/ }); // the select is there before the packs are
    await userEvent.selectOptions(pack, 'travel');
    expect(screen.getByRole('combobox', { name: 'Task' })).toHaveValue('flights');
    await userEvent.selectOptions(pack, 'harbour');
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Task' }), 't2_return');
    await userEvent.click(screen.getByRole('button', { name: /start run/i }));

    expect(await screen.findByText('run page NEW')).toBeInTheDocument();
    expect(posted).toHaveLength(1);
    expect(JSON.parse(String(posted[0].body))).toEqual({ pack: 'harbour', task: 't2_return' });
  });

  it('lists earlier runs with their state', async () => {
    serve();
    renderHome();

    const link = await screen.findByRole('link', { name: /Equipment loan check/ });
    expect(link).toHaveAttribute('href', '/runs/20261201-100000-abcd');
    expect(link).toHaveTextContent('Done');
  });

  it('uploads a norm pack folder and selects it', async () => {
    const posted = serve();
    renderHome();
    await screen.findByRole('option', { name: /Travel norms/ }); // the packs are listed before the upload

    const file = new File(['{"id": "mine"}'], 'pack.json', { type: 'application/json' });
    Object.defineProperty(file, 'webkitRelativePath', { value: 'mine/pack.json' });
    await userEvent.upload(screen.getByLabelText('Upload a norm pack folder'), file);

    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Norm pack' })).toHaveValue('mine'));
    expect(screen.getByRole('combobox', { name: 'Task' })).toHaveValue('x');
    const form = posted.find((p) => p.path === '/api/packs')!.body as FormData;
    expect((form.get('files') as File).name).toBe('mine/pack.json');
  });
});
