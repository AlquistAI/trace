import { css } from 'styled-components';

/** Highlight marks shared by all document viewers (see domHighlight.ts). */
export const hlStyles = css`
  mark[data-hl] {
    color: inherit;
    padding: 0;
  }
  mark[data-hl='cite'] {
    background: rgba(250, 204, 21, 0.6);
    box-shadow: 0 0 0 1px rgba(250, 204, 21, 0.6);
  }
  mark[data-hl='search'] {
    background: rgba(0, 168, 107, 0.22);
    outline: 1px solid ${({ theme }) => theme.colors.accent};
  }
  mark[data-hl='search'].active {
    background: ${({ theme }) => theme.colors.accent};
    color: #ffffff;
  }
`;
