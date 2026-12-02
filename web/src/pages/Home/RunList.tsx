/**
 * The runs, newest first, with their state; a finished run links to its run page, any other to its status above.
 */
import { Link } from 'react-router-dom';
import styled from 'styled-components';
import { ChevronRight, ScrollText } from 'lucide-react';
import type { Run } from '../../api/types';
import Badge from '../../components/ui/Badge';
import { STATE_LABEL, STATE_TONE } from '../state';
import { STATE_ACTION, STATE_HINT, formatDate } from './stage';

interface Props {
  runs: Run[];
  selectedId: string | null;
  /** A click on a run whose status shows on the page (not a finished one). */
  onSelect: () => void;
}

const List = styled.ul`
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 10px;
`;

const Item = styled(Link)<{ $selected: boolean }>`
  width: 100%;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 14px;
  color: ${({ theme }) => theme.colors.text};
  background: ${({ $selected, theme }) => ($selected ? '#e6f6ef' : theme.colors.white)};
  border: ${({ theme }) => theme.borders.default};
  border-left: 6px solid ${({ $selected, theme }) => ($selected ? theme.colors.accent : theme.colors.border)};
  box-shadow: ${({ theme }) => theme.shadows.sm};
  transition: transform 0.1s, box-shadow 0.1s;

  &:hover {
    transform: translate(-1px, -1px);
    box-shadow: ${({ theme }) => theme.shadows.md};
  }
  &:active {
    transform: translate(2px, 2px);
    box-shadow: none;
  }
`;

const Name = styled.div`
  font-weight: 600;
  font-size: 15px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
`;

const Action = styled.span`
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  min-width: 128px;
  justify-content: flex-end;
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
`;

const Here = styled.span`
  flex-shrink: 0;
  min-width: 128px;
  text-align: right;
  font-size: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const When = styled.div`
  font-size: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
  margin-top: 2px;
`;

export default function RunList({ runs, selectedId, onSelect }: Props) {
  return (
    <List>
      {runs.map((r) => {
        const done = r.state === 'done';
        return (
          <li key={r.id}>
            <Item
              to={done ? `/runs/${r.id}` : `/?r=${encodeURIComponent(r.id)}`}
              $selected={r.id === selectedId}
              onClick={done ? undefined : onSelect}
              title={STATE_HINT[r.state]}
            >
              <ScrollText size={20} style={{ flexShrink: 0 }} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <Name title={r.name}>{r.name}</Name>
                <When>
                  <time dateTime={r.created}>{formatDate(r.created)}</time> · {STATE_HINT[r.state]}
                </When>
              </div>
              <Badge tone={STATE_TONE[r.state]}>{STATE_LABEL[r.state]}</Badge>
              {r.id === selectedId ? (
                <Here>shown above</Here>
              ) : (
                <Action>
                  {STATE_ACTION[r.state]} <ChevronRight size={16} />
                </Action>
              )}
            </Item>
          </li>
        );
      })}
    </List>
  );
}
