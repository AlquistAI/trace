/**
 * The policy of a run in a CodeMirror 6 editor with Rego highlighting, line numbers and undo history. Editable when
 * `onChange` is given (each edit reports the whole text); read only otherwise. A new `policy` from outside (a saved
 * version) replaces the text only when it differs, so saving keeps the cursor and the undo history.
 * Citations are clickable (see citations.ts); a click hands the cited lines to `onCite`.
 * With `streaming` (an answer the model is still writing), each new `policy` is typed out after what is shown, with a
 * caret at the end kept in view (see typewriter.ts); to a reviewer who asks for reduced motion it shows at once.
 *
 * The view is made and kept in step in layout effects, so the editor is in the DOM, with the current text and
 * citations, in the same commit as the rest of the page: never a frame (or a test assertion) without it.
 */
import { useLayoutEffect, useRef } from 'react';
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
import styled, { keyframes } from 'styled-components';
import { EditorState } from '@codemirror/state';
import { EditorView, keymap, lineNumbers } from '@codemirror/view';
import { syntaxHighlighting } from '@codemirror/language';
import { classHighlighter } from '@lezer/highlight';
import type { CitationMap, DocumentInfo } from '../../api/types';
import { citations, revealLine, updateCitations, type OpenedCitation } from './citations';
import { rego } from './rego';
import { typeTo, typewriter } from './typewriter';

const blink = keyframes`50% { opacity: 0; }`;

const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

const Host = styled.div`
  flex: 1;
  min-height: 0;
  display: flex;
  background: ${({ theme }) => theme.colors.white};

  .cm-editor {
    flex: 1;
    min-width: 0;
    font-size: 13px;
  }
  .cm-scroller {
    font-family: ${({ theme }) => theme.fonts.mono};
  }
  .cm-gutters {
    background: ${({ theme }) => theme.colors.lightGray};
    border-right: 1px solid ${({ theme }) => theme.colors.lightGray};
    color: ${({ theme }) => theme.colors.mutedText};
  }
  .tok-keyword {
    color: #7c3aed;
    font-weight: 600;
  }
  .tok-comment {
    color: #6b7280;
    font-style: italic;
  }
  .tok-string {
    color: #047857;
  }
  .tok-number,
  .tok-bool,
  .tok-null {
    color: #b45309;
  }
  .tok-operator {
    color: #be185d;
  }
  .cm-cite {
    cursor: pointer;
    text-decoration: underline dotted;
    text-underline-offset: 3px;
    background: rgba(250, 204, 21, 0.25);
    &:hover {
      background: rgba(250, 204, 21, 0.6);
    }
  }
  .cm-cite-repaired {
    text-decoration-color: ${({ theme }) => theme.colors.danger};
  }
  .cm-cite-warning {
    margin-left: 4px;
    color: ${({ theme }) => theme.colors.danger};
    font-style: normal;
    cursor: help;
  }
  .cm-typing-caret {
    display: inline-block;
    width: 0.6em;
    height: 1.15em;
    margin-left: 1px;
    vertical-align: text-bottom;
    background: ${({ theme }) => theme.colors.accent};
    animation: ${blink} 1s step-end infinite;
  }
  .cm-rule-focus {
    background: rgba(250, 204, 21, 0.28);
  }
  .cm-cite-preview {
    position: absolute;
    z-index: 10;
    max-width: 420px;
    padding: 6px 8px;
    border: ${({ theme }) => theme.borders.default};
    background: ${({ theme }) => theme.colors.white};
    box-shadow: ${({ theme }) => theme.shadows.sm};
    font-family: ${({ theme }) => theme.fonts.body};
    font-size: 12px;
    white-space: normal;
    pointer-events: none;
  }
`;

interface Props {
  policy: string;
  /** Makes the policy editable; called with the whole text after each edit. */
  onChange?: (text: string) => void;
  /** The citation map of the last verification and the norm documents, to check the citations against. */
  citationMap?: CitationMap | null;
  documents?: DocumentInfo[];
  onCite?: (c: OpenedCitation) => void;
  /** A policy line to take the reviewer to; a new `nonce` goes there again. */
  reveal?: { line: number; nonce: number } | null;
  /** The text is an answer the model is still writing: type each new part out and keep the end in view. */
  streaming?: boolean;
}

const NO_DOCUMENTS: DocumentInfo[] = [];

export default function PolicyEditor({ policy, onChange, citationMap = null, documents = NO_DOCUMENTS, onCite, reveal = null, streaming = false }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const onCiteRef = useRef(onCite);
  onCiteRef.current = onCite;
  const changed = useRef(onChange);
  changed.current = onChange;
  const editable = onChange !== undefined;
  const typing = streaming && !prefersReducedMotion();

  useLayoutEffect(() => {
    const editor = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: policy,
        extensions: [
          lineNumbers(),
          history(),
          keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]),
          rego,
          syntaxHighlighting(classHighlighter),
          EditorState.readOnly.of(!editable),
          EditorView.editable.of(editable),
          EditorView.lineWrapping,
          citations((c) => onCiteRef.current?.(c)),
          EditorView.updateListener.of((u) => u.docChanged && changed.current?.(u.state.doc.toString())),
          typing ? typewriter() : [],
        ],
      }),
    });
    view.current = editor;
    return () => {
      view.current = null;
      editor.destroy();
    };
    // not on `policy`: the text follows it below without a new view
  }, [editable, typing]);

  useLayoutEffect(() => {
    const v = view.current;
    if (!v || v.state.doc.toString() === policy) return;
    if (typing) return v.dispatch({ effects: typeTo.of(policy) });
    v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: policy } });
    if (streaming) v.scrollDOM.scrollTop = v.scrollDOM.scrollHeight;
  }, [policy, streaming, typing]);

  useLayoutEffect(() => {
    if (view.current) updateCitations(view.current, { map: citationMap, documents });
  }, [policy, citationMap, documents, editable]);

  useLayoutEffect(() => {
    if (view.current && reveal) revealLine(view.current, reveal.line);
  }, [reveal]);

  return <Host ref={host} aria-label="Policy" />;
}
