/**
 * The app inside the theme. Routes: "/" runs (upload norm documents, start a run, earlier runs),
 * "/runs/:id" one run with its norm documents.
 */
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from 'styled-components';
import { lightTheme } from './theme';
import GlobalStyles from './globalStyles';
import AppShell from './components/Layout/AppShell';
import HomePage from './pages/Home/HomePage';
import RunPage from './pages/Run/RunPage';

export default function App() {
  return (
    <ThemeProvider theme={lightTheme}>
      <GlobalStyles />
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/runs/:id" element={<RunPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
    </ThemeProvider>
  );
}
