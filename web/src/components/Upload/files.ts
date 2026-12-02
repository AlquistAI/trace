/** Helpers for picking the files of a norm pack folder from an input or a drop. */

/** Hidden files (.DS_Store, .git/…) and office lock files: dropped silently, never shown or uploaded. */
export function isJunk(path: string): boolean {
  return path.split('/').some((part) => part.startsWith('.') || part.startsWith('~$'));
}

/** Where a file sits in the chosen folder, the folder's own name first (as the backend expects it). */
export const pathOf = (file: File) => file.webkitRelativePath || file.name;

function readEntries(reader: FileSystemDirectoryReader): Promise<FileSystemEntry[]> {
  return new Promise((resolve) => reader.readEntries(resolve, () => resolve([])));
}

/** The files under a dropped entry, each renamed to its path (a dropped file has no webkitRelativePath). */
async function filesFromEntry(entry: FileSystemEntry): Promise<File[]> {
  if (entry.isFile) {
    return new Promise((resolve) =>
      (entry as FileSystemFileEntry).file(
        (f) => resolve([new File([f], entry.fullPath.replace(/^\//, ''), { type: f.type, lastModified: f.lastModified })]),
        () => resolve([]),
      ),
    );
  }
  if (entry.isDirectory) {
    const reader = (entry as FileSystemDirectoryEntry).createReader();
    const out: File[] = [];
    // readEntries returns batches (at most ~100 in Chrome) until an empty one
    for (;;) {
      const batch = await readEntries(reader);
      if (batch.length === 0) break;
      for (const child of batch) out.push(...(await filesFromEntry(child)));
    }
    return out;
  }
  return [];
}

/** The files of a drop. Entries must be taken synchronously, before any await. */
export async function filesFromDrop(dt: DataTransfer): Promise<File[]> {
  const entries: FileSystemEntry[] = [];
  for (const item of Array.from(dt.items ?? [])) {
    const entry = item.kind === 'file' ? item.webkitGetAsEntry?.() : null;
    if (entry) entries.push(entry);
  }
  if (entries.length === 0) return Array.from(dt.files ?? []);
  const files: File[] = [];
  for (const e of entries) files.push(...(await filesFromEntry(e)));
  return files;
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} kB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
