/**
 * Progress of a running run: its stage and turn out of all, as a bar.
 */
import styled, { css, keyframes } from 'styled-components';

const slide = keyframes`to { background-position: 28px 0; }`;

const Track = styled.div`
  height: 18px;
  border: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  box-shadow: ${({ theme }) => theme.shadows.sm};
  overflow: hidden;
`;

const Fill = styled.div<{ $active: boolean }>`
  height: 100%;
  background: ${({ theme }) => theme.colors.accent};
  ${({ $active }) =>
    $active &&
    css`
      /* moving stripes: the run is alive even while the number does not change */
      background-image: linear-gradient(135deg, rgba(255, 255, 255, 0.28) 25%, transparent 25%, transparent 50%, rgba(255, 255, 255, 0.28) 50%, rgba(255, 255, 255, 0.28) 75%, transparent 75%);
      background-size: 28px 28px;
      animation: ${slide} 0.9s linear infinite;
      @media (prefers-reduced-motion: reduce) {
        animation: none;
      }
    `}
  border-right: ${({ theme }) => theme.borders.default};
  transition: width 0.4s ease;
`;

/** value in 0..1; active: the run is going (striped, moving, and never an empty track) */
export default function ProgressBar({ value, active = false }: { value: number; active?: boolean }) {
  const pct = Math.max(active ? 0.03 : 0, Math.min(1, value)) * 100;
  return (
    <Track role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
      <Fill $active={active} style={{ width: `${pct}%`, borderRightWidth: pct > 0 && pct < 100 ? 2 : 0 }} />
    </Track>
  );
}
