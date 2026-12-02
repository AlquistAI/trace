/**
 * Runs: upload norm documents (Markdown) to start a run, and the earlier runs, newest first.
 */
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styled from 'styled-components';
import { Upload } from 'lucide-react';
import { api } from '../../api/client';
import type { Run } from '../../api/types';
import Badge from '../../components/ui/Badge';
import Button from '../../components/ui/Button';
import Card, { CardLabel } from '../../components/ui/Card';
import { isActive, POLL_MS, STATE_LABEL, STATE_TONE } from '../state';

const Page = styled.div`
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 32px 24px;
`;

const Column = styled.div`
  max-width: 820px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 24px;
`;

const Form = styled.form`
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: 12px;
`;

const Input = styled.input`
  padding: 8px 10px;
  border: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.colors.white};
  font-size: 14px;
`;

const Error = styled.div`
  color: ${({ theme }) => theme.colors.danger};
`;

const List = styled.ul`
  list-style: none;
  margin-top: 12px;
`;

const Item = styled(Link)`
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 4px;
  border-bottom: 1px solid ${({ theme }) => theme.colors.lightGray};

  &:hover {
    background: ${({ theme }) => theme.colors.lightGray};
  }
  span:first-child {
    flex: 1;
    font-weight: 500;
  }
  time {
    font-family: ${({ theme }) => theme.fonts.mono};
    font-size: 12px;
    color: ${({ theme }) => theme.colors.mutedText};
  }
`;

const Muted = styled.p`
  margin-top: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

export default function HomePage() {
  const navigate = useNavigate();
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState('');
  const files = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    api
      .listRuns()
      .then(setRuns)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(load, [load]);
  useEffect(() => {
    if (!runs?.some((r) => isActive(r.state))) return;
    const t = setTimeout(load, POLL_MS);
    return () => clearTimeout(t);
  }, [runs, load]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const chosen = Array.from(files.current?.files ?? []);
    if (!chosen.length) return setError('Choose at least one Markdown document.');
    setBusy(true);
    setError(null);
    try {
      const run = await api.createRun(chosen, name.trim() || undefined);
      navigate(`/runs/${run.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <Page>
      <Column>
        <Card>
          <CardLabel>New run</CardLabel>
          <Form onSubmit={submit}>
            <Input type="file" multiple accept=".md,text/markdown" ref={files} aria-label="Norm documents" />
            <Input placeholder="Name (optional)" value={name} onChange={(e) => setName(e.target.value)} aria-label="Run name" />
            {error && <Error role="alert">{error}</Error>}
            <div>
              <Button type="submit" disabled={busy}>
                <Upload size={14} /> Start run
              </Button>
            </div>
          </Form>
        </Card>
        <Card>
          <CardLabel>Runs</CardLabel>
          {runs === null ? (
            <Muted>Loading…</Muted>
          ) : runs.length === 0 ? (
            <Muted>No runs yet.</Muted>
          ) : (
            <List>
              {runs.map((r) => (
                <li key={r.id}>
                  <Item to={`/runs/${r.id}`}>
                    <span>{r.name}</span>
                    <time dateTime={r.created}>{new Date(r.created).toLocaleString()}</time>
                    <Badge tone={STATE_TONE[r.state]}>{STATE_LABEL[r.state]}</Badge>
                  </Item>
                </li>
              ))}
            </List>
          )}
        </Card>
      </Column>
    </Page>
  );
}
