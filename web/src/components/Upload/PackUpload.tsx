/**
 * Upload of a norm pack folder: drop it on the zone or choose it, check the listed files, upload.
 */
import { useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import styled from 'styled-components';
import { FileText, FolderUp, Upload, X } from 'lucide-react';
import Button from '../ui/Button';
import { filesFromDrop, formatSize, isJunk, pathOf } from './files';

interface Props {
  /** Called with the chosen files, each named by its path in the folder. Should throw on failure. */
  onUpload: (files: File[]) => Promise<void>;
  disabled?: boolean;
}

const Zone = styled.div<{ $dragging: boolean }>`
  padding: 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 12px;
  border: 2px dashed ${({ $dragging, theme }) => ($dragging ? theme.colors.accent : '#cbd5e1')};
  background: ${({ $dragging }) => ($dragging ? 'rgba(0, 168, 107, 0.05)' : 'transparent')};
  transition: border-color 0.15s, background 0.15s;
`;

const IconBox = styled.div`
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: ${({ theme }) => theme.colors.accent};
  border: ${({ theme }) => theme.borders.default};
  color: #fff;
`;

const Heading = styled.div`
  font-family: ${({ theme }) => theme.fonts.display};
  font-weight: 700;
  font-size: 15px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
`;

const Desc = styled.div`
  font-size: 13px;
  line-height: 1.5;
  color: ${({ theme }) => theme.colors.mutedText};
  max-width: 520px;
`;

/** The folder input is hidden; the button opens it. */
const Hidden = styled.input`
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
`;

const Staged = styled.div`
  padding-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
`;

const StagedHeader = styled.div`
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  font-family: ${({ theme }) => theme.fonts.display};
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
`;

const List = styled.ul`
  list-style: none;
  max-height: 260px;
  overflow-y: auto;
  border: ${({ theme }) => theme.borders.default};
`;

const Row = styled.li`
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  font-size: 13px;
  & + & {
    border-top: 1px solid ${({ theme }) => theme.colors.lightGray};
  }
  span.name {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  span.size {
    font-family: ${({ theme }) => theme.fonts.mono};
    font-size: 12px;
    color: ${({ theme }) => theme.colors.mutedText};
  }
`;

const IconBtn = styled.button`
  display: flex;
  padding: 2px;
  border: none;
  background: none;
  color: ${({ theme }) => theme.colors.mutedText};
  &:hover:not(:disabled) {
    color: ${({ theme }) => theme.colors.danger};
  }
`;

const LinkBtn = styled.button`
  border: none;
  background: none;
  font: inherit;
  text-transform: inherit;
  color: ${({ theme }) => theme.colors.mutedText};
  text-decoration: underline;
  &:hover:not(:disabled) {
    color: ${({ theme }) => theme.colors.danger};
  }
`;

const Footer = styled.div`
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
`;

const ErrorText = styled.div`
  flex: 1;
  color: ${({ theme }) => theme.colors.danger};
  font-size: 13px;
`;

/** A file input that picks a whole folder (all browsers support the non-standard attribute). */
const pickFolder = (el: HTMLInputElement | null) => el?.setAttribute('webkitdirectory', '');

export default function PackUpload({ onUpload, disabled = false }: Props) {
  const folderInput = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [staged, setStaged] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // a new folder replaces the one chosen before: a pack is one folder
  const choose = (files: File[]) => {
    setStaged(files.filter((f) => !isJunk(pathOf(f))).sort((a, b) => pathOf(a).localeCompare(pathOf(b))));
    setError(null);
  };

  const onInput = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    e.target.value = '';
    if (files.length) choose(files);
  };

  const onDrop = async (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (!disabled) choose(await filesFromDrop(e.dataTransfer));
  };

  const upload = async () => {
    if (staged.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      await onUpload(staged);
      setStaged([]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const off = busy || disabled;
  return (
    <div>
      <Zone
        $dragging={dragging}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <IconBox>
          <Upload size={24} />
        </IconBox>
        <Heading>Your own norm pack</Heading>
        <Desc>
          Drop a norm pack folder here (<code>pack.json</code>, <code>docs/</code>, <code>tasks/</code>) or choose it with the
          button. It is added to the norm packs above.
        </Desc>
        <Button onClick={() => folderInput.current?.click()} disabled={off}>
          <FolderUp size={16} /> Choose folder
        </Button>
        <Hidden type="file" multiple ref={(el) => { folderInput.current = el; pickFolder(el); }} onChange={onInput} disabled={off} aria-label="Choose a norm pack folder" tabIndex={-1} />
      </Zone>

      {staged.length > 0 && (
        <Staged>
          <StagedHeader>
            <span>Files chosen: {staged.length}</span>
            <LinkBtn onClick={() => setStaged([])} disabled={off}>
              Clear
            </LinkBtn>
          </StagedHeader>
          <List>
            {staged.map((f, i) => (
              <Row key={pathOf(f)}>
                <FileText size={14} />
                <span className="name" title={pathOf(f)}>
                  {pathOf(f)}
                </span>
                <span className="size">{formatSize(f.size)}</span>
                <IconBtn onClick={() => setStaged((s) => s.filter((_, j) => j !== i))} disabled={off} aria-label={`Remove ${pathOf(f)}`}>
                  <X size={14} />
                </IconBtn>
              </Row>
            ))}
          </List>
          <Footer>
            {error && <ErrorText role="alert">The norm pack could not be uploaded: {error}</ErrorText>}
            <Button variant="primary" onClick={upload} disabled={off}>
              <Upload size={16} /> {busy ? 'Uploading…' : 'Upload norm pack'}
            </Button>
          </Footer>
        </Staged>
      )}
    </div>
  );
}
