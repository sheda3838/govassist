/**
 * The model marks which passage it used, e.g. "[S1]". The backend turns those into sources and
 * removes them from the final answer; while streaming we hide them (including a half-typed "[S").
 * It sometimes copies a document, step or tool id from the tool data too, e.g. "[birth-cert]" or
 * "[get_service_details]": those are lowercase with - or _, which normal text in brackets
 * (like a form number "[K-35A]") isn't, so they are hidden as well.
 */
export function hideRefs(text: string): string {
  return text
    .replace(/\s?\[S\d+(?:\s*,\s*S\d+)*\]/g, "")
    .replace(/\s?\[[a-z0-9]+(?:[-_][a-z0-9]+)*(?:\s*,\s*[a-z0-9]+(?:[-_][a-z0-9]+)*)*\]/g, "")
    .replace(/\s?\[S?\d*(?:,\s*S?\d*)*$/, "");
}
