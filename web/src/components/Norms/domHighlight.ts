/**
 * Text matching and <mark> wrapping over rendered DOM text (the formatted Markdown view). Matching ignores
 * whitespace, case, diacritics and dash/quote variants, so text split across spans or reflowed lines still matches.
 */

export type HlKind = 'cite' | 'search';

const COMBINING = /[̀-ͯ]/g;
const WS = /[\s ​‌‍﻿]/;

function foldChar(c: string): string {
  if (WS.test(c)) return '';
  if (/[‐-―−]/.test(c)) return '-';
  if (/[“”„‟«»"]/.test(c)) return '"';
  if (/[‘’‚‛']/.test(c)) return "'";
  return c.normalize('NFD').replace(COMBINING, '').toLowerCase();
}

/** Folded form of a plain string (no whitespace, lowercase, no diacritics). */
export function foldText(s: string): string {
  let out = '';
  for (const c of s) out += foldChar(c);
  return out;
}

interface Hay {
  text: string;
  nodes: Text[];
  /** For each folded char: index into `nodes` and offset in that node. */
  nodeIdx: number[];
  offset: number[];
}

function buildHay(roots: Element[]): Hay {
  const hay: Hay = { text: '', nodes: [], nodeIdx: [], offset: [] };
  const parts: string[] = [];
  for (const root of roots) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => {
        const p = n.parentElement;
        if (!p || p.closest('style,script,.no-hl')) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    while (walker.nextNode()) {
      const node = walker.currentNode as Text;
      const s = node.data;
      const ni = hay.nodes.length;
      hay.nodes.push(node);
      for (let i = 0; i < s.length; i++) {
        const f = foldChar(s[i]);
        for (let k = 0; k < f.length; k++) {
          parts.push(f[k]);
          hay.nodeIdx.push(ni);
          hay.offset.push(i);
        }
      }
    }
  }
  hay.text = parts.join('');
  return hay;
}

interface Range_ {
  start: number; // folded index, inclusive
  end: number; // folded index, exclusive
}

/** Wrap folded ranges with <mark data-hl=kind>. Returns the marks per range (document order). */
function wrap(hay: Hay, ranges: Range_[], kind: HlKind, attr?: (rangeIdx: number) => string): HTMLElement[][] {
  type Seg = { node: number; s: number; e: number; r: number };
  const segs: Seg[] = [];
  ranges.forEach((r, ri) => {
    let cur: Seg | null = null;
    for (let i = r.start; i < r.end; i++) {
      const n = hay.nodeIdx[i];
      const o = hay.offset[i];
      if (cur && cur.node === n) cur.e = o + 1;
      else {
        if (cur) segs.push(cur);
        cur = { node: n, s: o, e: o + 1, r: ri };
      }
    }
    if (cur) segs.push(cur);
  });
  // Wrap from the end so earlier offsets in the same node stay valid.
  segs.sort((a, b) => b.node - a.node || b.s - a.s);
  const out: HTMLElement[][] = ranges.map(() => []);
  for (const sg of segs) {
    const node = hay.nodes[sg.node];
    if (!node.parentNode || sg.e > node.data.length) continue;
    const range = document.createRange();
    range.setStart(node, sg.s);
    range.setEnd(node, sg.e);
    const mark = document.createElement('mark');
    mark.setAttribute('data-hl', kind);
    if (attr) mark.setAttribute('data-m', attr(sg.r));
    try {
      range.surroundContents(mark);
      out[sg.r].unshift(mark);
    } catch {
      /* range crosses element boundary: skip */
    }
  }
  return out;
}

export function clearMarks(root: Element, kind: HlKind) {
  const marks = root.querySelectorAll<HTMLElement>(`mark[data-hl="${kind}"]`);
  const parents = new Set<Node>();
  marks.forEach((m) => {
    const p = m.parentNode;
    if (!p) return;
    while (m.firstChild) p.insertBefore(m.firstChild, m);
    p.removeChild(m);
    parents.add(p);
  });
  parents.forEach((p) => p.normalize());
}

/** Clean a citation quote (converted markdown) into searchable needles. */
export function quoteNeedles(quote: string): { full: string; chunks: string[] } {
  const cleanedLines = quote
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .split('\n')
    .map((l) => {
      let s = l.trim();
      if (/^[|:\-\s]+$/.test(s) && s.includes('-')) return ''; // table separator row
      s = s.replace(/^#{1,6}\s+/, '').replace(/^([-*+]|\d+[.)])\s+/, '');
      if (s.startsWith('|')) {
        const cells = s
          .replace(/^\||\|$/g, '')
          .split(/(?<!\\)\|/)
          .map((c) => c.trim())
          .filter((c, i, arr) => c && c !== arr[i - 1]);
        s = cells.join(' | ');
      }
      return s
        .replace(/\\([\\`*_{}[\]()#+\-.!|~<>])/g, '$1')
        .replace(/\*\*/g, '')
        .replace(/~~/g, '');
    });
  const text = cleanedLines.join('\n');
  const full = foldText(text.replace(/\|/g, ' '));
  const seen = new Set<string>();
  const chunks: string[] = [];
  text
    .split(/[\n|]|(?<=[.;:!?])\s+/)
    .map((c) => foldText(c))
    .forEach((c) => {
      if (c.length >= 20 && !seen.has(c)) {
        seen.add(c);
        chunks.push(c);
      }
    });
  if (!chunks.length && full.length >= 6) chunks.push(full);
  return { full, chunks };
}

export type LocateStatus = 'full' | 'partial' | 'none';

/** Mark the first occurrence of each needle. Returns the first mark in document order. */
export function markNeedles(roots: Element[], needles: string[], kind: HlKind = 'cite'): HTMLElement | null {
  if (!needles.length) return null;
  const hay = buildHay(roots);
  const ranges: Range_[] = [];
  for (const n of needles) {
    if (!n) continue;
    const at = hay.text.indexOf(n);
    if (at >= 0 && !ranges.some((r) => at < r.end && at + n.length > r.start)) {
      ranges.push({ start: at, end: at + n.length });
    }
  }
  if (!ranges.length) return null;
  ranges.sort((a, b) => a.start - b.start);
  const marks = wrap(hay, ranges, kind);
  return marks.flat()[0] ?? null;
}

/** Find a quote in the DOM: whole quote first, then sentence/cell chunks. */
export function markQuote(roots: Element[], quote: string): { status: LocateStatus; first: HTMLElement | null } {
  const { full, chunks } = quoteNeedles(quote);
  if (!full) return { status: 'none', first: null };
  const hay = buildHay(roots);
  if (hay.text.includes(full)) {
    return { status: 'full', first: markNeedles(roots, [full]) };
  }
  const found = chunks.filter((c) => hay.text.includes(c));
  if (!found.length) return { status: 'none', first: null };
  return { status: 'partial', first: markNeedles(roots, found) };
}

/** Mark all occurrences of a search term; marks get data-m = startIndex + i. Returns the count. */
export function markSearch(roots: Element[], term: string, startIndex = 0): number {
  const needle = foldText(term);
  if (needle.length < 2) return 0;
  const hay = buildHay(roots);
  const ranges: Range_[] = [];
  for (let at = hay.text.indexOf(needle); at >= 0; at = hay.text.indexOf(needle, at + needle.length)) {
    ranges.push({ start: at, end: at + needle.length });
  }
  wrap(hay, ranges, 'search', (i) => String(startIndex + i));
  return ranges.length;
}

/** Highlight the active search match; returns its first mark. */
export function setActiveSearch(root: Element, index: number): HTMLElement | null {
  root.querySelectorAll('mark[data-hl="search"].active').forEach((m) => m.classList.remove('active'));
  const marks = root.querySelectorAll<HTMLElement>(`mark[data-hl="search"][data-m="${index}"]`);
  marks.forEach((m) => m.classList.add('active'));
  return marks[0] ?? null;
}

export function scrollToCenter(container: HTMLElement, el: Element, behavior: ScrollBehavior = 'smooth') {
  const cr = container.getBoundingClientRect();
  const er = el.getBoundingClientRect();
  const offset = er.top - cr.top + container.scrollTop;
  const top = er.height > cr.height * 0.8 ? offset - 40 : offset - cr.height / 2 + er.height / 2;
  container.scrollTo({ top: Math.max(0, top), behavior });
}
