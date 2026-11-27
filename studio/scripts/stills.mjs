// Render many stills with ONE bundle and ONE browser (remotion `still` re-bundles per call).
// Usage: node scripts/stills.mjs <jobs.json>
// jobs.json: [{"composition": "ConceptExplainer", "props": "path/props.json" | {...}, "frame": 0, "output": "x.png"}]
import {bundle} from '@remotion/bundler';
import {openBrowser, renderStill, selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
// VF_PUBLIC_DIR: a plain-file mirror of public/ when OneDrive placeholders would break the bundler (pipeline/render.py).
const publicDir = process.env.VF_PUBLIC_DIR || path.join(here, '..', 'public');
const serveUrl = await bundle({entryPoint: path.join(here, '..', 'src', 'index.ts'), publicDir});
const browser = await openBrowser('chrome');
const propsCache = new Map();
const loadProps = (p) => {
  if (typeof p !== 'string') return p;
  if (!propsCache.has(p)) propsCache.set(p, JSON.parse(fs.readFileSync(p, 'utf8')));
  return propsCache.get(p);
};
try {
  for (const job of jobs) {
    const inputProps = {...loadProps(job.props), ...(job.override ?? {})};
    // 120 s, like the render retry in pipeline/render.py: under memory pressure the page misses the 30 s default
    const composition = await selectComposition({serveUrl, id: job.composition, inputProps, puppeteerInstance: browser, timeoutInMilliseconds: 120000});
    const frame = Math.min(Math.max(0, job.frame ?? 0), composition.durationInFrames - 1);
    fs.mkdirSync(path.dirname(job.output), {recursive: true});
    const jpeg = job.output.endsWith('.jpg');
    await renderStill({
      composition,
      serveUrl,
      inputProps,
      frame,
      output: job.output,
      puppeteerInstance: browser,
      timeoutInMilliseconds: 120000,
      imageFormat: jpeg ? 'jpeg' : 'png',
      ...(jpeg ? {jpegQuality: 90} : {}),
    });
    console.log(`still ${job.composition}@${frame} -> ${job.output}`);
  }
} finally {
  await browser.close({silent: true});
}
