/**
 * Start page ("/"): a new run (pick a norm pack and a task, or upload a pack first), or the status of the selected run
 * (`?r=<id>`), and the runs below, newest first.
 */
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import styled from 'styled-components';
import { Play, Plus, RefreshCw } from 'lucide-react';
import { api, HttpError } from '../../api/client';
import type { Pack, Run } from '../../api/types';
import Button from '../../components/ui/Button';
import Card, { CardLabel } from '../../components/ui/Card';
import Spinner from '../../components/ui/Spinner';
import PackUpload from '../../components/Upload/PackUpload';
import { pathOf } from '../../components/Upload/files';
import { dotField } from '../../styles/dotField';
import { isActive, POLL_MS } from '../state';
import RunList from './RunList';
import RunStatusPanel from './RunStatusPanel';

const Page = styled.div`
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  ${dotField};
`;

const Column = styled.div`
  max-width: 960px;
  margin: 0 auto;
  padding: 36px 24px 64px;
  display: flex;
  flex-direction: column;
  gap: 28px;
`;

const Hero = styled.div`
  h1 {
    font-family: ${({ theme }) => theme.fonts.heading};
    font-size: 30px;
    line-height: 1.15;
    text-transform: uppercase;
  }
  p {
    margin-top: 8px;
    font-size: 15px;
    line-height: 1.5;
    color: ${({ theme }) => theme.colors.mutedText};
    max-width: 680px;
  }
  mark {
    background: ${({ theme }) => theme.colors.accent};
    color: #fff;
    padding: 0 6px;
  }
`;

const Form = styled.form`
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 14px;
  padding-bottom: 20px;
  margin-bottom: 20px;
  border-bottom: 1px solid ${({ theme }) => theme.colors.lightGray};
`;

const Fields = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 14px;
`;

const Field = styled.label`
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
`;

const Select = styled.select`
  padding: 7px 10px;
  border: ${({ theme }) => theme.borders.default};
  border-radius: 0;
  background: ${({ theme }) => theme.colors.white};
  color: ${({ theme }) => theme.colors.text};
  font-family: ${({ theme }) => theme.fonts.body};
  font-size: 14px;
  text-transform: none;
  letter-spacing: 0;
  font-weight: 400;
  &:focus {
    outline: none;
    box-shadow: ${({ theme }) => theme.shadows.sm};
  }
`;

const Actions = styled.div`
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
`;

const Big = styled(Button)`
  font-size: 15px;
  padding: 14px 26px;
  box-shadow: ${({ theme }) => theme.shadows.md};
  &:hover:not(:disabled) {
    box-shadow: ${({ theme }) => theme.shadows.lg};
  }
`;

const Hint = styled.div`
  font-size: 12px;
  color: ${({ theme }) => theme.colors.mutedText};
`;

const SectionHead = styled.div`
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
`;

const Empty = styled.div`
  padding: 18px;
  border: 2px dashed ${({ theme }) => theme.colors.gray};
  background: ${({ theme }) => theme.colors.white};
  color: ${({ theme }) => theme.colors.mutedText};
  font-size: 13px;
  text-align: center;
`;

const ErrorText = styled(Empty)`
  border-color: ${({ theme }) => theme.colors.danger};
  color: ${({ theme }) => theme.colors.danger};
`;

const FormError = styled.div`
  color: ${({ theme }) => theme.colors.danger};
  font-size: 13px;
