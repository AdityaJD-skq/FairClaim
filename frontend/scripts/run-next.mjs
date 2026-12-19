import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, "..");
const nextBin = path.join(frontendDir, "node_modules", "next", "dist", "bin", "next");
const wasmDir = path.join(frontendDir, "node_modules", "@next", "swc-wasm-nodejs");

const env = { ...process.env };
if (
  process.platform === "win32" &&
  existsSync(path.join(wasmDir, "wasm.js")) &&
  !env.NEXT_DISABLE_SWC_WASM
) {
  env.NEXT_TEST_WASM = "1";
  env.NEXT_TEST_WASM_DIR = wasmDir;
}

const child = spawn(process.execPath, [nextBin, ...process.argv.slice(2)], {
  cwd: frontendDir,
  env,
  stdio: "inherit",
});

child.on("exit", (code) => process.exit(code ?? 0));
