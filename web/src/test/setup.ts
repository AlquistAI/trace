/**
 * Setup of every test file: jest-dom matchers (toBeInTheDocument ...), and a clean DOM and storage after
 * each test, so tests never see each other's rendering or remembered choices.
 */
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

afterEach(() => {
  cleanup();
  localStorage.clear();
});
