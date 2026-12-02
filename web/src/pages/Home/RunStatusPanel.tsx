/**
 * Status of one run while the pipeline goes: its stage and turn, then why it failed or the way to its run page; opens
 * the run page by itself when it watched the run finish.
 */
import { useEffect, useId, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import styled from 'styled-components';
import { AlertTriangle, ArrowRight, Check, X } from 'lucide-react';
import type { RunDetail, RunState } from '../../api/types';
import Badge from '../../components/ui/Badge';
import Button from '../../components/ui/Button';
import Card, { CardLabel } from '../../components/ui/Card';
import ProgressBar from '../../components/ui/ProgressBar';
import Spinner from '../../components/ui/Spinner';
import { isActive, STATE_LABEL, STATE_TONE } from '../state';
import { formatDate, formatElapsed, progressValue } from './stage';
import { useRunStatus } from './useRunStatus';

interface Props {
  id: string;
  onClose: () => void;
  /** Called when the state changes, so the run list can refresh. */
  onStateChange?: (state: RunState) => void;
}

const Header = styled.div`
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 18px;
`;

const Title = styled.h2`
  font-family: ${({ theme }) => theme.fonts.heading};
  font-size: 22px;
  line-height: 1.2;
  word-break: break-word;
`;

const Meta = styled.div`
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 6px;
  font-size: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const Section = styled.div`
  display: flex;
  flex-direction: column;
  gap: 10px;
  & + & {
    margin-top: 20px;
  }
`;

const Line = styled.div`
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
`;

const Hint = styled.div`
  font-size: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

/** The stages of the pipeline in a row: done ones ticked, the current one spinning. */
const Stages = styled.ol`
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;

  li {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 10px;
    border: ${({ theme }) => theme.borders.default};
    background: ${({ theme }) => theme.colors.white};
    font-family: ${({ theme }) => theme.fonts.display};
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: ${({ theme }) => theme.colors.mutedText};
  }
  li[data-state='done'] {
    color: ${({ theme }) => theme.colors.text};
  }
  li[data-state='current'] {
    background: ${({ theme }) => theme.colors.yellow};
    color: ${({ theme }) => theme.colors.text};
  }
`;

const Messages = styled.ul`
  list-style: none;
  border: ${({ theme }) => theme.borders.default};
  background: #fef7d1;
  li {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    padding: 7px 10px;
    font-size: 13px;
    line-height: 1.45;
  }
  li + li {
    border-top: 1px solid rgba(0, 0, 0, 0.08);
  }
  svg {
    flex-shrink: 0;
    margin-top: 2px;
  }
`;

const ErrorBox = styled.pre`
  border: ${({ theme }) => theme.borders.default};
  background: #fde8e8;
  color: ${({ theme }) => theme.colors.danger};
  padding: 10px 12px;
  font-family: ${({ theme }) => theme.fonts.mono};
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 240px;
  overflow: auto;
`;

const Big = styled(Button)`
  font-size: 15px;
  padding: 14px 26px;
  box-shadow: ${({ theme }) => theme.shadows.md};
  &:hover:not(:disabled) {
    box-shadow: ${({ theme }) => theme.shadows.lg};
  }
`;

const Row = styled.div`
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
`;

export default function RunStatusPanel({ id, onClose, onStateChange }: Props) {
  const navigate = useNavigate();
  const titleId = useId();
  const { run, error } = useRunStatus(id);
  const prevState = useRef<RunState | null>(null);

  const state = run?.state ?? null;
  useEffect(() => {
    if (!state) return;
    const prev = prevState.current;
    prevState.current = state;
    if (prev && prev !== state) onStateChange?.(state);
    // open the run page only when the run finished while watched, not when an old run is shown again
    if (state === 'done' && prev && isActive(prev)) navigate(`/runs/${id}`);
  }, [state, id, navigate, onStateChange]);

  useEffect(() => {
    prevState.current = null;
  }, [id]);

  const open = () => navigate(`/runs/${id}`);

  return (
    <Card $pad={22} as="section" aria-labelledby={titleId}>
      <Header>
        <div style={{ flex: 1, minWidth: 0 }}>
          <CardLabel>Run</CardLabel>
          <Title id={titleId}>{run?.name ?? id}</Title>
          {run && (
            <Meta>
              <Badge tone={STATE_TONE[run.state]}>{STATE_LABEL[run.state]}</Badge>
              <StateTime run={run} />
            </Meta>
          )}
        </div>
        <Button size="sm" onClick={onClose} title="Back to a new run">
          <X size={14} /> Close
        </Button>
      </Header>

      {!run && !error && (
        <Line>
          <Spinner /> Loading the run…
        </Line>
      )}
      {error && !run && <ErrorBox>The run could not be loaded: {error}</ErrorBox>}
      {run && <StateBody run={run} />}

      {run && (
        <Section>
          {run.state === 'done' ? (
            <Row>
              <Big variant="primary" onClick={open}>
                Open run <ArrowRight size={18} />
              </Big>
            </Row>
          ) : (
            <Row>
              <Button onClick={open}>
                Open run page <ArrowRight size={16} />
              </Button>
              {isActive(run.state) && <Hint>Its norm documents can be read while the policy is being written.</Hint>}
            </Row>
          )}
          {error && <Hint>The status could not be refreshed ({error}), trying again…</Hint>}
        </Section>
      )}
    </Card>
  );
}

/** Next to the badge: since when a going run is in its state and for how long (ticking), else when it was created. */
function StateTime({ run }: { run: RunDetail }) {
  const going = isActive(run.state);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!going) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [going]);
  if (!going) return <span>created {formatDate(run.created)}</span>;
  const since = new Date(run.state_since || run.created).getTime();
  return (
    <span>
      {run.state === 'queued' ? 'queued' : 'running'} since {formatDate(run.state_since || run.created)} · {formatElapsed(now - since)}
    </span>
  );
}

function StateBody({ run }: { run: RunDetail }) {
  const progress = run.progress;
  const index = progress?.stage ? progress.stages.indexOf(progress.stage) : -1;
  return (
    <>
      {isActive(run.state) && (
        <Section>
          <Line>
            <Spinner />
            <strong>
              {run.state === 'queued'
                ? 'Waiting to start…'
                : progress?.stage && index >= 0
                  ? `Stage ${index + 1} of ${progress.stages.length}: ${progress.stage}`
                  : 'Running the pipeline…'}
              {progress?.turn && progress.max_turns ? ` · turn ${progress.turn} of ${progress.max_turns}` : ''}
            </strong>
          </Line>
          <ProgressBar value={progressValue(progress)} active />
          {progress && progress.stages.length > 0 && (
            <Stages aria-label="Stages">
              {progress.stages.map((s, i) => (
                <li key={s} data-state={i < index ? 'done' : i === index ? 'current' : 'next'}>
                  {i < index ? <Check size={12} strokeWidth={3} /> : i === index ? <Spinner $size={10} /> : null}
                  {s}
                </li>
              ))}
            </Stages>
          )}
          <Hint>A turn is one answer of the model; a policy that fails its check goes back to it with the feedback.</Hint>
        </Section>
      )}
      {run.state === 'error' && run.error && (
        <Section>
          <CardLabel>Error</CardLabel>
          <ErrorBox>{run.error}</ErrorBox>
        </Section>
      )}
      {run.warnings.length > 0 && (
        <Section>
          <CardLabel>Warnings</CardLabel>
          <Messages>
            {run.warnings.map((w) => (
              <li key={w}>
                <AlertTriangle size={14} /> {w}
              </li>
            ))}
          </Messages>
        </Section>
      )}
    </>
  );
}
