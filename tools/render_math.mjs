import { readFileSync } from 'node:fs';
import katex from 'katex';

const document = JSON.parse(readFileSync(0, 'utf8'));

function render(node) {
  if (Array.isArray(node)) return node.map(render);
  if (node === null || typeof node !== 'object') return node;
  if (node.t === 'Math') {
    const [{ t: mode }, latex] = node.c;
    const displayMode = mode === 'DisplayMath';
    const math = katex.renderToString(latex, {
      displayMode,
      output: 'htmlAndMathml',
      throwOnError: true,
      strict: 'error',
    });
    const html = displayMode
      ? `<span class="math-display" role="region" aria-label="Displayed equation" tabindex="0">${math}</span>`
      : math;
    return { t: 'RawInline', c: ['html', html] };
  }
  if (['RawInline', 'RawBlock'].includes(node.t) && ['latex', 'tex'].includes(node.c[0])) {
    // Printed stretch and spacing commands have inline equivalents on the web.
    const command = node.c[1].trim();
    if (command === '\\hfill') return { t: 'Space' };
    if (command === '\\quad') return { t: 'Str', c: '\u2003' };
    if (command === '\\qquad') return { t: 'Str', c: '\u2003\u2003' };
    throw new Error(`Unsupported LaTeX: ${node.c[1]}`);
  }
  return Object.fromEntries(Object.entries(node).map(([key, value]) => [key, render(value)]));
}

try {
  process.stdout.write(JSON.stringify(render(document)));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
