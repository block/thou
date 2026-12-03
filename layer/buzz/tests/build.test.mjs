import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { copyFile, mkdir, mkdtemp, readFile, readdir, realpath, rm, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { buildDistribution, bundlePlugin } from "../build.mjs";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const entry = `
import { branded } from "./briefing.js";
import { make } from "./controller.js";
import { style } from "./styles.js";
import { layout } from "../../field/engine.js";
export const inject = ["react", "pages"];
export function apply(ctx) {
  const result = make();
  ctx.pages.register({ title: "Thou", receipt: branded(result), labels: [result.label, style(), layout()] });
}`;
const modules = {
  "layer/buzz/plugin.js": entry,
  "layer/buzz/briefing.js": `const brandedValues = new WeakSet();
    export function brand(o) { brandedValues.add(o); return o; }
    export function branded(o) { return brandedValues.has(o); }`,
  "layer/buzz/controller.js": `import { brand } from "./briefing.js";
    const label = "controller"; export function make() { return brand({label}); }`,
  "layer/buzz/styles.js": `import { baseCss } from "../../field/styles.js";
    const label = "styles"; export function style() { return label + ":" + baseCss; }`,
  "field/engine.js": `import { frameTag } from "./adapter.js";
    const label = "engine"; export function layout() { return label + ":" + frameTag; }`,
  "field/adapter.js": `export const frameTag = "adapter";`,
  "field/styles.js": `export const baseCss = "field-css";`,
};
const payload = ["LICENSE", "layer/buzz/package.json", "layer/buzz/manifest.json", "layer/buzz/install.py",
  "layer/buzz/README.md", "layer/buzz/native.py", "layer/buzz/command.py", "layer/thou_host/__init__.py",
  "layer/thou_host/forgotten.py", "layer/thou_host/formats.py", "layer/thou_host/host.py",
  "layer/thou_host/said.py", "layer/thou_host/storefs.py"];

async function project(t) {
  const root = await mkdtemp(join(await realpath(tmpdir()), "thou-buzz-build-"));
  t.after(() => rm(root, { force: true, recursive: true }));
  for (const dir of ["layer/buzz", "field", "layer/thou_host"]) await mkdir(join(root, dir), { recursive: true });
  for (const [file, contents] of Object.entries(modules)) await writeFile(join(root, file), contents);
  for (const file of payload) await copyFile(join(repo, file), join(root, file));
  return root;
}

async function listFiles(dir) {
  const all = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) all.push(...(await listFiles(join(dir, entry.name))).map((file) => `${entry.name}/${file}`));
    else all.push(entry.name);
  }
  return all.sort();
}

test("one ESM keeps colliding bindings separate and briefing's WeakSet shared", async (t) => {
  const root = await project(t);
  const code = await bundlePlugin(root);
  assert.equal(code, await bundlePlugin(await project(t)), "output is unchanged across source paths");
  assert.ok(!code.includes(root));
  const bundled = await import(`data:text/javascript;base64,${Buffer.from(code).toString("base64")}`);
  assert.deepEqual(Object.keys(bundled), ["apply", "inject"]);
  assert.deepEqual(bundled.inject, ["react", "pages"]);
  const pages = [];
  bundled.apply({ pages: { register(page) { pages.push(page); } } });
  assert.deepEqual(pages, [{ title: "Thou", receipt: true, labels: ["controller", "styles:field-css", "engine:adapter"] }]);
});

test("build rejects host imports, assets, dynamic imports, CommonJS, and missing API exports", async (t) => {
  const root = await project(t);
  const path = join(root, "layer/buzz/plugin.js");
  await writeFile(join(root, "layer/buzz/extra.css"), "*{color:black}");
  for (const [change, error] of [
    [`import "react";\n${entry}`, /Only the local Thou ESM modules/],
    [`import "./extra.css";\n${entry}`, /Only the local Thou ESM modules/],
    [`export { foo } from "node:fs";\n${entry}`, /Only the local Thou ESM modules/],
    [`${entry}\nimport("./briefing.js");`, /No dynamic import/],
    [`${entry}\nimport(path);`, /No dynamic import/],
    [`${entry}\nnew URL("./font.woff2", import.meta.url);`, /import.meta/],
    [`${entry}\nrequire(path);`, /not require/],
    [entry.replace("export function apply", "function apply"), /export inject and apply only/],
  ]) {
    await writeFile(path, change);
    await assert.rejects(() => bundlePlugin(root), error);
  }
});

test("a symlink cannot add a source to the bundle", async (t) => {
  const root = await project(t);
  const engine = join(root, "field/engine.js");
  await rm(engine);
  await symlink(join(root, "layer/buzz/styles.js"), engine);
  await assert.rejects(() => bundlePlugin(root), /Not a bounded regular source file: field\/engine.js/);
});

test("distribution contains only the relocatable payload and never replaces an existing folder", async (t) => {
  const root = await project(t);
  const outDir = join(root, "portable build");
  await writeFile(join(root, "layer/thou_host/unrelated.py"), "# not public runtime payload\n");
  await writeFile(join(root, "layer/buzz/private.woff2"), "not an asset\n");
  assert.equal(await buildDistribution({ root, outDir }), outDir);
  assert.deepEqual(await listFiles(outDir), ["LICENSE", "README.md", "VERSION", "install.py",
    "manifest.template.json", "plugin.js", "runtime/layer/buzz/command.py", "runtime/layer/buzz/native.py",
    "runtime/layer/thou_host/__init__.py", "runtime/layer/thou_host/forgotten.py", "runtime/layer/thou_host/formats.py",
    "runtime/layer/thou_host/host.py", "runtime/layer/thou_host/said.py", "runtime/layer/thou_host/storefs.py"]);
  assert.equal(await readFile(join(outDir, "VERSION"), "utf8"), "0.1.0\n");
  const manifest = JSON.parse(await readFile(join(outDir, "manifest.template.json"), "utf8"));
  assert.equal(manifest.id, "org.block.thou");
  assert.ok(manifest.host.commands.every((command) => command.args[1] === "__THOU_COMMAND_PATH__"));
  const old = await readFile(join(outDir, "plugin.js"), "utf8");
  await assert.rejects(() => buildDistribution({ root, outDir }), /output already exists/);
  assert.equal(await readFile(join(outDir, "plugin.js"), "utf8"), old);
  assert.ok(!(await readdir(root)).some((name) => name.startsWith(".thou-dist-")));
});

test("a relocated build installs using only Python and runs the declared native command", async (t) => {
  const root = await project(t);
  const outDir = await buildDistribution({ root, outDir: join(root, "portable build") });
  const probe = `
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory(prefix="thou-buzz-package-") as temporary:
    work = Path(temporary).resolve()
    bundle = work / "relocated package"
    shutil.copytree(sys.argv[1], bundle)
    env = {**os.environ, "HOME": str(work), "ME_HOME": str(work / ".me")}
    installed = Path(subprocess.check_output([sys.executable, "-I", str(bundle / "install.py"),
        "--app-dir", str(work / "app")], cwd=work, env=env, text=True, timeout=5).strip())
    shutil.rmtree(bundle)
    manifest = json.loads((installed / "manifest.json").read_bytes())
    command = manifest["host"]["commands"][0]
    result = json.loads(subprocess.check_output([command["program"], *command["args"]], cwd=work,
        env=env, input=json.dumps({"root": str(work / "public store")}), text=True, timeout=5))
    assert result["ok"] and result["data"]["memory"] == "absent"
    assert not (work / ".me").exists() and not (work / "public store").exists()
`;
  execFileSync("python3", ["-I", "-c", probe, outDir], { timeout: 15000 });
});
