/**
 * Setup of every test file: jest-dom matchers (toBeInTheDocument ...), and a clean DOM and storage after
 * each test, so tests never see each other's rendering or remembered choices. jsdom has no layout, so scrolling
 * an element is a no-op here.
 */
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

Element.prototype.scrollTo ??= () => {};

afterEach(() => {
  cleanup();
  localStorage.clear();
});
