import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { renderWithTheme } from '../../test/render';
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
});
