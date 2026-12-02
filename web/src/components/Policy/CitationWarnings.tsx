/**
 * The rules whose citations could not be verified, so the reviewer can go through the doubtful ones first.
 * A click on a rule takes the reviewer to it in the policy. Nothing at all when every citation holds.
 */
import { useState } from 'react';
import styled from 'styled-components';
import { AlertTriangle, ChevronDown, ChevronRight } from 'lucide-react';
import type { CitationMap } from '../../api/types';

const Box = styled.div`
  flex-shrink: 0;
  max-height: 30%;
  overflow-y: auto;
  border-bottom: ${({ theme }) => theme.borders.default};
  background: #fef3c7;
  font-size: 13px;
`;

const Toggle = styled.button`
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 6px 12px;
  border: none;
  background: none;
  font: inherit;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
`;

const List = styled.ul`
  list-style: none;
  margin: 0;
  padding: 0 12px 8px;

  li + li {
    margin-top: 4px;
  }
  button {
    border: none;
    background: none;
    padding: 0;
    font-family: ${({ theme }) => theme.fonts.mono};
    font-size: 12px;
    font-weight: 700;
    text-decoration: underline;
    cursor: pointer;
  }
  span {
    display: block;
    color: ${({ theme }) => theme.colors.mutedText};
  }
`;

export default function CitationWarnings({ map, onReveal }: { map: CitationMap | null; onReveal: (line: number) => void }) {
  const [open, setOpen] = useState(true);
  const rules = (map?.rules ?? []).filter((r) => r.status === 'invalid');
  if (!rules.length) return null;
  const n = rules.length;
  return (
    <Box>
      <Toggle aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        <AlertTriangle size={14} />
        {n} {n === 1 ? 'rule' : 'rules'} with citation warnings
      </Toggle>
      {open && (
        <List aria-label="Rules with citation warnings">
          {rules.map((r) => (
            <li key={`${r.line}:${r.rule}`}>
              <button onClick={() => onReveal(r.line)}>
                line {r.line}: {r.head}
              </button>
              {r.citations
                .filter((c) => c.status === 'invalid')
                .map((c, i) => (
                  <span key={i}>
                    [[{c.document}:{c.cited_from}-{c.cited_to}]] {c.reason}
                  </span>
                ))}
            </li>
          ))}
        </List>
      )}
    </Box>
  );
}
