/**
 * The norm documents of a run: pick one, read it with its line numbers, search in it. An opened citation switches
 * to its document, scrolls to its lines and highlights them.
 */
import { useCallback, useDeferredValue, useEffect, useMemo, useState } from 'react';
import styled from 'styled-components';
import { FileText } from 'lucide-react';
import { api } from '../../api/client';
import type { DocumentInfo } from '../../api/types';
import type { OpenedCitation } from '../Policy/citations';
import SearchBox, { BottomBar } from './SearchBox';
import TextView from './TextView';
import type { CiteRequest } from './viewerShared';

const Pane = styled.div`
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
`;

const Header = styled.div`
  display: flex;
  align-items: center;
  gap: 8px 10px;
  padding: 8px 12px;
  border-bottom: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  flex-shrink: 0;
`;

const SelectWrap = styled.label`
  flex: 1 1 220px;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const Select = styled.select`
  flex: 1;
  min-width: 0;
  height: 32px;
  padding: 0 8px;
  border: ${({ theme }) => theme.borders.default};
  border-radius: 0;
  background: ${({ theme }) => theme.colors.white};
  color: ${({ theme }) => theme.colors.text};
  font-family: ${({ theme }) => theme.fonts.mono};
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  outline: none;

  &:focus {
    box-shadow: ${({ theme }) => theme.shadows.sm};
  }
`;

const Empty = styled.div`
  flex: 1;
  display: grid;
  place-items: center;
  padding: 32px;
  text-align: center;
  font-size: 14px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

type Loaded = { name: string; lines?: string[]; error?: string };

/** A citation to show; a new `nonce` shows it again (a second click on the same citation). */
export type CitationRequest = OpenedCitation & { nonce: number };

interface Props {
  runId: string;
  documents: DocumentInfo[];
  cite?: CitationRequest | null;
}

export default function NormPane({ runId, documents, cite = null }: Props) {
  const [active, setActive] = useState<string | null>(documents[0]?.name ?? null);
  const [doc, setDoc] = useState<Loaded | null>(null);
  const [query, setQuery] = useState('');
  const deferredQuery = useDeferredValue(query);
  const [matchIdx, setMatchIdx] = useState(0);
  const [matchCount, setMatchCount] = useState(0);

  useEffect(() => {
    if (!active && documents.length) setActive(documents[0].name);
  }, [active, documents]);

  useEffect(() => {
    if (cite && documents.some((d) => d.name === cite.document)) setActive(cite.document);
  }, [cite, documents]);

  const shown: CiteRequest | null = useMemo(
    () => (cite && cite.document === active ? { quote: cite.quote, lineStart: cite.lineStart, lineEnd: cite.lineEnd, nonce: cite.nonce } : null),
    [cite, active],
  );

  useEffect(() => {
    if (!active) return;
    let cancelled = false;
    setDoc(null);
    api
      .getDocument(runId, active)
      .then((text) => !cancelled && setDoc({ name: active, lines: text.replace(/\n$/, '').split('\n') }))
      .catch((e: Error) => !cancelled && setDoc({ name: active, error: e.message }));
    return () => {
      cancelled = true;
    };
  }, [runId, active]);

  useEffect(() => {
    setMatchIdx(0);
  }, [deferredQuery, active]);

  const onCount = useCallback((n: number) => {
    setMatchCount(n);
    setMatchIdx((i) => (i < n ? i : 0));
  }, []);
  const onLocate = useCallback(() => {}, []);
  const step = (d: number) => {
    if (matchCount) setMatchIdx((i) => (i + d + matchCount) % matchCount);
  };

  if (!documents.length) return <Empty>This run has no norm documents.</Empty>;

  let body;
  if (!doc || doc.name !== active) body = <Empty>Loading the document…</Empty>;
  else if (doc.error) body = <Empty>The document could not be loaded: {doc.error}</Empty>;
  else
    body = (
      <TextView
        key={active}
        lines={doc.lines ?? []}
        cite={shown}
        query={deferredQuery.trim()}
        activeIndex={matchIdx}
        onCount={onCount}
        onLocate={onLocate}
      />
    );

  return (
    <Pane>
      <Header>
        <SelectWrap>
          <FileText size={16} />
          <Select aria-label="Norm document" value={active ?? ''} onChange={(e) => setActive(e.target.value)}>
            {documents.map((d) => (
              <option key={d.name} value={d.name}>
                {d.name} ({d.lines} lines)
              </option>
            ))}
          </Select>
        </SelectWrap>
      </Header>
      {body}
      <BottomBar>
        <SearchBox
          query={query}
          onQuery={setQuery}
          active={deferredQuery.trim().length >= 2}
          index={matchIdx}
          count={matchCount}
          onStep={step}
        />
      </BottomBar>
    </Pane>
  );
}
