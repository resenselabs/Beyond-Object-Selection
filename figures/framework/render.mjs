import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { instance } from '@viz-js/viz';
import { Resvg } from '@resvg/resvg-js';

const root = new URL('.', import.meta.url);
const source = await readFile(new URL('hybrid_framework_v6.dot', root), 'utf8');
const viz = await instance();
const svg = viz.renderString(source, { engine: 'nop2', format: 'svg' });
await writeFile(new URL('hybrid_framework_v6.svg', root), svg);
const png = new Resvg(svg, {
  background: '#ffffff', fitTo: { mode: 'width', value: 2400 },
  font: { defaultFontFamily: 'Arial', loadSystemFonts: true },
}).render().asPng();
await writeFile(new URL('hybrid_framework_v6.png', root), png);
const graph = viz.renderJSON(source, { engine: 'nop2' });
await writeFile(new URL('layout.json', root), JSON.stringify(graph, null, 2) + '\n');
const visible = graph.objects.filter(x => x.name && !x.name.startsWith('%'));
const ids = new Set(visible.map(x => x.name));
for (const name of ['state','llm','controller','rejected','executed','record']) {
  if (!ids.has(name)) throw new Error(`Missing node ${name}`);
}
console.log(JSON.stringify({ renderer: '@viz-js/viz 3.31.0', graphviz: viz.graphvizVersion,
  rasterizer: '@resvg/resvg-js 2.6.2', output: fileURLToPath(root),
  nodes: ids.size, svg_bytes: Buffer.byteLength(svg), png_bytes: png.length }));
