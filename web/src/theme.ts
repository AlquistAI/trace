/** The Alquist look: hard borders, offset shadows, a dark green band on top. */
const fonts = {
  heading: "'Kode Mono', monospace",
  body: "'Inter', sans-serif",
  mono: "'Kode Mono', monospace",
  /** Buttons and labels on the brand surfaces. */
  display: "'Space Grotesk', sans-serif",
} as const;

/** The dark green band on top; the same in every theme. */
const sidebar = {
  bg: '#00361f',
  text: '#ffffff',
  muted: 'rgba(255, 255, 255, 0.82)',
  hover: 'rgba(255, 255, 255, 0.06)',
  divider: 'rgba(255, 255, 255, 0.2)',
  bandHeight: '58px',
} as const;

export const lightTheme = {
  colors: {
    bg: '#fcf9f8',
    text: '#1b1b1c',
    accent: '#00a86b',
    border: '#1b1b1c',
    white: '#ffffff',
    gray: '#94a3b8',
    mutedText: '#475569',
    lightGray: '#f1f5f9',
    danger: '#dc2626',
    yellow: '#facc15',
    /** Dot of the field behind the document view. */
    dot: '#c5c0bd',
  },
  fonts,
  sidebar,
  shadows: {
    sm: '2px 2px 0 0 #1b1b1c',
    md: '4px 4px 0 0 #1b1b1c',
    lg: '6px 6px 0 0 #1b1b1c',
  },
  borders: {
    default: '2px solid #1b1b1c',
  },
} as const;

export type AppTheme = typeof lightTheme;
export default lightTheme;
