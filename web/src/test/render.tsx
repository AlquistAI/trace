/** render() of Testing Library inside the app's theme (styled-components needs it for every component). */
import type { ReactElement, ReactNode } from 'react';
import { render } from '@testing-library/react';
import { ThemeProvider } from 'styled-components';
import { lightTheme } from '../theme';

function Themed({ children }: { children: ReactNode }) {
  return <ThemeProvider theme={lightTheme}>{children}</ThemeProvider>;
}

/** As a wrapper, so rerender() keeps the theme too. */
export function renderWithTheme(ui: ReactElement) {
  return render(ui, { wrapper: Themed });
}
