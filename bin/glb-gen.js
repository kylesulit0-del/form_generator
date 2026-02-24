#!/usr/bin/env node
'use strict';

const { spawn } = require('child_process');
const path = require('path');
const { validate } = require('../lib/validate');

// ── Usage ──────────────────────────────────────────────────────────
const exerciseName = process.argv[2];

if (!exerciseName) {
  console.error('Usage: glb-gen <exercise-name>');
  console.error('');
  console.error('Example:');
  console.error('  npx glb-gen squat');
  console.error('  npx glb-gen pushup');
  process.exit(1);
}

// ── Spawn Python orchestrator ──────────────────────────────────────
const scriptPath = path.join(__dirname, '..', 'src', 'pipeline.py');
const projectRoot = path.join(__dirname, '..');

console.log(`[glb-gen] Starting pipeline for "${exerciseName}"...\n`);

const proc = spawn('python', [scriptPath, exerciseName], {
  stdio: ['pipe', 'pipe', 'pipe'],
  env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
  cwd: projectRoot,
});

// Collect stdout to parse OUTPUT: line at the end
let stdoutBuffer = '';

proc.stdout.on('data', (data) => {
  const text = data.toString();
  stdoutBuffer += text;
  process.stdout.write(text);
});

proc.stderr.on('data', (data) => {
  process.stderr.write(data.toString());
});

proc.on('error', (err) => {
  if (err.code === 'ENOENT') {
    console.error('\n[glb-gen] Error: Python not found.');
    console.error('Ensure Python is installed and on your PATH.');
  } else {
    console.error(`\n[glb-gen] Error spawning Python: ${err.message}`);
  }
  process.exit(1);
});

proc.on('close', async (code) => {
  if (code !== 0) {
    console.error(`\n[glb-gen] Pipeline failed with exit code ${code}`);
    process.exit(code || 1);
  }

  // Parse OUTPUT: line from stdout
  const lines = stdoutBuffer.trim().split('\n');
  let glbPath = null;

  for (let i = lines.length - 1; i >= 0; i--) {
    const line = lines[i].trim();
    if (line.startsWith('OUTPUT:')) {
      glbPath = line.slice('OUTPUT:'.length).trim();
      break;
    }
  }

  if (!glbPath) {
    console.error('\n[glb-gen] Error: Could not find output file path from pipeline.');
    console.error('Expected a line starting with "OUTPUT:" in pipeline stdout.');
    process.exit(1);
  }

  // Validate the GLB file
  console.log(`\n[glb-gen] Validating ${path.basename(glbPath)}...`);

  try {
    const result = await validate(glbPath);

    if (result.valid) {
      console.log('[glb-gen] Validation passed.');
      if (result.warnings.length > 0) {
        console.log(`[glb-gen] Warnings (${result.warnings.length}):`);
        result.warnings.forEach((w) => console.log(`  - ${w}`));
      }
      console.log(`\n[glb-gen] Done! Output: ${glbPath}`);
    } else {
      console.error('[glb-gen] Validation FAILED:');
      result.errors.forEach((e) => console.error(`  - ${e}`));
      if (result.warnings.length > 0) {
        console.log(`[glb-gen] Warnings (${result.warnings.length}):`);
        result.warnings.forEach((w) => console.log(`  - ${w}`));
      }
      process.exit(1);
    }
  } catch (err) {
    console.error(`[glb-gen] Validation error: ${err.message}`);
    process.exit(1);
  }
});
