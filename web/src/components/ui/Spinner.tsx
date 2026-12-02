import styled, { keyframes } from 'styled-components';

const spin = keyframes`to { transform: rotate(360deg); }`;

/** Square spinning block, fits the hard-edged look. */
const Spinner = styled.span<{ $size?: number }>`
  display: inline-block;
  flex-shrink: 0;
  width: ${({ $size = 18 }) => $size}px;
  height: ${({ $size = 18 }) => $size}px;
  border: 3px solid ${({ theme }) => theme.colors.lightGray};
  border-top-color: ${({ theme }) => theme.colors.accent};
  border-radius: 50%;
  animation: ${spin} 0.8s linear infinite;
`;

export default Spinner;
