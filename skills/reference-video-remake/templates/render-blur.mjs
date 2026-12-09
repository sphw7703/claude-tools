// Motion-blur render through the HyperFrames producer (hyperframes is pinned in package.json).
// The `hyperframes render` CLI does not expose the engine's sub-frame motion blur, so this script builds the
// render job the CLI builds and adds it: N samples per frame over a 180° shutter centred on the frame,
// averaged in float. One Chrome worker per CPU thread, Chrome draws on the GPU, H.264 encodes on the GPU.
//
//   node render-blur.mjs                    -> renders/final.mp4
//   node render-blur.mjs --test 8.5 1       -> renders/test.mp4 (1 s starting at 8.5 s)
//   options: --workers N  --samples N  --no-gpu-encode  --no-browser-gpu  --out PATH
import { readFileSync, readdirSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { cpus } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const projectDir = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const flag = (name) => args.includes(name);
const value = (name, fallback) => { const i = args.indexOf(name); return i >= 0 && args[i + 1] !== undefined ? args[i + 1] : fallback; };

const workers = Number(value("--workers", cpus().length));
const samples = Number(value("--samples", 16));
const gpuEncode = !flag("--no-gpu-encode");
const browserGpu = flag("--no-browser-gpu") ? "software" : "hardware";
const testAt = flag("--test") ? Number(args[args.indexOf("--test") + 1]) : null;
const testLen = flag("--test") ? Number(args[args.indexOf("--test") + 2] || 1) : null;

const indexHtml = readFileSync(join(projectDir, "index.html"), "utf8");
const attr = (name) => Number((indexHtml.match(new RegExp(`id="root"[^>]*${name}="([0-9.]+)"`)) || [])[1]);
const fps = attr("data-fps") || 30;
const duration = attr("data-duration");

let entryFile = "index.html";
if (testAt !== null) {
  // A short copy of the film starting at `testAt`; the page reads window.FILM_OFFSET so cuts and holds line up.
  const html = indexHtml
    .replace(new RegExp(`data-duration="${duration}"`, "g"), `data-duration="${testLen}"`)
    .replace(/const DURATION = [0-9.]+;/, `const DURATION = ${testLen};`)
    .replace("<head>", `<head>\n<script>window.FILM_OFFSET = ${testAt};</script>`);
  entryFile = "test-render.html";
  writeFileSync(join(projectDir, entryFile), html);
}

const outputPath = resolve(projectDir, value("--out", testAt !== null ? "renders/test.mp4" : "renders/final.mp4"));
mkdirSync(dirname(outputPath), { recursive: true });

// The producer ships as a hashed chunk; find the one that exports createRenderJob.
const dist = join(projectDir, "node_modules", "hyperframes", "dist");
const producerFile = readdirSync(dist).filter((f) => /^src-.*\.js$/.test(f))
  .find((f) => /createRenderJob,/.test(readFileSync(join(dist, f), "utf8").slice(-6000)));
if (!producerFile) throw new Error("HyperFrames producer not found: run npm install in the project");
const producer = await import(pathToFileURL(join(dist, producerFile)).href);

const logger = producer.createConsoleLogger?.("info") ?? producer.defaultLogger;
const engineConfig = producer.resolveConfig({ browserGpuMode: browserGpu, forceScreenshot: true });
const request = producer.createRenderRequest({
  projectDir, outputPath, engineConfig,
  options: {
    fps: { num: fps, den: 1 }, quality: "standard", format: "mp4", crf: 16,
    workers, useGpu: gpuEncode, entryFile, strictness: "best-effort",
  },
});
const config = producer.renderConfigFromRequest(request, { logger });
if (samples > 1) config.motionBlur = { samplesPerFrame: samples, shutterAngle: 180, shutterPhase: -90, blend: "srgb" };
const job = producer.createRenderJob(config);

console.log(`[render-blur] ${entryFile} -> ${outputPath}`);
console.log(`[render-blur] fps=${fps} workers=${workers} samples=${samples} browserGpu=${browserGpu} gpuEncode=${gpuEncode}`);
const started = Date.now();
let lastPct = -1;
try {
  await producer.executeRenderJob(job, projectDir, outputPath, (j, message) => {
    const pct = Math.floor(j.progress ?? 0);
    if (pct !== lastPct) { lastPct = pct; console.log(`[render-blur] ${pct}% ${message ?? ""}`); }
  });
} finally {
  if (entryFile !== "index.html") rmSync(join(projectDir, entryFile), { force: true });
}
console.log(`[render-blur] done in ${((Date.now() - started) / 1000).toFixed(1)} s -> ${outputPath}`);
