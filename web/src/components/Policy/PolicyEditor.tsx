/**
 * The policy of a run in a CodeMirror 6 editor with Rego highlighting, line numbers and undo history. Editable when
 * `onChange` is given (each edit reports the whole text); read only otherwise. A new `policy` from outside (a saved
 * version) replaces the text only when it differs, so saving keeps the cursor. Citation comments show as the plain
 * comments they are.
 */
import { useEffect, useRef } from 'react';
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
import styled from 'styled-components';
import { EditorState } from '@codemirror/state';
import { EditorView, keymap, lineNumbers } from '@codemirror/view';
import { syntaxHighlighting } from '@codemirror/language';
import { classHighlighter } from '@lezer/highlight';
import { rego } from './rego';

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
`;

export default function PolicyEditor({ policy, onChange }: { policy: string; onChange?: (text: string) => void }) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const changed = useRef(onChange);
  changed.current = onChange;
  const editable = onChange !== undefined;

  useEffect(() => {
    view.current = new EditorView({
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
          EditorView.updateListener.of((u) => u.docChanged && changed.current?.(u.state.doc.toString())),
        ],
      }),
    });
    return () => view.current?.destroy();
    // not on `policy`: the text follows it below without a new view
  }, [editable]);

  useEffect(() => {
    const v = view.current;
    if (v && v.state.doc.toString() !== policy) v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: policy } });
  }, [policy]);

  return <Host ref={host} aria-label="Policy" />;
}
