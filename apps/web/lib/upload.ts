const SUPPORTED_EXTENSIONS = [".pdf", ".txt", ".md"];
const SUPPORTED_MEDIA_TYPES = new Set(["application/pdf", "text/plain", "text/markdown", "text/x-markdown"]);
export const MAX_FILE_BYTES = 50 * 1024 * 1024;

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
  if (file.size > MAX_FILE_BYTES) return `${file.name} exceeds 50 MB.`;
  return null;
}
