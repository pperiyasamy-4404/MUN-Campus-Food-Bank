// Starts the demo for the browser tests (playwright.config.ts): a fresh test database,
// the built pages, and a clock at Thursday 4 pm, on port 8002 so it never meets a
// server already running on 8000. Python from backend/.venv if there is one (a laptop),
// or the one on the PATH (GitHub Actions installs the packages there).
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const backend = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'backend')
const venv = process.platform === 'win32' ? join(backend, '.venv', 'Scripts', 'python.exe') : join(backend, '.venv', 'bin', 'python')
const python = existsSync(venv) ? venv : 'python'

const demo = spawn(python, ['-m', 'app.demo'], {
  cwd: backend,
  env: { ...process.env, DEMO_PORT: process.env.DEMO_PORT ?? '8002' },
  stdio: 'inherit',
})
demo.on('exit', (code) => process.exit(code ?? 0))
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => demo.kill(signal))
