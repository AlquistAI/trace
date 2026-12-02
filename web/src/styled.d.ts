/**
 * Types the `theme` of styled-components as the app theme (theme.ts), so theme.colors.* is checked.
 */
import 'styled-components';
import type { AppTheme } from './theme';

declare module 'styled-components' {
  // eslint-disable-next-line @typescript-eslint/no-empty-object-type
  export interface DefaultTheme extends AppTheme {}
}
