export interface Source {
  id: string;
  passage_id: string;
  source: string;
  page: number;
  similarity: number;
  excerpt: string;
}
export interface ChatResponse {
  question: string;
  answer: string;
  sources: Source[];
  model: string;
}
const API = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export async function askMizan(question: string, signal: AbortSignal): Promise<ChatResponse> {
  const response = await fetch(`${API}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    signal,
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data: ChatResponse = await response.json();
  if (typeof data.answer !== "string" || !Array.isArray(data.sources)) throw new Error("Invalid API response");
  return data;
}

export const documents = [
  { file: "aaoifi_ss35_en.pdf", title: "AAOIFI · Shari’ah Standard No. 35", lang: "EN" },
  { file: "aaoifi_ss35_ar.pdf", title: "AAOIFI · المعيار الشرعي رقم 35", lang: "AR" },
  { file: "alfaryan_zakat_ar.pdf", title: "Al-Faryan · الزكاة", lang: "AR" },
  { file: "alfuzai_zakat_ar.pdf", title: "Al-Fuzai · الزكاة", lang: "AR" },
  { file: "kuwait_zakat_guide_ar.pdf", title: "Kuwait Zakat House · دليل الزكاة", lang: "AR" },
  { file: "zatca_zakat_en.pdf", title: "ZATCA · Zakah", lang: "EN" },
  { file: "shihatah_zakat_en.pdf", title: "Shihatah · Zakat", lang: "EN" },
];

export function documentTitle(file: string) {
  return documents.find(d => d.file === file)?.title || file;
}

export function isArabic(text: string) {
  const letters = text.match(/\p{L}/gu)?.length || 0;
  const arabic = text.match(/\p{Script=Arabic}/gu)?.length || 0;
  return letters > 0 && arabic / letters > 0.45;
}

// A PDF fragment identifies the original one-based PDF page in the browser viewer.
export function documentUrl(file: string, page?: number): string {
  const known = documents.some(doc => doc.file === file);
  if (!known) return "";
  const fragment = typeof page === "number" && Number.isSafeInteger(page) && page > 0
    ? `#page=${page}` : "";
  return `${API}/api/documents/${encodeURIComponent(file)}${fragment}`;
}
