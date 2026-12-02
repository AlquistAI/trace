/**
 * The reverse direction of a citation: the rules of the policy whose citations cover the lines the reviewer selected
 * in a norm document. A click on a rule takes the reviewer to it in the policy.
 */
import styled from 'styled-components';
import { Link2 } from 'lucide-react';
import type { CitationMap } from '../../api/types';

/** Lines of a norm document the reviewer selected (1-based, inclusive). */
export interface LineSelection {
  from: number;
  to: number;
}

const Box = styled.section`
  flex-shrink: 0;
  max-height: 30%;
  overflow-y: auto;
  padding: 6px 12px 8px;
  border-top: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  font-size: 13px;

  h2 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0 0 4px;
    font-size: 13px;
    font-weight: 700;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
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
  p {
    margin: 0;
    color: ${({ theme }) => theme.colors.mutedText};
  }
`;

/** The rules with a citation of `document` that overlaps the selected lines (invalid citations point nowhere). */
function citingRules(map: CitationMap, document: string, { from, to }: LineSelection) {
  return map.rules.filter((r) =>
    r.citations.some((c) => c.document === document && c.status !== 'invalid' && c.from <= to && from <= c.to),
  );
}

interface Props {
  map: CitationMap;
  document: string;
  selection: LineSelection;
  onRule: (line: number) => void;
}

export default function CitingRules({ map, document, selection, onRule }: Props) {
  const lines = selection.from === selection.to ? `line ${selection.from}` : `lines ${selection.from}-${selection.to}`;
  const rules = citingRules(map, document, selection);
  return (
    <Box aria-label={`Rules citing ${lines}`}>
      <h2>
        <Link2 size={14} /> Rules citing {lines}
      </h2>
      {rules.length ? (
        <ul>
          {rules.map((r) => (
            <li key={`${r.rule}:${r.line}`}>
              <button type="button" onClick={() => onRule(r.line)}>
                {r.head} (line {r.line})
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p>No rule of the policy cites {lines}.</p>
      )}
    </Box>
  );
}
