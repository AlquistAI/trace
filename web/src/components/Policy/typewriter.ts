/**
 * Types out an answer that arrives in chunks: each new chunk is revealed over about the time the last one took to
 * arrive (so the speed adapts to the server and the poll), in animation frames, with a blinking block caret at the
 * end and the end kept in view. A frame appends the new characters in one transaction; React is not involved.
 *
 * Give the text to head for with `typeTo`; if it no longer starts with what is shown (a new model turn), the
 * typewriter goes back to where the two part and types on from there.
 */
import { StateEffect, type Extension } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, WidgetType, type DecorationSet, type ViewUpdate } from '@codemirror/view';

/** The whole text to type towards. */
export const typeTo = StateEffect.define<string>();

/** Until a second chunk shows how often they come. */
const FIRST_INTERVAL_MS = 1000;
const MIN_INTERVAL_MS = 150;
const MAX_INTERVAL_MS = 3000;

class Caret extends WidgetType {
  eq() {
    return true;
  }
  toDOM() {
    const caret = document.createElement('span');
    caret.className = 'cm-typing-caret';
    caret.setAttribute('aria-hidden', 'true');
    return caret;
  }
}

const caretAt = (pos: number): DecorationSet => Decoration.set([Decoration.widget({ widget: new Caret(), side: 1 }).range(pos)]);

const commonPrefix = (a: string, b: string) => {
  let i = 0;
  while (i < a.length && i < b.length && a.charCodeAt(i) === b.charCodeAt(i)) i++;
  return i;
};

class Typewriter {
  decorations: DecorationSet;
  private target: string;
  private arrived = performance.now();
  private interval = FIRST_INTERVAL_MS;
  private rate = 0; // characters per millisecond
  private owed = 0; // fractional characters carried to the next frame
  private keep: number | null = null; // the shown text is kept only up to here (it parted from the target)
  private frame = 0;
  private last = 0;

  constructor(private readonly view: EditorView) {
    this.target = view.state.doc.toString();
    this.decorations = caretAt(view.state.doc.length);
  }

  update(u: ViewUpdate) {
    if (u.docChanged) this.decorations = caretAt(u.state.doc.length);
    for (const tr of u.transactions) for (const e of tr.effects) if (e.is(typeTo)) this.aim(e.value, u.state.doc.toString());
  }

  private aim(target: string, shown: string) {
    if (target === this.target) return;
    const now = performance.now();
    this.interval = Math.min(MAX_INTERVAL_MS, Math.max(MIN_INTERVAL_MS, (this.interval + (now - this.arrived)) / 2));
    this.arrived = now;
    this.target = target;
    const keep = commonPrefix(shown, target);
    this.keep = keep < shown.length ? keep : null;
    this.rate = (target.length - keep) / this.interval;
    if (!this.frame) {
      this.last = now;
      this.frame = requestAnimationFrame(this.tick);
    }
  }

  private tick = () => {
    this.frame = 0;
    const now = performance.now();
    const doc = this.view.state.doc;
    const from = this.keep ?? doc.length;
    this.owed += this.rate * (now - this.last);
    this.last = now;
    const count = Math.min(Math.floor(this.owed), this.target.length - from);
    if (count > 0 || this.keep !== null) {
      this.owed -= count;
      const end = from + count;
      this.view.dispatch({
        changes: { from, to: doc.length, insert: this.target.slice(from, end) },
        effects: EditorView.scrollIntoView(end, { y: 'end' }),
      });
      this.keep = null;
    }
    if (this.view.state.doc.length < this.target.length) this.frame = requestAnimationFrame(this.tick);
    else this.owed = 0;
  };

  destroy() {
    cancelAnimationFrame(this.frame);
  }
}

export function typewriter(): Extension {
  return ViewPlugin.fromClass(Typewriter, { decorations: (t) => t.decorations });
}
