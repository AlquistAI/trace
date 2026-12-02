/**
 * A norm document (Markdown, numbered lines) with the cited lines highlighted: the exact text the citation
 * check runs against.
 */
import { useEffect, useMemo, useRef } from 'react';
import type { LineSelection } from './CitingRules';
import styled from 'styled-components';
import { dotField } from '../../styles/dotField';
import { clearMarks, markQuote, scrollToCenter } from './domHighlight';
import { hlStyles } from './hlStyles';
import { parseBlocks, renderBlocks } from './mdBlocks';
import { useDomSearch, type ViewerProps } from './viewerShared';

const Scroller = styled.div`
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 20px 40px;
  ${dotField}
`;

const Paper = styled.div`
  max-width: 900px;
  margin: 0 auto;
  padding: 18px 20px 24px 0;
  background: ${({ theme }) => theme.colors.white};
  border: ${({ theme }) => theme.borders.default};
  box-shadow: ${({ theme }) => theme.shadows.md};
  font-family: ${({ theme }) => theme.fonts.body};
  font-size: 14px;
  line-height: 1.55;
  color: ${({ theme }) => theme.colors.text};
  ${hlStyles}

  .md-block {
    display: flex;
    align-items: flex-start;
    margin-bottom: 8px;
  }
  .md-ln {
    flex: 0 0 44px;
    padding: 3px 10px 0 0;
    text-align: right;
    font-family: ${({ theme }) => theme.fonts.mono};
    font-size: 10px;
    line-height: 1.6;
    color: ${({ theme }) => theme.colors.gray};
    user-select: none;
  }
  .md-body {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .md-h {
    font-family: ${({ theme }) => theme.fonts.display};
    font-weight: 700;
    line-height: 1.3;
    margin-top: 6px;
  }
  .md-h1 {
    font-size: 18px;
  }
  .md-h2 {
    font-size: 16px;
  }
  .md-h3 {
    font-size: 15px;
  }
  .md-h4 {
    font-size: 14px;
  }
  .md-li {
    position: relative;
  }
  .md-marker {
    position: absolute;
    left: 0;
    width: 16px;
    color: ${({ theme }) => theme.colors.mutedText};
  }
  .md-li .md-marker {
    left: auto;
    margin-left: -18px;
  }
  .md-img {
    display: inline-block;
    padding: 0 6px;
    font-family: ${({ theme }) => theme.fonts.mono};
    font-size: 11px;
    color: ${({ theme }) => theme.colors.mutedText};
    border: 1px dashed ${({ theme }) => theme.colors.gray};
  }
  .md-table-wrap {
    overflow-x: auto;
  }
  table {
    border-collapse: collapse;
    border: ${({ theme }) => theme.borders.default};
    font-size: 12.5px;
    line-height: 1.4;
    min-width: 50%;
  }
  th,
  td {
    border: 1px solid ${({ theme }) => theme.colors.gray};
    padding: 3px 7px;
    text-align: left;
    vertical-align: top;
  }
  th {
    background: ${({ theme }) => theme.colors.lightGray};
    font-weight: 700;
  }
  .ln-focus {
    background: rgba(250, 204, 21, 0.28);
  }
  tr.ln-focus > td,
  tr.ln-focus > th {
    background: rgba(250, 204, 21, 0.28);
  }
`;

/** The source lines the current text selection inside `root` covers, or null without one. */
function selectedLines(root: HTMLElement): LineSelection | null {
  const sel = root.ownerDocument.getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
  const range = sel.getRangeAt(0);
  if (!root.contains(range.commonAncestorContainer)) return null;
  const lines = Array.from(root.querySelectorAll<HTMLElement>('[data-line]'))
    .filter((e) => {
      // Only lines the selection covers some of, not one it merely touches at its edge.
      const r = root.ownerDocument.createRange();
      r.selectNodeContents(e);
      // END_TO_START: the selection's start against the line's end; START_TO_END: its end against the line's start.
      return range.compareBoundaryPoints(Range.END_TO_START, r) < 0 && range.compareBoundaryPoints(Range.START_TO_END, r) > 0;
    })
    .map((e) => Number(e.dataset.line));
  return lines.length ? { from: Math.min(...lines), to: Math.max(...lines) } : null;
}

export default function TextView({
  lines,
  cite,
  query,
  activeIndex,
  onCount,
  onLocate,
  onSelectLines,
}: ViewerProps & { lines: string[]; onSelectLines?: (s: LineSelection | null) => void }) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  // Rendered once per file; highlights are applied to the DOM imperatively so React never re-renders it.
  const content = useMemo(() => renderBlocks(parseBlocks(lines)), [lines]);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    root.querySelectorAll('.ln-focus').forEach((e) => e.classList.remove('ln-focus'));
    clearMarks(root, 'cite');
    if (!cite) return;
    const all = Array.from(root.querySelectorAll<HTMLElement>('[data-line]'));
    const at = (e: HTMLElement) => Number(e.dataset.line);
    let els = all.filter((e) => at(e) >= cite.lineStart && at(e) <= cite.lineEnd);
    if (!els.length) {
      const next = all.find((e) => at(e) >= cite.lineStart);
      els = next ? [next] : [];
    }
    els.forEach((e) => e.classList.add('ln-focus'));
    const r = markQuote(els, cite.quote);
    onLocate({ status: r.status });
    const first = els[0];
    if (first && scrollRef.current) {
      const box = scrollRef.current;
      requestAnimationFrame(() => scrollToCenter(box, first));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cite?.nonce, cite?.lineStart, content]);

  useDomSearch(rootRef, scrollRef, true, query, activeIndex, onCount);

  const reportSelection = () => rootRef.current && onSelectLines?.(selectedLines(rootRef.current));

  return (
    <Scroller ref={scrollRef}>
      <Paper ref={rootRef} onMouseUp={reportSelection} onKeyUp={reportSelection}>
        {content}
      </Paper>
    </Scroller>
  );
}
