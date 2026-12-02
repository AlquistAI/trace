/**
 * Rego (OPA policy language, v1) for CodeMirror 6: a small stream tokenizer, enough for highlighting.
 * Token names are highlight tags (tok-keyword, tok-comment ... with classHighlighter).
 */
import { StreamLanguage, type StringStream } from '@codemirror/language';

const KEYWORDS = new Set(['package', 'import', 'as', 'default', 'else', 'not', 'some', 'every', 'in', 'contains', 'if', 'with']);
const CONSTANTS = new Set(['true', 'false']);

interface State {
  rawString: boolean; // inside a `raw string` that spans lines
}

function token(stream: StringStream, state: State): string | null {
  if (state.rawString) {
    state.rawString = !stream.skipTo('`');
    if (!state.rawString) stream.next();
    else stream.skipToEnd();
    return 'string';
  }
  if (stream.eatSpace()) return null;
  if (stream.match('#')) {
    stream.skipToEnd();
    return 'comment';
  }
  if (stream.match(/^"(?:[^"\\]|\\.)*"?/)) return 'string';
  if (stream.eat('`')) {
    state.rawString = true;
    return token(stream, state) ?? 'string';
  }
  if (stream.match(/^-?\d+(\.\d+)?([eE][+-]?\d+)?/)) return 'number';
  const word = stream.match(/^[A-Za-z_][A-Za-z0-9_]*/) as RegExpMatchArray | null;
  if (word) {
    if (KEYWORDS.has(word[0])) return 'keyword';
    if (CONSTANTS.has(word[0])) return 'bool';
    if (word[0] === 'null') return 'null';
    return 'variableName';
  }
  if (stream.match(/^(:=|==|!=|<=|>=|[=<>+\-*/%|&])/)) return 'operator';
  stream.next();
  return null;
}

export const rego = StreamLanguage.define<State>({
  name: 'rego',
  startState: () => ({ rawString: false }),
  token,
  languageData: { commentTokens: { line: '#' } },
});
