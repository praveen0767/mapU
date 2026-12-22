import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

function extractKeys(filePath) {
  const content = readFileSync(filePath, 'utf8');
  const keys = new Map();
  const re = /^\s*'([^']+)'\s*:\s*(?:'((?:\\'|[^'])*)'|"((?:\\"|[^"])*)")/gm;
  let m;
  while ((m = re.exec(content)) !== null) {
    keys.set(m[1], (m[2] ?? m[3] ?? '').trim());
  }
  return keys;
}

const scriptDir = dirname(fileURLToPath(import.meta.url));
const baseDir = resolve(scriptDir, '../src/i18n/locales');
const enKeys = extractKeys(resolve(baseDir, 'en.ts'));
const kokKeys = extractKeys(resolve(baseDir, 'kok.ts'));
const hiKeys = extractKeys(resolve(baseDir, 'hi.ts'));

let errors = 0;
let fallbackLeakage = 0;
const allowIdentical = new Set(['app.title', 'gappa.name']);

for (const [name, dict] of [
  ['kok', kokKeys],
  ['hi', hiKeys],
]) {
  for (const [k, enVal] of enKeys.entries()) {
    if (!dict.has(k)) {
      console.error(`Missing key in ${name}: ${k}`);
      errors++;
    } else if (!dict.get(k)) {
      console.error(`Empty translation in ${name}: ${k}`);
      errors++;
    } else if (!allowIdentical.has(k) && dict.get(k) === enVal) {
      console.warn(`Potential English fallback leakage in ${name}: ${k}`);
      fallbackLeakage++;
    }
  }
  for (const k of dict.keys()) {
    if (!enKeys.has(k)) {
      console.error(`Unexpected extra key in ${name}: ${k}`);
      errors++;
    }
  }
}

const MIN_REQUIRED_KEYS = 150;
if (enKeys.size < MIN_REQUIRED_KEYS) {
  console.error(`Expected at least ${MIN_REQUIRED_KEYS} i18n keys, found ${enKeys.size}.`);
  errors++;
}
if (fallbackLeakage > 0) {
  console.error(`English fallback leakage detected (${fallbackLeakage} key(s)).`);
  errors++;
}
if (errors > 0) {
  console.error(`i18n validation failed with ${errors} error(s).`);
  process.exit(1);
}
console.log(
  `PASS: i18n validation complete. en=${enKeys.size}, kok=${kokKeys.size}, hi=${hiKeys.size} keys (100% parity, fallback_leakage=${fallbackLeakage}).`
);
