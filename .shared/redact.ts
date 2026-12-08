/**
 * Text that may go on an issue or a pull request: URL credentials (scheme://user:pass@) and
 * bearer- or token-looking values replaced, as .shared/deploy/state.py's redact does. The
 * provider's own secrets never reach a script; product output (a gate's log) may carry others.
 */
export function redact(text: string): string {
  return text
    .replace(/\b([a-z][a-z0-9+.-]*:\/\/)[^/\s:@]+(:[^/\s@]*)?@/gi, '$1[redacted]@')
    .replace(/\b(bearer|token)(\s+|=|:\s*)[A-Za-z0-9._~+/=-]{8,}/gi, '$1$2[redacted]');
}
