// A preload for fakes that import pack scripts outside Archon: `archon:script` resolves to a stub
// whose functions throw, so a fake can test pure functions (paths, parsing) without a host.
import { plugin } from 'bun';

const NAMES = ['artifactsDir', 'emit', 'forge', 'input', 'item', 'linkItem', 'outcomes', 'packDir',
  'recordMerge', 'refuse', 'runId'];

plugin({
  name: 'archon-script-stub',
  setup(build) {
    build.module('archon:script', () => {
      const exports: Record<string, unknown> = {};
      for (const name of NAMES) {
        exports[name] = () => { throw new Error(`archon:script ${name} is not available in a fake`); };
      }
      exports.ForgeError = class ForgeError extends Error {};
      return { exports, loader: 'object' };
    });
  },
});
