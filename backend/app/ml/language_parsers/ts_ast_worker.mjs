import readline from 'node:readline';
import { pathToFileURL } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';

function findParseAstModule(explicitPath) {
  if (explicitPath && fs.existsSync(explicitPath)) {
    return explicitPath;
  }
  const repoRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '../../../../..');
  const pnpmDir = path.join(repoRoot, 'frontend', 'node_modules', '.pnpm');
  if (fs.existsSync(pnpmDir)) {
    const dirs = fs.readdirSync(pnpmDir).filter((d) => d.startsWith('rolldown@'));
    for (const d of dirs) {
      const candidate = path.join(pnpmDir, d, 'node_modules', 'rolldown', 'dist', 'parse-ast-index.mjs');
      if (fs.existsSync(candidate)) {
        return candidate;
      }
    }
  }
  throw new Error('Could not locate rolldown parse-ast-index.mjs in frontend/node_modules');
}

const argIdx = process.argv.indexOf('--parser-module');
const explicitModule = argIdx >= 0 ? process.argv[argIdx + 1] : null;
const modPath = findParseAstModule(explicitModule);
const { parseAst } = await import(pathToFileURL(modPath).href);

const NESTING_TYPES = new Set([
  'FunctionDeclaration',
  'FunctionExpression',
  'ArrowFunctionExpression',
  'ClassDeclaration',
  'ClassExpression',
  'IfStatement',
  'SwitchStatement',
  'ForStatement',
  'ForInStatement',
  'ForOfStatement',
  'WhileStatement',
  'DoWhileStatement',
  'TryStatement',
  'CatchClause',
]);

const FUNCTION_TYPES = new Set([
  'FunctionDeclaration',
  'FunctionExpression',
  'ArrowFunctionExpression',
]);

const CLASS_TYPES = new Set(['ClassDeclaration', 'ClassExpression']);
const LOOP_TYPES = new Set([
  'ForStatement',
  'ForInStatement',
  'ForOfStatement',
  'WhileStatement',
  'DoWhileStatement',
]);

function resolveLangOption(filename, language) {
  const lower = (filename || '').toLowerCase();
  if (lower.endsWith('.tsx')) return { lang: 'tsx', jsx: true };
  if (lower.endsWith('.ts') || lower.endsWith('.mts') || lower.endsWith('.cts') || lower.endsWith('.d.ts')) {
    return { lang: 'ts', jsx: false };
  }
  if (lower.endsWith('.jsx')) return { lang: 'jsx', jsx: true };
  if (lower.endsWith('.js') || lower.endsWith('.mjs') || lower.endsWith('.cjs')) {
    return { lang: 'js', jsx: true };
  }
  if (language === 'TypeScript') return { lang: 'ts', jsx: false };
  return { lang: 'js', jsx: true };
}

function buildLineStarts(code) {
  const starts = [0];
  for (let i = 0; i < code.length; i += 1) {
    if (code.charCodeAt(i) === 10) {
      starts.push(i + 1);
    }
  }
  return starts;
}

