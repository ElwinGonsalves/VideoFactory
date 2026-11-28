// Kiro command hooks run `node scripts/hook_run.mjs <script.py> [args]`: find the project's Python and run the
// script with it, from a fresh clone, a git worktree (no .venv of its own) or macOS/Linux. Stdin (Kiro's event
// JSON), stdout, stderr and the exit code pass straight through. Before setup it prints one line and exits 0.
import {spawnSync} from 'node:child_process';
import {existsSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const venv = (dir) => [join(dir, '.venv', 'Scripts', 'python.exe'), join(dir, '.venv', 'bin', 'python')];

function mainCheckout() {
  // a git worktree shares the main checkout's .git; the main checkout holds the .venv
  const r = spawnSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'], {cwd: root, encoding: 'utf8'});
  return r.status === 0 && r.stdout.trim() ? dirname(r.stdout.trim()) : null;
}

function findPython() {
  const main = mainCheckout();
  for (const p of [...venv(root), ...(main ? venv(main) : [])]) if (existsSync(p)) return p;
  for (const p of [process.env.VF_PYTHON, 'python3', 'python']) {
    // a real 3.10+ only: on Windows `python` can be the Microsoft Store stub, which exits non-zero
    if (p && spawnSync(p, ['-c', 'import sys; sys.exit(sys.version_info < (3, 10))'], {stdio: 'ignore'}).status === 0) return p;
  }
  return null;
}

const python = findPython();
if (!python) {
  console.log('video-factory hook: no Python found, run start.ps1 (or scripts/bootstrap.py) first');
  process.exit(0);
}
const run = spawnSync(python, process.argv.slice(2), {cwd: root, stdio: 'inherit'});
process.exit(run.status ?? 1);
