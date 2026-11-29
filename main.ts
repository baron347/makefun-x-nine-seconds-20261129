// Nine seconds before the deadline — entrypoint (Node 22, standard library only).
// The entry itself is the video posted on X. This program hands the gate the
// post's address: it reads POST.json from the bot directory, checks that it
// names an X status, makes sure the video file sits beside it, and writes the
// post file byte-for-byte into the output directory, where the gate reads it.
// A placeholder address still passes through here — the gate, not this
// program, refuses a post that does not exist yet.
//
//   mkdir -p out && MAKEFUN_BOT_DIR=. MAKEFUN_OUTPUT_DIR=out node main.ts

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const botDir = process.env.MAKEFUN_BOT_DIR ?? '/bot';
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? '/output';
const videoName = 'nine-seconds-final.mp4';
const postName = 'POST.json';

function die(message: string): never {
  console.error(`main.ts: ${message}`);
  process.exit(1);
}

function readPost(): { bytes: Buffer; url: string } {
  const path = join(botDir, postName);
  let bytes: Buffer;
  try {
    bytes = readFileSync(path);
  } catch (err) {
    die(`cannot read ${path}: ${(err as Error).message}`);
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(bytes.toString('utf8'));
  } catch {
    die(`${path} is not valid JSON`);
  }
  const url = (parsed as { url?: unknown }).url;
  const ok = typeof url === 'string'
    && /^https:\/\/(x\.com|twitter\.com)\/[^/]+\/status\/[^/]+$/.test(url);
  if (!ok) {
    die(`${path} must name an X status URL, got: ${JSON.stringify(url)}`);
  }
  return { bytes, url: url as string };
}

function main(): void {
  const { bytes, url } = readPost();
  const videoPath = join(botDir, videoName);
  if (!existsSync(videoPath)) {
    console.error(`main.ts: warning: ${videoName} not found beside ${postName}; handing the post over anyway`);
  }
  mkdirSync(outDir, { recursive: true });
  const dest = join(outDir, postName);
  writeFileSync(dest, bytes);
  const written = readFileSync(dest);
  if (!written.equals(bytes)) {
    die(`${dest} does not match ${postName}; refusing to hand over a corrupt copy`);
  }
  console.log(`${postName} -> ${dest} (${bytes.length} bytes)`);
  console.log(`post: ${url}`);
  if (url.includes('<')) {
    console.error('main.ts: warning: the post address still holds a placeholder (<handle> / <id>); the gate will refuse it until POST.json names the real post');
  }
}

main();