function lineForOffset(starts, offset) {
  let lo = 0;
  let hi = starts.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (starts[mid] <= offset) {
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return hi + 1;
}

function extractMetrics(ast, code) {
  let functionCount = 0;
  let classCount = 0;
  const functionLengths = [];
  let conditionalCount = 0;
  let loopCount = 0;
  let exceptionCount = 0;
  let importCount = 0;
  let returnCount = 0;
  let decisionPoints = 0;
  let maxDepth = 0;

  const lineStarts = buildLineStarts(code);

  function visit(node, depth) {
    if (!node || typeof node !== 'object') return;
    const t = node.type;
    let nextDepth = depth;
    if (typeof t === 'string') {
      if (NESTING_TYPES.has(t)) {
        nextDepth = depth + 1;
        if (nextDepth > maxDepth) {
          maxDepth = nextDepth;
        }
      }
      if (FUNCTION_TYPES.has(t)) {
        functionCount += 1;
        if (typeof node.start === 'number' && typeof node.end === 'number' && node.end >= node.start) {
          const sl = lineForOffset(lineStarts, node.start);
          const el = lineForOffset(lineStarts, Math.max(node.start, node.end - 1));
          functionLengths.push(Math.max(1, el - sl + 1));
        }
      } else if (CLASS_TYPES.has(t)) {
        classCount += 1;
      } else if (t === 'IfStatement' || t === 'ConditionalExpression' || t === 'SwitchStatement') {
        conditionalCount += 1;
        if (t !== 'SwitchStatement') {
          decisionPoints += 1;
        }
      } else if (t === 'SwitchCase' && node.test !== null) {
        decisionPoints += 1;
      } else if (LOOP_TYPES.has(t)) {
        loopCount += 1;
        decisionPoints += 1;
      } else if (t === 'TryStatement' || t === 'CatchClause' || t === 'ThrowStatement') {
        exceptionCount += 1;
        if (t === 'CatchClause') {
          decisionPoints += 1;
        }
      } else if (t === 'ImportDeclaration' || t === 'ImportExpression') {
        importCount += 1;
      } else if (t === 'ReturnStatement' || t === 'YieldExpression') {
        returnCount += 1;
      } else if (t === 'LogicalExpression' && (node.operator === '&&' || node.operator === '||' || node.operator === '??')) {
        decisionPoints += 1;
      }
    }

    for (const key of Object.keys(node)) {
      if (key === 'loc' || key === 'start' || key === 'end' || key === 'raw') continue;
      const val = node[key];
      if (Array.isArray(val)) {
        for (const item of val) {
          if (item && typeof item === 'object' && typeof item.type === 'string') {
            visit(item, nextDepth);
          }
        }
      } else if (val && typeof val === 'object' && typeof val.type === 'string') {
        visit(val, nextDepth);
      }
    }
  }

  visit(ast, 0);

  let loc = 0;
  for (const ln of code.split(/\r?\n/)) {
    if (ln.trim().length > 0) loc += 1;
  }

  return {
    loc,
    function_count: functionCount,
    class_count: classCount,
    max_nesting_depth: maxDepth,
    function_lengths: functionLengths,
    conditional_count: conditionalCount,
    loop_count: loopCount,
    exception_handling_count: exceptionCount,
    import_count: importCount,
    return_count: returnCount,
    cyclomatic_complexity: 1 + decisionPoints,
  };
}

const rl = readline.createInterface({
  input: process.stdin,
  crlfDelay: Infinity,
});

rl.on('line', (line) => {
  if (!line || !line.trim()) return;
  let req;
  try {
    req = JSON.parse(line);
  } catch (err) {
    process.stdout.write(`${JSON.stringify({ id: null, ok: false, status: 'parse_error', error: 'Invalid IPC JSON' })}\n`);
    return;
  }

  if (req.ping) {
    process.stdout.write(`${JSON.stringify({ id: req.id ?? 0, ok: true, pong: true })}\n`);
    return;
  }

  const code = typeof req.code === 'string' ? req.code : '';
  const filename = typeof req.filename === 'string' ? req.filename : 'module.ts';
  const language = typeof req.language === 'string' ? req.language : 'TypeScript';
  const opts = resolveLangOption(filename, language);

  try {
    let ast;
    try {
      ast = parseAst(code, opts, filename);
    } catch (firstErr) {
      // Allow TSX/JSX fallback only when filename lacked jsx suffix but language matches JSX-capable extensionless script
      if (!opts.jsx && (filename.endsWith('.ts') || filename.endsWith('.js'))) {
        throw firstErr;
      }
      throw firstErr;
    }
    const metrics = extractMetrics(ast, code);
    process.stdout.write(`${JSON.stringify({ id: req.id, ok: true, status: 'parsed', metrics })}\n`);
  } catch (parseErr) {
    const msg = parseErr && parseErr.message ? String(parseErr.message).split('\n')[0] : 'Syntax parse failed';
    process.stdout.write(`${JSON.stringify({ id: req.id, ok: false, status: 'parse_error', error: msg })}\n`);
  }
});
