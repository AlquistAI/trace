import { css } from 'styled-components';

/**
 * The dotted field behind the document view. Sets its own background colour so it can replace an opaque one;
 * the dots would otherwise be painted over by whatever sits beneath.
 */
export const dotField = css`
  background-color: ${({ theme }) => theme.colors.bg};
  background-image: radial-gradient(
    circle,
    ${({ theme }) => theme.colors.dot} 1.5px,
    transparent 1.5px
  );
  background-size: 60px 60px;
`;
