/**
 * One run ("/runs/:id"): its status while the pipeline runs (the stage, and the model turn while it generates, with
 * the answer so far typed out in a read-only editor that follows its end, or how far the model has reasoned before
 * it answers), then the policy in an editor on the left (to edit, save, re-verify and download once the run is over)
 * and the norm documents with line numbers on the right, with a resizable divider between them.
 */
import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link, useParams } from 'react-router-dom';
import styled, { keyframes } from 'styled-components';
import { ArrowLeft } from 'lucide-react';
import { api } from '../../api/client';
import type { RunDetail } from '../../api/types';
import { NAV_SLOT_ID } from '../../components/Layout/AppShell';
import SplitPane from '../../components/Layout/SplitPane';
import NormPane, { type CitationRequest } from '../../components/Norms/NormPane';
import CitationWarnings from '../../components/Policy/CitationWarnings';
import PolicyEditor from '../../components/Policy/PolicyEditor';
import PolicyReview from '../../components/Policy/PolicyReview';
import Badge from '../../components/ui/Badge';
import Spinner from '../../components/ui/Spinner';
import { isActive, POLL_MS, progressLabel, STATE_LABEL, STATE_TONE } from '../state';

const Bar = styled.div`
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 16px;
  border-bottom: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  flex-shrink: 0;

  h1 {
    font-family: ${({ theme }) => theme.fonts.heading};
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
`;

const Progress = styled.span`
  font-size: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const Problem = styled.div`
  padding: 8px 16px;
  border-bottom: ${({ theme }) => theme.borders.default};
  background: #fee2e2;
  font-size: 13px;
  white-space: pre-wrap;
`;

const Center = styled.div`
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const pulse = keyframes`
  0%, 100% { opacity: 0.25; transform: scale(0.7); }
  40% { opacity: 1; transform: scale(1); }
`;

const Thinking = styled.div`
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  box-shadow: ${({ theme }) => theme.shadows.sm};
  font-size: 13px;

  b {
    font-family: ${({ theme }) => theme.fonts.heading};
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }
  span[aria-hidden] {
    display: inline-flex;
    gap: 4px;
  }
  span[aria-hidden] i {
    width: 7px;
    height: 7px;
    background: ${({ theme }) => theme.colors.accent};
    animation: ${pulse} 1.2s ease-in-out infinite;
    @media (prefers-reduced-motion: reduce) {
      animation: none;
    }
  }
  span[aria-hidden] i:nth-child(2) {
    animation-delay: 0.15s;
  }
  span[aria-hidden] i:nth-child(3) {
    animation-delay: 0.3s;
  }
  output {
    font-family: ${({ theme }) => theme.fonts.mono};
    font-variant-numeric: tabular-nums;
    color: ${({ theme }) => theme.colors.mutedText};
  }
`;

const BackLink = styled(Link)`
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border: 1px solid ${({ theme }) => theme.sidebar.divider};
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: ${({ theme }) => theme.sidebar.muted};

  &:hover {
    background: ${({ theme }) => theme.sidebar.hover};
    color: ${({ theme }) => theme.sidebar.text};
  }
`;

function NavBack() {
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  useEffect(() => setSlot(document.getElementById(NAV_SLOT_ID)), []);
  if (!slot) return null;
  return createPortal(
    <BackLink to="/">
      <ArrowLeft size={14} /> All runs
    </BackLink>,
    slot,
  );
}

export default function RunPage() {
  const { id = '' } = useParams<{ id: string }>();
  const [run, setRun] = useState<RunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cite, setCite] = useState<CitationRequest | null>(null);
  const [reveal, setReveal] = useState<{ line: number; nonce: number } | null>(null);
  const revealRule = (line: number) => setReveal((r) => ({ line, nonce: (r?.nonce ?? 0) + 1 }));

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let cancelled = false;
    const poll = () =>
      api.getRun(id).then(
        (r) => {
          if (cancelled) return;
          setRun(r);
          if (isActive(r.state)) timer = setTimeout(poll, POLL_MS);
        },
        (e: Error) => !cancelled && setError(e.message),
      );
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [id]);

  if (error)
    return (
      <>
        <NavBack />
        <Center role="alert">The run could not be loaded: {error}</Center>
      </>
    );
  if (!run)
    return (
      <Center>
        <Spinner $size={24} /> Loading the run…
      </Center>
    );
  return (
    <>
      <NavBack />
      <Bar>
        <h1>{run.name}</h1>
        <Badge tone={STATE_TONE[run.state]}>{STATE_LABEL[run.state]}</Badge>
        {isActive(run.state) && <Spinner $size={16} />}
        {progressLabel(run.progress) && <Progress>{progressLabel(run.progress)}</Progress>}
      </Bar>
      {run.error && <Problem role="alert">{run.error}</Problem>}
      {run.warnings.map((w) => (
        <Problem key={w}>{w}</Problem>
      ))}
      <SplitPane
        storageKey="trace.split"
        left={
          run.policy !== null ? (
            <PolicyReview
              run={{ ...run, policy: run.policy }}
              editable={!isActive(run.state)}
              onUpdate={setRun}
              banner={<CitationWarnings map={run.verification.citations} onReveal={revealRule} />}
              editor={{
                citationMap: run.verification.citations,
                documents: run.documents,
                onCite: (c) => setCite((prev) => ({ ...c, nonce: (prev?.nonce ?? 0) + 1 })),
                reveal,
              }}
            />
          ) : run.progress?.answer ? (
            <PolicyEditor
              policy={run.progress.answer}
              documents={run.documents}
              onCite={(c) => setCite((prev) => ({ ...c, nonce: (prev?.nonce ?? 0) + 1 }))}
              streaming
            />
          ) : isActive(run.state) && run.progress?.reasoning ? (
            <Center>
              <Thinking role="status" aria-label="The model is reasoning">
                <span aria-hidden>
                  <i />
                  <i />
                  <i />
                </span>
                <b>Reasoning</b>
                <output>{run.progress.reasoning.toLocaleString('en-US')} characters so far</output>
              </Thinking>
            </Center>
          ) : isActive(run.state) ? (
            <Center>
              <Spinner $size={20} />
              Generating the policy…
            </Center>
          ) : (
            <Center>No policy in this run.</Center>
          )
        }
        right={
          <NormPane
            runId={run.id}
            documents={run.documents}
            cite={cite}
            citationMap={run.policy !== null ? run.verification.citations : null}
            onRule={revealRule}
          />
        }
      />
    </>
  );
}
