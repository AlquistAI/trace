/**
 * Citations in the policy editor: each `[[<document>:<from>-<to>]]` in a comment becomes a clickable element that
 * opens the cited lines; hovering it previews the cited text. Citations the citation map marks invalid (or that point
 * outside the norm documents) stay plain text with a warning marker.
 *
 * The citations are read from the editor text, so they follow edits; their status comes from the citation map of
 * the last verification, matched by document and cited lines.
 */
import { RangeSetBuilder, StateEffect, StateField, type Extension } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, WidgetType, type DecorationSet } from '@codemirror/view';
import type { CitationMap, DocumentInfo } from '../../api/types';

/** A citation the reviewer opened: the lines to highlight in a norm document and the quote to mark in them. */
export interface OpenedCitation {
  document: string;
  lineStart: number;
  lineEnd: number;
  quote: string;
}

/** What the editor knows to check its citations against. */
export interface CitationContext {
  map: CitationMap | null;
  documents: DocumentInfo[];
}

interface Found {
  /** Character range of `[[…]]` in the editor text. */
  start: number;
  end: number;
  label: string;
  /** Where to open it; null for an invalid citation. */
  target: OpenedCitation | null;
  /** Why it is invalid or how it was repaired; '' for a valid one. */
  warning: string;
}

const CITATION = /\[\[([^\]:]+):(\d+)-(\d+)\]\][ \t]*(?:"([^"\n]*)"?)?/g;
const PREVIEW = 160;

