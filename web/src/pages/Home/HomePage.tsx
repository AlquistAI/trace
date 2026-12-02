/**
 * Runs: pick a norm pack (bundled or uploaded) and a task to start a run, and the earlier runs, newest first.
 */
import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import styled from 'styled-components';
import { Play, Upload } from 'lucide-react';
import { api } from '../../api/client';
import type { Pack, Run } from '../../api/types';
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

const Field = styled.label`
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const Select = styled.select`
  padding: 8px 10px;
  border: ${({ theme }) => theme.borders.default};
  border-radius: 0;
  background: ${({ theme }) => theme.colors.white};
  color: ${({ theme }) => theme.colors.text};
  font-size: 14px;
  text-transform: none;
  letter-spacing: normal;
  font-weight: 400;
`;

const Actions = styled.div`
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
`;

/** The folder input is hidden; its label is the visible control. */
const UploadLabel = styled.label`
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  text-decoration: underline;
  cursor: pointer;

  input {
    position: absolute;
    width: 1px;
    height: 1px;
    opacity: 0;
  }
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

/** A file input that picks a whole folder (all browsers support the non-standard attribute). */
const pickFolder = (el: HTMLInputElement | null) => el?.setAttribute('webkitdirectory', '');

export default function HomePage() {
  const navigate = useNavigate();
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [packs, setPacks] = useState<Pack[] | null>(null);
  const [packId, setPackId] = useState('');
  const [taskId, setTaskId] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const choosePack = (pack: Pack | undefined) => {
    setPackId(pack?.id ?? '');
    setTaskId(pack?.tasks[0]?.id ?? '');
  };
  const pack = packs?.find((p) => p.id === packId);

  const load = useCallback(() => {
    api
      .listRuns()
      .then(setRuns)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(load, [load]);
  useEffect(() => {
    api.listPacks().then(
      (found) => {
        setPacks(found);
        choosePack(found[0]);
      },
      (e: Error) => setError(e.message),
    );
  }, []);
  useEffect(() => {
    if (!runs?.some((r) => isActive(r.state))) return;
    const t = setTimeout(load, POLL_MS);
    return () => clearTimeout(t);
  }, [runs, load]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!packId || !taskId) return setError('Choose a norm pack and a task.');
    setBusy(true);
    setError(null);
    try {
      const run = await api.createRun(packId, taskId);
      navigate(`/runs/${run.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  const upload = async (e: ChangeEvent<HTMLInputElement>) => {
    const chosen = Array.from(e.target.files ?? []);
    e.target.value = '';
    if (!chosen.length) return;
    setBusy(true);
    setError(null);
    try {
      const added = await api.uploadPack(chosen);
      setPacks((old) => [...(old ?? []).filter((p) => p.id !== added.id), added]);
      choosePack(added);
    } catch (err) {
      setError(`The norm pack could not be uploaded: ${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Page>
      <Column>
        <Card>
          <CardLabel>New run</CardLabel>
          <Form onSubmit={submit}>
            <Field>
              Norm pack
              <Select aria-label="Norm pack" value={packId} onChange={(e) => choosePack(packs?.find((p) => p.id === e.target.value))}>
                {packs?.length === 0 && <option value="">No norm pack yet: upload one</option>}
                {packs?.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                    {p.origin === 'uploaded' ? ' (uploaded)' : ''}
                  </option>
                ))}
              </Select>
            </Field>
            <Field>
              Task
              <Select aria-label="Task" value={taskId} onChange={(e) => setTaskId(e.target.value)}>
                {pack?.tasks.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title}
                  </option>
                ))}
              </Select>
            </Field>
            {error && <Error role="alert">{error}</Error>}
            <Actions>
              <Button type="submit" disabled={busy || !taskId}>
                <Play size={14} /> Start run
              </Button>
              <UploadLabel>
                <Upload size={14} /> Upload a norm pack folder
                <input type="file" multiple ref={pickFolder} onChange={upload} disabled={busy} aria-label="Upload a norm pack folder" />
              </UploadLabel>
            </Actions>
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
