// Capture the demo app frame by frame in headless Chromium and pipe the frames to ffmpeg.
// node capture.cjs <app/index.html> <director.js> <workdir> [fps]
// Writes <workdir>/master.mp4 (1920x1080, captions burned in by the page), poster.png,
// timeline.json (shot and caption times) and visible_text.txt (every text state shown, for the
// frame check). Needs playwright-core on NODE_PATH; CHROMIUM and FFMPEG may name the binaries.
"use strict";
const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { pathToFileURL } = require("url");

async function main() {
  const [app, director, work, fpsArg] = process.argv.slice(2);
  const fps = Number(fpsArg || 30);
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(`page error: ${e}`));
  page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text()}`); });
  await page.route((url) => url.protocol !== "file:", (route) => {
    errors.push(`network request blocked: ${route.request().url()}`);
    return route.abort();
  });
  await page.goto(`${pathToFileURL(path.resolve(app)).href}?capture=1`);
  await page.addScriptTag({ path: path.resolve(director) });
  const info = await page.evaluate(() => {
    const d = window.DIRECTOR;
    return { total: d.total, shots: d.shots, poster: d.poster, cut15: d.cut15, captions: d.captions };
  });
  fs.writeFileSync(path.join(work, "timeline.json"), JSON.stringify(info, null, 1));

  const ff = spawn(process.env.FFMPEG || "ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe",
    "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-", "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p",
    "-c:v", "libx264", "-preset", "veryfast",
    "-crf", "12", "-pix_fmt", "yuv420p", path.join(work, "master.mp4")], { stdio: ["pipe", "inherit", "inherit"] });
  const closed = new Promise((ok, fail) => ff.on("close", (c) => (c === 0 ? ok() : fail(new Error(`ffmpeg exited ${c}`)))));
  const texts = new Map();
  const frames = Math.round(info.total * fps);
  let prev = null, shot = null, unique = 0;
  for (let f = 0; f < frames; f++) {
    const t = f / fps;
    const key = await page.evaluate((x) => window.DIRECTOR.frame(x), t);
    if (key !== prev) {
      shot = await page.screenshot({ type: "jpeg", quality: 95 });
      const coarse = JSON.stringify(JSON.parse(key).slice(0, 4).concat(JSON.parse(key).slice(7, 10)));
      if (!texts.has(coarse)) texts.set(coarse, { t, text: await visibleText(page) });
      prev = key; unique++;
    }
    if (!ff.stdin.write(shot)) await new Promise((ok) => ff.stdin.once("drain", ok));
    if (f % (fps * 10) === 0) process.stdout.write(`  frame ${f}/${frames}\n`);
  }
  ff.stdin.end();
  await closed;
  await page.evaluate((x) => window.DIRECTOR.frame(x), info.poster);
  await page.screenshot({ path: path.join(work, "poster.png") });
  const dump = [...texts.values()].map((v) => `=== t=${v.t.toFixed(2)}s\n${v.text}`).join("\n");
  fs.writeFileSync(path.join(work, "visible_text.txt"), dump);
  await browser.close();
  console.log(`  ${frames} frames, ${unique} distinct, ${info.total} s`);
  if (errors.length) { console.error(errors.join("\n")); process.exit(1); }
}

// Text on screen: the page, the report inside its shadow root, and the caption.
function visibleText(page) {
  return page.evaluate(() => {
    const doc = document.getElementById("doc");
    const inner = doc && doc.shadowRoot && doc.offsetParent ? doc.shadowRoot.textContent : "";
    return `${document.body.innerText}\n${inner}`;
  });
}

main().catch((e) => { console.error(e); process.exit(1); });
