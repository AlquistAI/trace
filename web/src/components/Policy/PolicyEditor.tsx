/**
 * The policy of a run in a CodeMirror 6 editor with Rego highlighting and line numbers. Read only for now;
 * citation comments show as the plain comments they are.
 */
import { useEffect, useRef } from 'react';
import styled from 'styled-components';
import { EditorState } from '@codemirror/state';
import { EditorView, lineNumbers } from '@codemirror/view';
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

export default function PolicyEditor({ policy }: { policy: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const view = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: policy,
        extensions: [lineNumbers(), rego, syntaxHighlighting(classHighlighter), EditorState.readOnly.of(true), EditorView.lineWrapping],
      }),
    });
    return () => view.destroy();
  }, [policy]);

  return <Host ref={host} aria-label="Policy" />;
}
