import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, readFile, realpath, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { buildDistribution, bundlePlugin } from "../build.mjs";
import * as plugin from "../plugin.js";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");

test("plugin.js exports inject and apply only and avoids HTML injection", async () => {
  assert.deepEqual(Object.keys(plugin).sort(), ["apply", "inject"]);
  assert.deepEqual(plugin.inject, ["react", "pages", "host", "relay", "navigation", "agents"]);
  const source = await readFile(join(repo, "layer/buzz/plugin.js"), "utf8");
  assert.equal(source.includes("innerHTML"), false);
  assert.equal(source.includes("dangerouslySetInnerHTML"), false);
});

test("apply registers the primary Thou page and disposes tools and page cleanly", () => {
  const registeredPages = [];
  const registeredTools = [];
  let pageDisposed = false;
  let toolsDisposed = 0;

  const ctx = {
    react: {
      createElement: () => null,
      useState: (init) => [typeof init === "function" ? init() : init, () => {}],
      useEffect: () => {},
      useRef: (v) => ({ current: v }),
    },
    pages: {
      register(page) {
        registeredPages.push(page);
        return () => { pageDisposed = true; };
      },
    },
    host: { run: async () => ({ ok: false }) },
    relay: { snapshot: () => ({ status: "disconnected" }), subscribe: () => () => {} },
    navigation: { open: async () => ({ status: "opened" }) },
    agents: {
      addTool(tool) {
        registeredTools.push(tool.name);
        return () => { toolsDisposed += 1; };
      },
      snapshot: () => [],
      subscribe: () => () => {},
    },
  };

  const dispose = plugin.apply(ctx);
  assert.equal(registeredPages.length, 1);
  assert.equal(registeredPages[0].id, "home");
  assert.equal(registeredPages[0].title, "Thou");
  assert.equal(registeredPages[0].primary, true);
  assert.equal(typeof registeredPages[0].component, "function");
  assert.deepEqual(registeredTools.sort(), ["thou_buzz_context", "thou_buzz_submit"]);

  dispose();
  assert.equal(pageDisposed, true);
  assert.equal(toolsDisposed, 2);
});

test("real repo bundle builds a self-contained plugin.js and installs cleanly with Python", async (t) => {
  const code = await bundlePlugin(repo);
  assert.equal(code.includes("innerHTML"), false);
  assert.equal(code.includes("dangerouslySetInnerHTML"), false);
  assert.equal(/setLineDash\(\s*\[\s*2\s*,\s*6\s*\]\s*\)/.test(code), false, "inner dashed circle must not be drawn");

  const bundled = await import(`data:text/javascript;base64,${Buffer.from(code).toString("base64")}`);
  assert.deepEqual(Object.keys(bundled).sort(), ["apply", "inject"]);
  assert.deepEqual(bundled.inject, ["react", "pages", "host", "relay", "navigation", "agents"]);

  const tmp = await mkdtemp(join(await realpath(tmpdir()), "thou-buzz-real-"));
  t.after(async () => {
    try {
      execFileSync("chmod", ["-R", "u+w", tmp]);
    } catch { /* Best-effort cleanup of read-only installed versions. */ }
    await rm(tmp, { recursive: true, force: true });
  });
  const outDir = await buildDistribution({ root: repo, outDir: join(tmp, "dist") });

  const probe = `
import json, os, subprocess, sys
from pathlib import Path
work = Path(sys.argv[1]).resolve()
bundle = Path(sys.argv[2]).resolve()
env = {**os.environ, "HOME": str(work), "ME_HOME": str(work / "env-store")}
installed = Path(subprocess.check_output(
    [sys.executable, "-I", str(bundle / "install.py"), "--app-dir", str(work / "app")],
    cwd=work, env=env, text=True, timeout=10,
).strip())
manifest = json.loads((installed / "manifest.json").read_bytes())
cmd = manifest["host"]["commands"][0]
# S1.1 default: omitting root resolves ME_HOME without creating it.
res_default = json.loads(subprocess.check_output(
    [cmd["program"], *cmd["args"]],
    cwd=work, env=env, input=json.dumps({}), text=True, timeout=10,
))
assert res_default["ok"] and res_default["data"]["root"] == str(work / "env-store") and res_default["data"]["memory"] == "absent", res_default
# Off-spec explicit override also works.
res = json.loads(subprocess.check_output(
    [cmd["program"], *cmd["args"]],
    cwd=work, env=env, input=json.dumps({"root": str(work / "public-store")}), text=True, timeout=10,
))
assert res["ok"] and res["data"]["memory"] == "absent", res
assert not (work / "env-store").exists()
assert not (work / ".me").exists()
`;
  execFileSync("python3", ["-I", "-c", probe, tmp, outDir], { timeout: 20000 });
});
