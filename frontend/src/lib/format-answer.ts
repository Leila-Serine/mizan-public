// OpenRouter may return standard Markdown math, TeX delimiters, or
// an occasional bare bracketed formula. Normalize the delimiters BEFORE Markdown.
function normalizeProse(text: string): string {
  // Display formulas on their own line; retain the indentation inside lists.
  let result = text.replace(/(^|\n)([ \t]*)\\\[([\s\S]*?)\\\](?=[ \t]*(?:\n|$))/g,
    (_match, before: string, indent: string, math: string) => {
      const body = math.trim().split("\n").map(line => indent + line.trim()).join("\n");
      return before + indent + "$$\n" + body + "\n" + indent + "$$";
    });
  // Inline or unconventional TeX delimiters.
  result = result.replace(/\\\[([\s\S]*?)\\\]/g, (_match, math: string) => "$$" + math.trim().replace(/\s*\n\s*/g, " ") + "$$");
  result = result.replace(/\\\(([\s\S]*?)\\\)/g, (_match, math: string) => "$" + math.trim().replace(/\s*\n\s*/g, " ") + "$");
  // Also accept [ \text{...} = ... ] when the model omits delimiter backslashes.
  result = result.replace(/(?<!\\)\[([^\]\n]*\\(?:text|frac|times|cdot|mathrm|sqrt|sum)\b[^\]\n]*)\]/g,
    (_match, math: string) => "$$" + math.trim() + "$$");
  return result;
}

export function formatAnswer(answer: string, sourceIds: string[]): string {
  const ids = new Set(sourceIds);
  // Avoid rewriting fenced code, inline code and already delimited math.
  const parts = answer.split(/(`{3,}[\s\S]*?`{3,}|~~~[\s\S]*?~~~|`[^`\n]+`)/g);
  return parts.map((part, index) => {
    if (index % 2) return part;
    const normalized = normalizeProse(part);
    const segments = normalized.split(/(\$\$[\s\S]*?\$\$|(?<!\\)\$[^$\n]+?\$)/g);
    return segments.map((segment, i) => i % 2 ? segment : segment.replace(/\[(S\d+)\]/g, (match, id: string) => ids.has(id) ? `[${id}](#citation-${id})` : match)).join("");
  }).join("");
}