`;

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;

/** The id (the pack folder's name) leads: a long title is cut off in the select. */
const packLabel = (p: Pack) => `${p.id} · ${p.title} (${p.origin})`;

/** FileReader rather than Blob.text(), which jsdom lacks. */
const readText = (file: File) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(file);
  });

/** The id of the pack in `files`, as the backend takes it: pack.json `id`, else the folder name. */
async function packIdOf(files: File[]): Promise<string> {
  const folder = pathOf(files[0] ?? new File([], '')).split('/')[0];
  const meta = files.find((f) => pathOf(f) === `${folder}/pack.json` || pathOf(f) === 'pack.json');
  try {
    const id = meta && JSON.parse(await readText(meta)).id;
    if (typeof id === 'string' && id) return id;
  } catch {
    /* not JSON: the backend would not have got this far */
  }
  return folder;
}

/** A file under the pack's docs/ (its path starts with the pack folder's name). */
const isNormDocument = (file: File) => /^([^/]+\/)?docs\/./.test(pathOf(file));

export default function HomePage() {
  const [params, setParams] = useSearchParams();
  const selectedId = params.get('r');
  const pageRef = useRef<HTMLDivElement>(null);

  const [runs, setRuns] = useState<Run[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [packs, setPacks] = useState<Pack[] | null>(null);
  const [packId, setPackId] = useState('');
  const [taskId, setTaskId] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const choosePack = (pack: Pack | undefined) => {
    setPackId(pack?.id ?? '');
    setTaskId(pack?.tasks[0]?.id ?? '');
  };
  const pack = packs?.find((p) => p.id === packId);

  const loadRuns = useCallback(async () => {
    try {
      setRuns(await api.listRuns());
      setListError(null);
    } catch (e) {
      setListError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);
  useEffect(() => {
    api.listPacks().then(
      (found) => {
        setPacks(found);
        choosePack(found[0]);
      },
      (e: Error) => setFormError(`The norm packs could not be loaded: ${e.message}`),
    );
  }, []);
  // the list keeps the states of going runs fresh as well
  useEffect(() => {
    if (!runs?.some((r) => isActive(r.state))) return;
    const t = setTimeout(loadRuns, POLL_MS);
    return () => clearTimeout(t);
  }, [runs, loadRuns]);

  const select = useCallback((id: string | null) => setParams(id ? { r: id } : {}), [setParams]);
  const toTop = () => pageRef.current?.scrollTo({ top: 0, behavior: 'smooth' });

  const start = async (e: FormEvent) => {
    e.preventDefault();
    if (!packId || !taskId) return setFormError('Choose a norm pack and a task.');
    setBusy(true);
    setFormError(null);
    try {
      const run = await api.createRun(packId, taskId);
      select(run.id);
      loadRuns();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const upload = async (files: File[]) => {
    let added: Pack;
    try {
      added = await api.uploadPack(files);
    } catch (err) {
      if (!(err instanceof HttpError)) throw err;
      if (err.status === 422) throw new Error(`This folder is not a norm pack: ${err.detail}`);
      if (err.status !== 409) throw new Error(`The norm pack could not be uploaded: ${err.detail}`);
      // listed afresh: it may have been uploaded since the page loaded
      const id = await packIdOf(files);
      const all = await api.listPacks();
      const there = all.find((p) => p.id === id);
      if (!there) throw new Error(`The norm pack could not be uploaded: ${err.detail}`);
      setPacks(all);
      choosePack(there);
      return `${there.title} is uploaded already (${there.id}); it is selected above.`;
    }
    setPacks((old) => [...(old ?? []).filter((p) => p.id !== added.id), added]);
    choosePack(added);
    return `Uploaded ${added.title}: ${plural(files.filter(isNormDocument).length, 'norm document')}, ${plural(added.tasks.length, 'task')}`;
  };

  return (
    <Page ref={pageRef}>
      <Column>
        <Hero>
          <h1>
            Norms to <mark>Rego</mark>
          </h1>
          <p>
            Pick a norm pack and a task. The model writes an OPA Rego policy for it, and every rule of the policy cites
            the lines of the norm documents it implements; code checks each citation against the text.
          </p>
        </Hero>

        {selectedId ? (
          <RunStatusPanel id={selectedId} onClose={() => select(null)} onStateChange={loadRuns} />
        ) : (
          <Card $pad={22}>
            <CardLabel>New run</CardLabel>
            <Form onSubmit={start}>
              <Fields>
                <Field>
                  Norm pack
                  <Select aria-label="Norm pack" value={packId} onChange={(e) => choosePack(packs?.find((p) => p.id === e.target.value))}>
                    {packs?.length === 0 && <option value="">No norm pack yet: upload one</option>}
                    {packs?.map((p) => (
                      <option key={p.id} value={p.id} title={[p.title, p.organisation].filter(Boolean).join(', ')}>
                        {packLabel(p)}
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
              </Fields>
              {formError && <FormError role="alert">{formError}</FormError>}
              <Actions>
                <Big type="submit" variant="primary" disabled={busy || !taskId}>
                  {busy ? <Spinner $size={16} /> : <Play size={18} />} Start run
                </Big>
                <Hint>A run takes a few minutes; its progress shows here.</Hint>
              </Actions>
            </Form>
            <PackUpload onUpload={upload} disabled={busy} />
          </Card>
        )}

        <section>
          <SectionHead>
            <CardLabel>Runs</CardLabel>
            <div style={{ display: 'flex', gap: 8 }}>
              {selectedId && (
                <Button size="sm" variant="primary" onClick={() => select(null)} title="Start another run">
                  <Plus size={12} /> New run
                </Button>
              )}
              <Button size="sm" onClick={loadRuns} title="Refresh the list">
                <RefreshCw size={12} /> Refresh
              </Button>
            </div>
          </SectionHead>
          {listError ? (
            <ErrorText>The runs could not be loaded ({listError}).</ErrorText>
          ) : runs === null ? (
            <Empty>
              <Spinner $size={16} />
            </Empty>
          ) : runs.length === 0 ? (
            <Empty>No runs yet.</Empty>
          ) : (
            <RunList runs={runs} selectedId={selectedId} onSelect={toTop} />
          )}
        </section>
      </Column>
    </Page>
  );
}
