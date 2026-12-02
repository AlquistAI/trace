/**
 * The policy pane of a run: the policy in the editor, with (once the run is over) a toolbar to save an edit as a
 * new version, re-verify the saved version and download it, and below the editor the check of the verified version
 * (compile, package, public examples). `banner` goes between the toolbar and the editor (the rules with citation
 * warnings); `editor` passes the citation props through to PolicyEditor.
 */
import { useState, type ComponentProps, type ReactNode } from 'react';
import styled from 'styled-components';
import { Download, RefreshCw, Save } from 'lucide-react';
import { api } from '../../api/client';
import type { RunDetail } from '../../api/types';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import { BOTTOM_BAR_HEIGHT } from '../Norms/SearchBox';
import PolicyEditor from './PolicyEditor';

const Column = styled.div`
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
`;

const Toolbar = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
  /* as tall as the header of the norm pane, so both panes start their content on one line */
  min-height: 50px;
  padding: 8px 16px;
  border-bottom: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  font-size: 12px;
  flex-shrink: 0;

  .spacer {
    flex: 1;
  }
`;

const DownloadLink = styled.a`
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border: ${({ theme }) => theme.borders.default};
  box-shadow: ${({ theme }) => theme.shadows.sm};
  background: ${({ theme }) => theme.colors.white};
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
`;

const Results = styled.section`
  box-sizing: border-box;
  min-height: ${BOTTOM_BAR_HEIGHT}px;
  display: flex;
  flex-direction: column;
  justify-content: safe center;
  flex-shrink: 0;
  max-height: 35%;
  overflow: auto;
  border-top: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  padding: 10px 16px;
  font-size: 12px;

  h2 {
    font-family: ${({ theme }) => theme.fonts.display};
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 6px;
    display: flex;
    gap: 8px;
    align-items: center;
  }
  pre {
    white-space: pre-wrap;
    font-family: ${({ theme }) => theme.fonts.mono};
    margin-bottom: 6px;
  }
  .note {
    color: ${({ theme }) => theme.colors.mutedText};
    margin-bottom: 6px;
  }
`;

const Failure = styled.div`
  padding: 6px 10px;
  background: #fee2e2;
  font-size: 12px;
`;

function VerificationResults({ run }: { run: RunDetail }) {
  const { check, version } = run.verification;
  if (version === null) return null;
  return (
    <Results aria-label="Verification">
      <h2>
        Verification of version {version}
        {check && <Badge tone={check.passed ? 'accent' : 'danger'}>{check.passed ? 'Checks pass' : 'Checks fail'}</Badge>}
      </h2>
      {version !== run.version && <p className="note">Version {run.version} is not verified yet.</p>}
      {check && !check.passed && check.feedback && <pre>{check.feedback}</pre>}
    </Results>
  );
}

interface Props {
  run: RunDetail & { policy: string };
  /** The run is over: its policy may be edited, saved and re-verified. */
  editable: boolean;
  onUpdate: (run: RunDetail) => void;
  banner?: ReactNode;
  editor?: Omit<ComponentProps<typeof PolicyEditor>, 'policy' | 'onChange'>;
}

export default function PolicyReview({ run, editable, onUpdate, banner, editor }: Props) {
  const [draft, setDraft] = useState(run.policy);
  const [shown, setShown] = useState(run.policy);
  const [busy, setBusy] = useState<'save' | 'verify' | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  if (shown !== run.policy) {
    // a saved version, or the policy of a run that just finished: reset the draft in this render, not in an effect
    // that would run after the commit and could overwrite an edit made in between
    setShown(run.policy);
    setDraft(run.policy);
  }
  const dirty = draft !== run.policy;

  const act = (kind: 'save' | 'verify', call: () => Promise<RunDetail>) => {
    setBusy(kind);
    setFailure(null);
    call().then(
      (r) => {
        onUpdate(r);
        setBusy(null);
      },
      (e: Error) => {
        setFailure(`${kind === 'save' ? 'Saving' : 'Re-verifying'} failed: ${e.message}`);
        setBusy(null);
      },
    );
  };

  return (
    <Column>
      {editable && (
        <Toolbar>
          <Badge>Version {run.version}</Badge>
          {dirty && <Badge tone="warning">Unsaved changes</Badge>}
          <span className="spacer" />
          <Button size="sm" variant="primary" disabled={!dirty || busy !== null} onClick={() => act('save', () => api.saveVersion(run.id, draft))}>
            <Save size={12} /> Save
          </Button>
          <Button
            size="sm"
            disabled={dirty || busy !== null}
            title={dirty ? 'Save first: re-verify checks the saved version' : undefined}
            onClick={() => act('verify', () => api.verify(run.id))}
          >
            <RefreshCw size={12} /> Re-verify
          </Button>
          <DownloadLink href={api.policyUrl(run.id)} download title="The saved version as a .rego file">
            <Download size={12} /> Download
          </DownloadLink>
        </Toolbar>
      )}
      {failure && <Failure role="alert">{failure}</Failure>}
      {banner}
      <PolicyEditor {...editor} policy={run.policy} onChange={editable ? setDraft : undefined} />
      {editable && <VerificationResults run={run} />}
    </Column>
  );
}
