import styled from 'styled-components';

/** White surface with hard border and offset shadow. `$pad` = inner padding in px (default 20). */
const Card = styled.div<{ $pad?: number }>`
  background: ${({ theme }) => theme.colors.white};
  border: ${({ theme }) => theme.borders.default};
  box-shadow: ${({ theme }) => theme.shadows.md};
  padding: ${({ $pad = 20 }) => $pad}px;
`;

/** Small uppercase label used as a card / section title. */
export const CardLabel = styled.div`
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: ${({ theme }) => theme.colors.mutedText};
`;

export default Card;
