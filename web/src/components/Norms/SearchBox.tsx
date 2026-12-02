import styled from 'styled-components';
import { ChevronDown, ChevronUp, Search, X } from 'lucide-react';

/** Document search (bottom toolbar): input + green button, "n / m" with stacked arrows. */

/** Height of every bottom bar (search and any other bottom toolbar), so their top lines meet across the two panes:
 *  the search field (36 + 2x2 border) plus the 12px paddings and the 2px top border. */
export const BOTTOM_BAR_HEIGHT = 66;

export const BottomBar = styled.div`
  box-sizing: border-box;
  min-height: ${BOTTOM_BAR_HEIGHT}px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  padding: 12px 16px;
  border-top: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.bg};
  flex-shrink: 0;
`;

const Group = styled.form`
  display: flex;
  align-items: center;
  flex: 0 1 50%;
  min-width: 160px;
  overflow: hidden;
  border: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  box-shadow: ${({ theme }) => theme.shadows.md};
`;

const Input = styled.input`
  flex: 1;
  min-width: 0;
  width: 0;
  border: none;
  outline: none;
  background: transparent;
  padding: 8px 14px;
  min-height: 36px;
  font-family: ${({ theme }) => theme.fonts.body};
  font-size: 14px;
  color: ${({ theme }) => theme.colors.text};
  text-overflow: ellipsis;

  &::placeholder {
    color: ${({ theme }) => theme.colors.gray};
  }
`;

const IconBtn = styled.button<{ $accent?: boolean }>`
  display: flex;
  align-items: center;
  justify-content: center;
  align-self: stretch;
  padding: 0 14px;
  border: none;
  border-left: ${({ theme }) => theme.borders.default};
  background: ${({ $accent, theme }) => ($accent ? theme.colors.accent : theme.colors.white)};
  color: ${({ $accent, theme }) => ($accent ? '#ffffff' : theme.colors.text)};
  flex-shrink: 0;

  &:hover {
    opacity: 0.9;
  }
`;

const Nav = styled.div`
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
`;

const Count = styled.span`
  font-family: ${({ theme }) => theme.fonts.mono};
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  color: ${({ theme }) => theme.colors.text};
`;

const Stack = styled.div`
  display: flex;
  flex-direction: column;
`;

const NavBtn = styled.button`
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1px;
  border: none;
  background: none;
  color: ${({ theme }) => theme.colors.text};

  &:hover:not(:disabled) {
    color: ${({ theme }) => theme.colors.accent};
  }
  &:disabled {
    color: ${({ theme }) => theme.colors.gray};
  }
`;

interface Props {
  query: string;
  onQuery: (q: string) => void;
  active: boolean; // query long enough to search
  index: number;
  count: number;
  onStep: (delta: number) => void;
}

export default function SearchBox({ query, onQuery, active, index, count, onStep }: Props) {
  return (
    <>
      <Group
        onSubmit={(e) => {
          e.preventDefault();
          onStep(1);
        }}
      >
        <Input
          value={query}
          placeholder="Search in document…"
          onChange={(e) => onQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && e.shiftKey) {
              e.preventDefault();
              onStep(-1);
            } else if (e.key === 'Escape') {
              onQuery('');
            }
          }}
        />
        {query && (
          <IconBtn type="button" title="Clear search" onClick={() => onQuery('')}>
            <X size={12} />
          </IconBtn>
        )}
        <IconBtn type="submit" $accent title="Search / next match (Enter)">
          <Search size={12} />
        </IconBtn>
      </Group>
      {active && (
        <Nav>
          <Count>{count ? `${index + 1} / ${count}` : '0 / 0'}</Count>
          <Stack>
            <NavBtn type="button" title="Previous (Shift+Enter)" disabled={!count} onClick={() => onStep(-1)}>
              <ChevronUp size={14} />
            </NavBtn>
            <NavBtn type="button" title="Next (Enter)" disabled={!count} onClick={() => onStep(1)}>
              <ChevronDown size={14} />
            </NavBtn>
          </Stack>
        </Nav>
      )}
    </>
  );
}
