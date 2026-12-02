/**
 * Small uppercase label in one of the theme tones (the state of a run).
 */
import styled, { type DefaultTheme } from 'styled-components';

export type BadgeTone = 'neutral' | 'accent' | 'warning' | 'danger' | 'dark';

const bg = (tone: BadgeTone, theme: DefaultTheme) =>
  ({
    neutral: theme.colors.lightGray,
    accent: theme.colors.accent,
    warning: theme.colors.yellow,
    danger: theme.colors.danger,
    dark: theme.sidebar.bg,
  })[tone];

const fg = (tone: BadgeTone, theme: DefaultTheme) =>
  tone === 'neutral' || tone === 'warning' ? theme.colors.text : '#ffffff';

/** Square status tag: <Badge tone="accent">Done</Badge> */
const Badge = styled.span.withConfig({ shouldForwardProp: (prop) => prop !== 'tone' })<{ tone?: BadgeTone }>`
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  line-height: 1.5;
  white-space: nowrap;
  border: ${({ theme }) => theme.borders.default};
  background: ${({ tone = 'neutral', theme }) => bg(tone, theme)};
  color: ${({ tone = 'neutral', theme }) => fg(tone, theme)};
`;

export default Badge;
