import type { ReactNode } from 'react';

/**
 * Small line-aware renderer for a Markdown norm document. Every source line that produces
 * output keeps its 1-based number in `data-line`, so citation line ranges map onto the rendered view.
 */

type Block =
  | { kind: 'heading'; line: number; level: number; text: string }
  | { kind: 'table'; line: number; rows: { line: number; cells: { text: string; span: number }[]; header: boolean }[] }
  | { kind: 'li'; line: number; indent: number; marker: string; text: string }
  | { kind: 'image'; line: number }
  | { kind: 'para'; line: number; lines: { line: number; text: string }[] };

const isSeparator = (s: string) => /^\|?[\s:|-]+\|?$/.test(s) && s.includes('-');

function splitCells(s: string): { text: string; span: number }[] {
  const raw = s
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split(/(?<!\\)\|/)
    .map((c) => c.trim());
  // converters repeat merged cells: collapse consecutive identical cells into one colSpan cell
  const out: { text: string; span: number }[] = [];
  raw.forEach((c) => {
    const last = out[out.length - 1];
    if (last && last.text === c && c !== '') last.span++;
    else out.push({ text: c, span: 1 });
  });
  return out;
}

export function parseBlocks(lines: string[]): Block[] {
  const blocks: Block[] = [];
  let para: Extract<Block, { kind: 'para' }> | null = null;
  let table: Extract<Block, { kind: 'table' }> | null = null;
  const endPara = () => (para = null);
  const endTable = () => (table = null);

  lines.forEach((raw, i) => {
    const n = i + 1;
    const s = raw.trim();
    if (!s) {
      endPara();
      endTable();
      return;
    }
    if (s.startsWith('|')) {
      endPara();
      if (isSeparator(s)) {
        if (table && table.rows.length === 1) table.rows[0].header = true;
        return;
      }
      if (!table) {
        table = { kind: 'table', line: n, rows: [] };
        blocks.push(table);
      }
      table.rows.push({ line: n, cells: splitCells(s), header: false });
      return;
    }
    endTable();
    let m: RegExpMatchArray | null;
    if ((m = s.match(/^(#{1,6})\s+(.*)$/))) {
      endPara();
      blocks.push({ kind: 'heading', line: n, level: m[1].length, text: m[2] });
    } else if (/^<!--\s*image\s*-->$/i.test(s)) {
      endPara();
      blocks.push({ kind: 'image', line: n });
    } else if (/^<!--.*-->$/.test(s)) {
      endPara();
    } else if ((m = raw.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/))) {
      endPara();
      const marker = /\d/.test(m[2]) ? m[2] : '•';
      blocks.push({ kind: 'li', line: n, indent: Math.min(4, Math.floor(m[1].length / 2)), marker, text: m[3] });
    } else {
      if (!para) {
        para = { kind: 'para', line: n, lines: [] };
        blocks.push(para);
      }
      para.lines.push({ line: n, text: s });
    }
  });
  return blocks;
}

const UNESCAPE = /\\([\\`*_{}[\]()#+\-.!|~<>])/g;
const INLINE =
  /(\*\*(.+?)\*\*)|(~~(.+?)~~)|(\[([^\]]+)\]\([^)]+\))|((?:^|(?<=[\s(„"'/]))([*_])(?=\S)(.+?)(?<=\S)\8(?=$|[\s.,;:!?)"'“/]))/;

/** Inline markdown: **bold**, *em* / _em_ (only at word boundaries), ~~strike~~, links as text, escapes. */
export function inline(text: string, key = 'i'): ReactNode[] {
  const out: ReactNode[] = [];
  let rest = text;
  let k = 0;
  while (rest) {
    const m = rest.match(INLINE);
    if (!m || m.index === undefined) {
      out.push(rest.replace(UNESCAPE, '$1'));
      break;
    }
    if (m.index > 0) out.push(rest.slice(0, m.index).replace(UNESCAPE, '$1'));
    const id = `${key}.${k++}`;
    if (m[1]) out.push(<strong key={id}>{inline(m[2], id)}</strong>);
    else if (m[3]) out.push(<s key={id}>{inline(m[4], id)}</s>);
    else if (m[5]) out.push(inline(m[6], id));
    else out.push(<em key={id}>{inline(m[9], id)}</em>);
    rest = rest.slice(m.index + m[0].length);
  }
  return out;
}

export function renderBlocks(blocks: Block[]): ReactNode {
  return blocks.map((b) => {
    let body: ReactNode;
    switch (b.kind) {
      case 'heading':
        body = (
          <div className={`md-h md-h${Math.min(b.level, 4)}`} data-line={b.line}>
            {inline(b.text)}
          </div>
        );
        break;
      case 'image':
        body = (
          <span className="md-img no-hl" data-line={b.line}>
            [image]
          </span>
        );
        break;
      case 'li':
        body = (
          <div className="md-li" data-line={b.line} style={{ paddingLeft: 18 + b.indent * 16 }}>
            <span className="md-marker no-hl">{b.marker}</span>
            {inline(b.text)}
          </div>
        );
        break;
      case 'para':
        body = (
          <p className="md-p">
            {b.lines.map((l, i) => (
              <span key={l.line} data-line={l.line}>
                {i > 0 ? ' ' : ''}
                {inline(l.text)}
              </span>
            ))}
          </p>
        );
        break;
      case 'table':
        body = (
          <div className="md-table-wrap">
            <table>
              <tbody>
                {b.rows.map((r) => (
                  <tr key={r.line} data-line={r.line} title={`line ${r.line}`}>
                    {r.cells.map((c, ci) =>
                      r.header ? (
                        <th key={ci} colSpan={c.span > 1 ? c.span : undefined}>
                          {inline(c.text)}
                        </th>
                      ) : (
                        <td key={ci} colSpan={c.span > 1 ? c.span : undefined}>
                          {inline(c.text)}
                        </td>
                      ),
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        break;
    }
    return (
      <div className="md-block" key={b.line}>
        <span className="md-ln no-hl">{b.line}</span>
        <div className="md-body">{body}</div>
      </div>
    );
  });
}