/** The citations of a policy text, each checked against the citation map (or, without an entry there, the documents). */
export function findCitations(text: string, { map, documents }: CitationContext): Found[] {
  // The map's citations by document and cited lines, consumed in order (the same citation may appear twice).
  const checked = new Map<string, NonNullable<CitationMap>['rules'][number]['citations']>();
  for (const rule of map?.rules ?? [])
    for (const c of rule.citations) {
      const key = `${c.document}:${c.cited_from}-${c.cited_to}`;
      checked.set(key, [...(checked.get(key) ?? []), c]);
    }
  const lengths = new Map(documents.map((d) => [d.name, d.lines]));

  const out: Found[] = [];
  let offset = 0;
  for (const line of text.split('\n')) {
    const hash = line.indexOf('#');
    if (hash >= 0 && /^\s*$/.test(line.slice(0, hash))) {
      const comment = line.slice(hash);
      const covered: [number, number][] = [];
      for (const m of comment.matchAll(CITATION)) {
        const [token] = m[0].match(/^\[\[[^\]]*\]\]/)!;
        const start = offset + hash + m.index!;
        covered.push([m.index!, m.index! + token.length]);
        const document = m[1].trim();
        const from = Number(m[2]);
        const to = Number(m[3]);
        const entry = checked.get(`${document}:${from}-${to}`)?.shift();
        const found: Found = { start, end: start + token.length, label: token, target: null, warning: '' };
        if (entry) {
          if (entry.status !== 'invalid')
            found.target = { document, lineStart: entry.from, lineEnd: entry.to, quote: entry.quote };
          found.warning = entry.reason;
        } else {
          const lines = lengths.get(document);
          if (lines === undefined) found.warning = `no norm document ${document}`;
          else if (!(from >= 1 && from <= to && to <= lines)) found.warning = `lines ${from}-${to} are outside ${document} (${lines} lines)`;
          else found.target = { document, lineStart: from, lineEnd: to, quote: m[4] ?? '' };
        }
        out.push(found);
      }
      for (const m of comment.matchAll(/\[\[/g))
        if (!covered.some(([a, b]) => a <= m.index! && m.index! < b)) {
          const start = offset + hash + m.index!;
          const label = comment.slice(m.index!).split(/\s/, 1)[0];
          out.push({ start, end: start + label.length, label, target: null, warning: 'malformed citation' });
        }
    }
    offset += line.length + 1;
  }
  return out;
}

const setContext = StateEffect.define<CitationContext>();

class WarningMarker extends WidgetType {
  constructor(readonly reason: string) {
    super();
  }
  eq(other: WarningMarker) {
    return other.reason === this.reason;
  }
  toDOM() {
    const el = document.createElement('span');
    el.className = 'cm-cite-warning';
    el.textContent = '⚠';
    el.title = this.reason;
    el.setAttribute('role', 'img');
    el.setAttribute('aria-label', `Invalid citation: ${this.reason}`);
    return el;
  }
}

interface CitationState {
  context: CitationContext;
  found: Found[];
  decorations: DecorationSet;
}

function build(text: string, context: CitationContext): CitationState {
  const found = findCitations(text, context);
  const builder = new RangeSetBuilder<Decoration>();
  found.forEach((f, i) => {
    if (f.target) {
      const lines = f.target.lineStart === f.target.lineEnd ? `line ${f.target.lineStart}` : `lines ${f.target.lineStart}-${f.target.lineEnd}`;
      builder.add(
        f.start,
        f.end,
        Decoration.mark({
          class: f.warning ? 'cm-cite cm-cite-repaired' : 'cm-cite',
          attributes: { role: 'button', 'data-cite': String(i), 'aria-label': `${f.label}: open ${f.target.document} ${lines}` },
        }),
      );
    } else builder.add(f.end, f.end, Decoration.widget({ widget: new WarningMarker(f.warning), side: 1 }));
  });
  return { context, found, decorations: builder.finish() };
}

const citationState = StateField.define<CitationState>({
  create: (state) => build(state.doc.toString(), { map: null, documents: [] }),
  update(value, tr) {
    const context = tr.effects.reduce<CitationContext | null>((c, e) => (e.is(setContext) ? e.value : c), null);
    if (!context && !tr.docChanged) return value;
    return build(tr.state.doc.toString(), context ?? value.context);
  },
  provide: (field) => EditorView.decorations.from(field, (v) => v.decorations),
});

/** Give the editor the citation map and the norm documents to check its citations against. */
export function updateCitations(view: EditorView, context: CitationContext) {
  view.dispatch({ effects: setContext.of(context) });
}

function citationAt(view: EditorView, target: EventTarget | null): Found | null {
  const el = target instanceof Element ? target.closest<HTMLElement>('[data-cite]') : null;
  return el ? (view.state.field(citationState).found[Number(el.dataset.cite)] ?? null) : null;
}

function previewText(f: Found): string {
  const t = f.target!;
  const quote = t.quote.length > PREVIEW ? `${t.quote.slice(0, PREVIEW)}…` : t.quote;
  const where = t.lineStart === t.lineEnd ? `${t.lineStart}` : `${t.lineStart}-${t.lineEnd}`;
  return `${t.document}:${where}${quote ? ` "${quote}"` : ''}${f.warning ? ` (${f.warning})` : ''}`;
}

/** Hover preview of a citation: a tooltip under it, owned by the editor's DOM. */
const preview = ViewPlugin.fromClass(
  class {
    tip: HTMLElement | null = null;
    constructor(readonly view: EditorView) {}
    show(f: Found, anchor: HTMLElement) {
      this.hide();
      const tip = document.createElement('div');
      tip.className = 'cm-cite-preview';
      tip.setAttribute('role', 'tooltip');
      tip.textContent = previewText(f);
      const box = this.view.dom.getBoundingClientRect();
      const at = anchor.getBoundingClientRect();
      tip.style.left = `${Math.max(0, at.left - box.left)}px`;
      tip.style.top = `${at.bottom - box.top + 4}px`;
      this.view.dom.appendChild(tip);
      this.tip = tip;
    }
    hide() {
      this.tip?.remove();
      this.tip = null;
    }
    destroy() {
      this.hide();
    }
  },
  {
    eventHandlers: {
      mouseover(e) {
        const f = citationAt(this.view, e.target);
        if (f?.target) this.show(f, (e.target as Element).closest<HTMLElement>('[data-cite]')!);
      },
      mouseout(e) {
        if (citationAt(this.view, e.target) && !citationAt(this.view, e.relatedTarget)) this.hide();
      },
    },
  },
);

const focusLine = StateEffect.define<number>();

/** The rule line the reviewer was taken to (from the list of rules with warnings), marked until the next one. */
const focusedRule = StateField.define<DecorationSet>({
  create: () => Decoration.none,
  update(value, tr) {
    for (const e of tr.effects)
      if (e.is(focusLine)) return Decoration.set([Decoration.line({ class: 'cm-rule-focus' }).range(tr.state.doc.line(e.value).from)]);
    return value.map(tr.changes);
  },
  provide: (field) => EditorView.decorations.from(field),
});

/** Take the reviewer to a line of the policy (1-based): scroll to it, put the cursor there and mark it. */
export function revealLine(view: EditorView, line: number) {
  if (line < 1 || line > view.state.doc.lines) return;
  const at = view.state.doc.line(line).from;
  view.dispatch({ selection: { anchor: at }, effects: [focusLine.of(line), EditorView.scrollIntoView(at, { y: 'center' })] });
}

/** The citation widgets; `onOpen` gets the citation a click opens. */
export function citations(onOpen: (c: OpenedCitation) => void): Extension {
  return [
    citationState,
    focusedRule,
    preview,
    EditorView.domEventHandlers({
      click(e, view) {
        const f = citationAt(view, e.target);
        if (!f?.target) return false;
        onOpen(f.target);
        return true;
      },
    }),
  ];
}
