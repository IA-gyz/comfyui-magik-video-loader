// P2: assert the JS VIDEO_FILE_RE in index.js matches the Python VIDEO_EXTS set.
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const packRoot = join(__dirname, '..');

// Read the Python set.
const pySource = readFileSync(join(packRoot, '_video_helpers.py'), 'utf8');
const match = pySource.match(/VIDEO_EXTS\s*=\s*\{([^}]+)\}/);
if (!match) throw new Error('Could not find VIDEO_EXTS in _video_helpers.py');
const pyExts = new Set(
  match[1].split(',').map(s => s.trim().replace(/["']/g, '')).filter(Boolean)
);

// Read the JS regex from index.js.
const jsSource = readFileSync(join(packRoot, 'js/load_video/index.js'), 'utf8');
const reMatch = jsSource.match(/VIDEO_FILE_RE\s*=\s*\/\\\.\(([^)]+)\)\$/i);
if (!reMatch) throw new Error('Could not find VIDEO_FILE_RE in index.js');
const jsExts = new Set(reMatch[1].split('|').map(s => s.trim().toLowerCase()));

// Compare.
const missing = [...pyExts].filter(e => !jsExts.has(e));
const extra = [...jsExts].filter(e => !pyExts.has(e));
if (missing.length || extra.length) {
  console.error('VIDEO_EXTS mismatch:');
  if (missing.length) console.error('  In Python but not JS:', missing);
  if (extra.length) console.error('  In JS but not Python:', extra);
  process.exit(1);
}
console.log(`Passed extension sync: ${pyExts.size} extensions match between Python and JS.`);