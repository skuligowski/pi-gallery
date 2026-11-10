/**
 * Checks that the generated API types match openapi.json.
 * @param {string} expected The freshly generated types.
 * @param {string} actualPath The committed types file.
 * @returns {Promise<boolean>} True when the file matches.
 */
export function compareTypes(expected, actualPath) {
  throw new Error(`not implemented: ${expected.length} ${actualPath}`);
}
