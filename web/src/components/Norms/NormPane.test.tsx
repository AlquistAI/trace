import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { renderWithTheme } from '../../test/render';
import type { CitationMap } from '../../api/types';
import NormPane from './NormPane';

const DOCUMENTS: Record<string, string> = {
  'glossary.md': '# Glossary\n\nManager: a person with direct reports.\n',
  'travel.md': '# Travel policy\n\nEconomy class is required\nfor flights under 6 hours.\n',
};

function serve() {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const name = decodeURIComponent(String(input).split('/').pop()!);
    return name in DOCUMENTS ? new Response(DOCUMENTS[name]) : new Response('', { status: 404 });
  });
}

const docs = [
  { name: 'glossary.md', lines: 3 },
  { name: 'travel.md', lines: 4 },
];

/** The line number shown next to the rendered text of a line. */
const numberOf = (text: string) => screen.getByText(text).closest('.md-block')?.querySelector('.md-ln')?.textContent;

describe('NormPane', () => {
  it('shows the first norm document with its 1-based line numbers', async () => {
    serve();
    renderWithTheme(<NormPane runId="R1" documents={docs} />);

    expect(await screen.findByText('Manager: a person with direct reports.')).toBeInTheDocument();
    expect(numberOf('Glossary')).toBe('1');
    expect(numberOf('Manager: a person with direct reports.')).toBe('3');
  });

  it('switches to another document of the run', async () => {
    serve();
    renderWithTheme(<NormPane runId="R1" documents={docs} />);
    await screen.findByText('Glossary');

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Norm document' }), 'travel.md');

    expect(await screen.findByText('Travel policy')).toBeInTheDocument();
    expect(screen.getByText('for flights under 6 hours.').dataset.line).toBe('4');
  });

  it('says why a document could not be loaded', async () => {
    serve();
    renderWithTheme(<NormPane runId="R1" documents={[{ name: 'gone.md', lines: 1 }]} />);
    await waitFor(() => expect(screen.getByText(/could not be loaded/)).toBeInTheDocument());
  });

  it('says when the run has no documents', () => {
    renderWithTheme(<NormPane runId="R1" documents={[]} />);
    expect(screen.getByText('This run has no norm documents.')).toBeInTheDocument();
  });

  describe('which rules cite the selected lines', () => {
    const cited = (document: string, from: number, to: number, status: 'valid' | 'repaired' | 'invalid' = 'valid') => ({
      document,
      from,
      to,
      cited_from: from,
      cited_to: to,
      quote: '',
      status,
      reason: '',
    });
    const MAP: CitationMap = {
      rules: [
        { rule: 'allow', head: 'allow if', line: 7, status: 'valid', citations: [cited('travel.md', 3, 4)] },
        { rule: 'deny', head: 'deny contains msg if', line: 12, status: 'valid', citations: [cited('travel.md', 4, 4), cited('glossary.md', 3, 3)] },
        { rule: 'manager', head: 'manager if', line: 20, status: 'valid', citations: [cited('glossary.md', 3, 3)] },
        { rule: 'broken', head: 'broken if', line: 25, status: 'invalid', citations: [cited('travel.md', 3, 3, 'invalid')] },
      ],
    };

    /** Drag-select from the start of one rendered line to the end of another, as a reviewer would with the mouse. */
    async function select(fromText: string, toText: string) {
      const from = screen.getByText(fromText).firstChild!;
      const to = screen.getByText(toText).firstChild!;
      await userEvent.pointer([
        { keys: '[MouseLeft>]', target: from.parentElement!, node: from, offset: 0 },
        { target: to.parentElement!, node: to, offset: to.textContent!.length },
        { keys: '[/MouseLeft]' },
      ]);
    }

    async function openTravel(onRule = vi.fn()) {
      serve();
      renderWithTheme(<NormPane runId="R1" documents={docs} citationMap={MAP} onRule={onRule} />);
      await screen.findByText('Glossary');
      await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Norm document' }), 'travel.md');
      await screen.findByText('Travel policy');
      return onRule;
    }

    it('lists the rules that cite the selected lines and takes the reviewer to one', async () => {
      const onRule = await openTravel();

      await select('for flights under 6 hours.', 'for flights under 6 hours.');

      const list = screen.getByRole('region', { name: 'Rules citing line 4' });
      const rules = within(list).getAllByRole('button').map((b) => b.textContent);
      expect(rules).toEqual(['allow if (line 7)', 'deny contains msg if (line 12)']);

      await userEvent.click(within(list).getByRole('button', { name: /deny contains msg if/ }));
      expect(onRule).toHaveBeenCalledWith(12);
    });

    it('lists every rule citing any of several selected lines, without the invalid citations', async () => {
      await openTravel();

      await select('Economy class is required', 'for flights under 6 hours.');

      const list = screen.getByRole('region', { name: 'Rules citing lines 3-4' });
      expect(within(list).getAllByRole('button').map((b) => b.textContent)).toEqual(['allow if (line 7)', 'deny contains msg if (line 12)']);
    });

    it('says when no rule cites the selected lines', async () => {
      await openTravel();

      await select('Travel policy', 'Travel policy');

      expect(screen.getByRole('region', { name: 'Rules citing line 1' })).toHaveTextContent('No rule of the policy cites line 1.');
    });
  });
});
