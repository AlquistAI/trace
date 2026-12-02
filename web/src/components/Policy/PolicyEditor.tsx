/**
 * The policy of a run in a CodeMirror 6 editor with Rego highlighting and line numbers. Read only for now.
 * Citations are clickable (see citations.ts); a click hands the cited lines to `onCite`.
 */
import { useEffect, useRef } from 'react';
import styled from 'styled-components';
import { EditorState } from '@codemirror/state';
import { EditorView, lineNumbers } from '@codemirror/view';
import { syntaxHighlighting } from '@codemirror/language';
import { classHighlighter } from '@lezer/highlight';
import type { CitationMap, DocumentInfo } from '../../api/types';
import { citations, revealLine, updateCitations, type OpenedCitation } from './citations';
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
  /** The citation map of the last verification and the norm documents, to check the citations against. */
  citationMap?: CitationMap | null;
  documents?: DocumentInfo[];
  onCite?: (c: OpenedCitation) => void;
  /** A policy line to take the reviewer to; a new `nonce` goes there again. */
  reveal?: { line: number; nonce: number } | null;
}

const NO_DOCUMENTS: DocumentInfo[] = [];

export default function PolicyEditor({ policy, citationMap = null, documents = NO_DOCUMENTS, onCite, reveal = null }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const onCiteRef = useRef(onCite);
  onCiteRef.current = onCite;

  useEffect(() => {
    const editor = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: policy,
        extensions: [
          lineNumbers(),
          rego,
          syntaxHighlighting(classHighlighter),
          EditorState.readOnly.of(true),
          EditorView.lineWrapping,
          citations((c) => onCiteRef.current?.(c)),
        ],
      }),
    });
    view.current = editor;
    return () => {
      view.current = null;
      editor.destroy();
    };
  }, [policy]);

  useEffect(() => {
    if (view.current) updateCitations(view.current, { map: citationMap, documents });
  }, [policy, citationMap, documents]);

  useEffect(() => {
    if (view.current && reveal) revealLine(view.current, reveal.line);
  }, [reveal]);

  return <Host ref={host} aria-label="Policy" />;
}
