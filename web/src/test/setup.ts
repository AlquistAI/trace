/**
 * Setup of every test file: jest-dom matchers (toBeInTheDocument ...), and a clean DOM and storage after
 * each test, so tests never see each other's rendering or remembered choices. jsdom has no layout, so scrolling
 * an element is a no-op here, and a text range (which the editor measures in animation frames) has no boxes.
 */
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

Element.prototype.scrollTo ??= () => {};
Range.prototype.getClientRects ??= () => ({ length: 0, item: () => null, [Symbol.iterator]: [][Symbol.iterator] }) as unknown as DOMRectList;
Range.prototype.getBoundingClientRect ??= () => new DOMRect();

afterEach(() => {
  cleanup();
  localStorage.clear();
});
