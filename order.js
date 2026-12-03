import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {existsSync} from 'node:fs';

const localPython = fileURLToPath(new URL(process.platform === 'win32'
  ? './.venv/Scripts/python.exe' : './.venv/bin/python', import.meta.url));
const python = process.env.PYTHON ?? (existsSync(localPython) ? localPython : 'python');
const result = spawnSync(python, [fileURLToPath(new URL('./order.py', import.meta.url)), ...process.argv.slice(2)], {stdio: 'inherit'});
if (result.error) console.error(result.error.message);
process.exit(result.status ?? 1);
