/**
 * The model marks which passage it used, e.g. "[S1]". The backend turns those into sources and
 * removes them from the final answer; while streaming we hide them (including a half-typed "[S").
 */
export function hideRefs(text: string): string {
  return text.replace(/\s?\[S\d+(?:\s*,\s*S\d+)*\]/g, "").replace(/\s?\[S?\d*(?:,\s*S?\d*)*$/, "");
}
