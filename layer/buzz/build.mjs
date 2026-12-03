// Build a relocatable distribution. Only install.py turns it into a Buzz folder.
import { lstat, mkdir, mkdtemp, readFile, realpath, rename, rm, writeFile } from "node:fs/promises";
import { dirname, isAbsolute, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { rolldown } from "rolldown";
import { parseSync, Visitor } from "rolldown/utils";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "../..");
const entryName = "layer/buzz/plugin.js";
const modules = [entryName, "layer/buzz/controller.js", "layer/buzz/briefing.js",
  "layer/buzz/styles.js", "field/engine.js", "field/adapter.js", "field/styles.js"];
const runtime = ["layer/buzz/command.py", "layer/buzz/native.py", "layer/thou_host/__init__.py",
  "layer/thou_host/forgotten.py", "layer/thou_host/formats.py", "layer/thou_host/host.py",
  "layer/thou_host/said.py", "layer/thou_host/storefs.py"];
const fileLimit = 8 * 1024 * 1024;

async function source(root, name) {
  const path = join(root, name);
  const parents = [];
  for (let parent = dirname(path); parent !== root; parent = dirname(parent)) parents.unshift(parent);
  for (const parent of parents) {
    if (!(await lstat(parent)).isDirectory()) throw new Error(`Not a source directory: ${relative(root, parent)}`);
  }
  const info = await lstat(path);
  if (!info.isFile() || info.size > fileLimit) throw new Error(`Not a bounded regular source file: ${name}`);
  return readFile(path);
}

function checkModule(name, code, output = false) {
  const parsed = parseSync(name, code, { sourceType: "module" });
  if (parsed.errors.length) throw new Error(`Invalid ESM: ${name}`);
  const { staticImports, staticExports, dynamicImports, importMetas } = parsed.module;
  if (dynamicImports.length || importMetas.length) {
    throw new Error(`No dynamic import or import.meta in the plugin: ${name}`);
  }
  if (output && (staticImports.length || staticExports.some(({ entries }) => entries.some((item) => item.moduleRequest)))) {
    throw new Error("Plugin output still imports a module.");
  }
  new Visitor({ Identifier(node) {
    if (node.name === "require") throw new Error(`Use ESM, not require: ${name}`);
  } }).visit(parsed.program);
}

export async function bundlePlugin(root = repo) {
  root = await realpath(root);
  const entry = join(root, entryName);
  const sources = new Map(await Promise.all(modules.map(async (name) => {
    const code = new TextDecoder("utf-8", { fatal: true }).decode(await source(root, name));
    checkModule(name, code);
    return [join(root, name), code];
  })));
  const build = await rolldown({
    input: entry,
    cwd: root,
    platform: "browser",
    onLog(level, log, handler) { handler(level === "warn" ? "error" : level, log); },
    plugins: [{
      name: "thou-buzz-single-module",
      resolveId(specifier, importer, details) {
        if (details.isEntry && specifier === entry) return entry;
        if (importer && details.kind === "import-statement" && /^\.\.?\//.test(specifier)) {
          const id = resolve(dirname(importer), specifier);
          if (sources.has(id)) return id; // Every import of a source uses the same module ID.
        }
        throw new Error(`Only the local Thou ESM modules may be imported: ${specifier}`);
      },
      load(id) { return sources.get(id); },
    }],
  });
  try {
    const { output } = await build.generate({ format: "es", file: "plugin.js", codeSplitting: false });
    const [chunk] = output;
    if (output.length !== 1 || chunk.type !== "chunk" || !chunk.isEntry || chunk.fileName !== "plugin.js"
        || chunk.imports.length || chunk.dynamicImports.length) {
      throw new Error("Buzz API v1 needs one self-contained plugin.js, with no imported modules or assets.");
    }
    if (chunk.exports.length !== 2 || !chunk.exports.includes("inject") || !chunk.exports.includes("apply")) {
      throw new Error("plugin.js must export inject and apply only.");
    }
    const included = chunk.moduleIds.filter((id) => sources.has(id));
    if (included.length !== sources.size || new Set(included).size !== sources.size) {
      throw new Error("Bundle must include each plugin source module exactly once.");
    }
    checkModule(chunk.fileName, chunk.code, true);
    if (Buffer.byteLength(chunk.code) > fileLimit) throw new Error("Plugin module exceeds 8 MiB.");
    return chunk.code;
  } finally {
    await build.close();
  }
}

async function absent(path) {
  try { await lstat(path); } catch (error) { if (error.code === "ENOENT") return; throw error; }
  throw new Error(`Build output already exists: ${path}. Choose a new --out-dir.`);
}

export async function buildDistribution({ root = repo, outDir = join(here, "dist") } = {}) {
  root = await realpath(root);
  if (!isAbsolute(outDir)) throw new Error("--out-dir must be absolute.");
  outDir = resolve(outDir);
  const parent = dirname(outDir);
  if (await realpath(parent) !== parent) throw new Error("Build output parent must not contain symlinks.");
  await absent(outDir);
  const { version } = JSON.parse(await source(root, "layer/buzz/package.json"));
  if (typeof version !== "string" || !/^\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(version)) throw new Error("Invalid distribution version.");
  const files = new Map([
    ["VERSION", `${version}\n`],
    ["plugin.js", await bundlePlugin(root)],
    ["manifest.template.json", await source(root, "layer/buzz/manifest.json")],
    ["install.py", await source(root, "layer/buzz/install.py")],
    ["README.md", await source(root, "layer/buzz/README.md")],
    ["LICENSE", await source(root, "LICENSE")],
  ]);
  for (const name of runtime) files.set(`runtime/${name}`, await source(root, name));

  const stage = await mkdtemp(join(parent, ".thou-dist-"));
  try {
    for (const [file, contents] of files) {
      const target = join(stage, file);
      await mkdir(dirname(target), { recursive: true });
      await writeFile(target, contents, { flag: "wx" });
    }
    await absent(outDir);
    await rename(stage, outDir);
  } finally {
    await rm(stage, { recursive: true, force: true });
  }
  return outDir;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const args = process.argv.slice(2);
    if (args.length && (args.length !== 2 || args[0] !== "--out-dir")) {
      throw new Error("Usage: node build.mjs [--out-dir ABSOLUTE_NEW_DIRECTORY]");
    }
    console.log(await buildDistribution({ outDir: args[1] }));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
