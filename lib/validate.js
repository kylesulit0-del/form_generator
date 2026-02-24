'use strict';

const fs = require('fs');
const path = require('path');
const validator = require('gltf-validator');

/**
 * Validate a GLB file using the Khronos glTF Validator.
 *
 * @param {string} glbPath - Absolute or relative path to the GLB file
 * @returns {Promise<{valid: boolean, errors: string[], warnings: string[]}>}
 */
async function validate(glbPath) {
  const resolvedPath = path.resolve(glbPath);

  // Check if file exists
  if (!fs.existsSync(resolvedPath)) {
    return {
      valid: false,
      errors: ['File not found: ' + resolvedPath],
      warnings: [],
    };
  }

  // Read file as buffer
  const data = fs.readFileSync(resolvedPath);
  const uint8 = new Uint8Array(data);

  try {
    const report = await validator.validateBytes(uint8);

    const errors = (report.issues.messages || [])
      .filter((msg) => msg.severity === 0) // 0 = Error
      .map((msg) => `[${msg.code}] ${msg.message}`);

    const warnings = (report.issues.messages || [])
      .filter((msg) => msg.severity === 1) // 1 = Warning
      .map((msg) => `[${msg.code}] ${msg.message}`);

    return {
      valid: errors.length === 0,
      errors,
      warnings,
    };
  } catch (err) {
    return {
      valid: false,
      errors: ['Validation failed: ' + err.message],
      warnings: [],
    };
  }
}

module.exports = { validate };
