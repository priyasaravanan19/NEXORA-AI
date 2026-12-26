import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const repoRoot = process.cwd();
const backendDir = path.join(repoRoot, "backend");
const tmpDir = path.join(repoRoot, ".tmp-fe-tests");
fs.mkdirSync(tmpDir, { recursive: true });

function killTree(pid) {
  if (!pid) return;
  try {
    spawnSync("taskkill", ["/PID", String(pid), "/T", "/F"], {
      stdio: "ignore",
      windowsHide: true,
    });
  } catch {
    // Ignore already exited processes
  }
}

async function waitForHttp(url, timeoutMs, proc, name, logs) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (proc.exitCode !== null) {
      throw new Error(
        `${name} exited early (code ${proc.exitCode}). Logs:\n${logs.join("")}`
      );
    }
    try {
      const resp = await fetch(url);
      if (resp.ok) return;
    } catch {
      // Retry until ready
    }
    await new Promise((r) => setTimeout(r, 750));
  }
  throw new Error(
    `${name} did not become ready within ${timeoutMs}ms. Logs:\n${logs.join("")}`
  );
}

async function main() {
  // 1. Compile TypeScript client helpers
  const tscRes = spawnSync(
    "cmd.exe",
    [
      "/d",
      "/c",
      "npx tsc --module commonjs --moduleResolution node --rootDir src --target es2022 --esModuleInterop --outDir .tmp-fe-tests src/lib/types.ts src/lib/apiClient.ts",
    ],
    { cwd: repoRoot, stdio: "inherit", windowsHide: true }
  );
  if (tscRes.status !== 0) {
    process.exit(tscRes.status || 1);
  }

  const beLogs = [];
  const feLogs = [];

  const pythonExe = path.join(backendDir, "venv", "Scripts", "python.exe");
  const beCmdFile = path.join(tmpDir, "start_be.cmd");
  fs.writeFileSync(
    beCmdFile,
    `@echo off\r\n"${pythonExe}" -u -m uvicorn app.main:app --host 127.0.0.1 --port 8000\r\n`
  );

  const beProc = spawn("cmd.exe", ["/d", "/c", beCmdFile], {
    cwd: backendDir,
    stdio: ["ignore", "pipe", "pipe"],
    env: { ...process.env, PYTHONUNBUFFERED: "1" },
    windowsHide: true,
  });
  beProc.stdout.on("data", (d) => beLogs.push(d.toString()));
  beProc.stderr.on("data", (d) => beLogs.push(d.toString()));

  const nextBin = path.join(repoRoot, "node_modules", "next", "dist", "bin", "next");
  const feProc = spawn(
    process.execPath,
    [nextBin, "start", "-H", "127.0.0.1", "-p", "3000"],
    {
      cwd: repoRoot,
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    }
  );
  feProc.stdout.on("data", (d) => feLogs.push(d.toString()));
  feProc.stderr.on("data", (d) => feLogs.push(d.toString()));

  let testExitCode = 1;
  try {
    await Promise.all([
      waitForHttp(
        "http://127.0.0.1:8000/api/health?check_db=true",
        60000,
        beProc,
        "FastAPI backend",
        beLogs
      ),
      waitForHttp(
        "http://127.0.0.1:3000/login",
        45000,
        feProc,
        "Next.js frontend",
        feLogs
      ),
    ]);

    const testRun = spawnSync(
      process.execPath,
      ["--test", "tests/frontend/live_fullstack.test.mjs"],
      { cwd: repoRoot, stdio: "inherit", windowsHide: true }
    );
    testExitCode = testRun.status ?? 1;
  } finally {
    killTree(beProc.pid);
    killTree(feProc.pid);
  }

  process.exit(testExitCode);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
