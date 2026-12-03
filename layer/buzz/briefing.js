// Buzz's thin host adapter over the canonical Field briefing/frame validator.
// Declares Buzz's URL scheme allowlist (https: and validated buzz://message links)
// without hard-coding host URL rules in field/adapter.js.
import {
  coverageLine,
  frameFromBriefing,
  textSections,
  validateBriefing as validateCoreBriefing,
} from "../../field/adapter.js";

const UUID = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";
const BUZZ_URL = new RegExp(`^buzz://message\\?channel=${UUID}&id=[0-9a-fA-F]{64}$`);
const BUZZ_SCHEMES = Object.freeze(["https:", "buzz:"]);
const BUZZ_URL_VALIDATORS = Object.freeze({ "buzz:": (value) => BUZZ_URL.test(value) });

export function validateBriefing(input, options = {}) {
  return validateCoreBriefing(input, {
    ...options,
    allowedSchemes: BUZZ_SCHEMES,
    urlValidators: BUZZ_URL_VALIDATORS,
  });
}

export function projectBriefing(briefing, options = {}) {
  const frame = frameFromBriefing(briefing, options);
  const { checked, partial, missed } = frame.coverage;
  return {
    focus: frame.focus,
    shapes: frame.shapes,
    groups: frame.groups,
    orbits: frame.orbits,
    coverage: { checked, partial, missed },
    quiet: frame.quiet,
    stale: frame.stale,
  };
}

export { coverageLine, textSections };
