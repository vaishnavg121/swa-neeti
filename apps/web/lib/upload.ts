const SUPPORTED_EXTENSIONS = [".pdf", ".txt", ".md"];
const SUPPORTED_MEDIA_TYPES = new Set(["application/pdf", "text/plain", "text/markdown", "text/x-markdown"]);
/** Matches MAX_UPLOAD_MB of the API, which makes the final decision. */
const MAX_FILE_MB = Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB) || 50;

export const ACCEPTED_FILE_TYPES =
  ".pdf,.txt,.md,application/pdf,text/plain,text/markdown,text/x-markdown";

/**
 * Canonical client-side validation for case documents.
 * Returns a human-readable error string, or null when the file is acceptable.
 */
export function validateCaseDocument(file: File): string | null {
  const extension = `.${file.name.split(".").pop() ?? ""}`.toLowerCase();
  const typeOk =
    SUPPORTED_MEDIA_TYPES.has(file.type) || SUPPORTED_EXTENSIONS.includes(extension);
  if (!file.name || !typeOk) return `Unsupported file type: ${file.name || "unnamed file"}. Use PDF, TXT, or Markdown.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > MAX_FILE_MB * 1024 * 1024) return `${file.name} is larger than ${MAX_FILE_MB} MB.`;
  return null;
}
