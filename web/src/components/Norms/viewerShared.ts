/**
 * What document viewers share: their props and search over a DOM tree.
 */
import { useEffect, type RefObject } from 'react';
import { clearMarks, markSearch, scrollToCenter, setActiveSearch, type LocateStatus } from './domHighlight';

export interface CiteRequest {
  quote: string;
  lineStart: number;
  lineEnd: number;
  /** A new value re-runs the highlight even for the same lines (a second click on the same citation). */
  nonce: number;
}

export interface LocateResult {
  status: LocateStatus;
}

export interface ViewerProps {
  /** Citation to highlight in this document (null = none). */
  cite: CiteRequest | null;
  query: string;
  activeIndex: number;
  onCount: (n: number) => void;
  onLocate: (r: LocateResult) => void;
}

/** Search over a plain DOM root: marks, count, active match scroll. */
export function useDomSearch(
  rootRef: RefObject<HTMLElement>,
  scrollRef: RefObject<HTMLElement>,
  ready: boolean,
  query: string,
  activeIndex: number,
  onCount: (n: number) => void,
) {
  useEffect(() => {
    const root = rootRef.current;
    if (!ready || !root) return;
    clearMarks(root, 'search');
    onCount(query.trim().length >= 2 ? markSearch([root], query) : 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, query]);

  useEffect(() => {
    const root = rootRef.current;
    if (!ready || !root || query.trim().length < 2) return;
    const el = setActiveSearch(root, activeIndex);
    if (el && scrollRef.current) scrollToCenter(scrollRef.current, el);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, query, activeIndex]);
}
