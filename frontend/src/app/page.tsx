"use client";

import dynamic from "next/dynamic";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowUp, ArrowUpRight, BookOpen, Building2, Check, Copy, Diamond, Layers3, Plus, RotateCcw, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import { formatAnswer } from "@/lib/format-answer";
import Waves from "@/components/Waves";
import HeaderControls, { type Language } from "@/components/HeaderControls";
import { askMizan, documentTitle, documentUrl, documents, isArabic, type ChatResponse, type Source } from "@/lib/api";

const OrganicScene = dynamic(() => import("@/components/OrganicScene"), { ssr: false, loading: () => <div className="sculpture"><div className="sculpture-glow" /></div> });

const copy = {
  FR: {
    library:"Bibliothèque", title:"Une question sur la", accent:"Zakat ?", desc:"Explorez les ouvrages de référence et retrouvez chaque passage cité.", placeholder:"Posez votre question...", available:"7 ouvrages disponibles", animation:"Animation", searching:"Recherche dans les ouvrages…", newChat:"Nouvelle conversation", error:"La réponse n’a pas pu être générée. Vérifiez que FastAPI est lancé, puis réessayez.", retry:"Réessayer", sources:"Sources citées", excerpt:"Extrait du document", pdfPage:"Page PDF", close:"Fermer", send:"Envoyer", suggestions:"Suggestions de questions", copy:"Copier", copied:"Copié", note:"Assistant documentaire · pas une fatwa.", libraryDesc:"Les sept ouvrages indexés dans Mizān. Ouvrez un PDF pour consulter le document original.", openPdf:"Consulter le PDF", openPage:"Ouvrir la page citée", labels:["Le nisab","Zakat des entreprises","Normes AAOIFI"], questions:["Quel est le nisab de l’or et de l’argent ?","Comment calculer la Zakat des entreprises ?","Que précise AAOIFI sur la durée de l’année lunaire et le passage à une année solaire pour la zakat ?"]
  },
  EN: {
    library:"Library", title:"A question about", accent:"Zakat?", desc:"Explore the reference works and find each cited passage.", placeholder:"Ask your question...", available:"7 reference works available", animation:"Animation", searching:"Searching the reference works…", newChat:"New conversation", error:"Unable to generate an answer. Check that FastAPI is running and try again.", retry:"Try again", sources:"Cited sources", excerpt:"Document excerpt", pdfPage:"PDF page", close:"Close", send:"Send", suggestions:"Suggested questions", copy:"Copy", copied:"Copied", note:"Documentary assistant · not a fatwa.", libraryDesc:"The seven works indexed in Mizān. Open a PDF to consult the original document.", openPdf:"Open PDF", openPage:"Open cited page", labels:["The nisab","Corporate Zakat","AAOIFI standards"], questions:["What is the nisab for gold and silver?","How is corporate Zakat calculated?","What does AAOIFI say about the lunar and solar year for Zakat?"]
  },
  AR: {
    library:"المكتبة", title:"هل لديك سؤال عن", accent:"الزكاة؟", desc:"استكشف المراجع واعثر على كل مقطع مستشهد به.", placeholder:"اطرح سؤالك...", available:"٧ مراجع متاحة", animation:"الحركة", searching:"جارٍ البحث في المراجع…", newChat:"محادثة جديدة", error:"تعذر إنشاء الإجابة. تحقق من تشغيل FastAPI ثم أعد المحاولة.", retry:"إعادة المحاولة", sources:"المصادر المستشهد بها", excerpt:"مقتطف من المرجع", pdfPage:"صفحة PDF", close:"إغلاق", send:"إرسال", suggestions:"أسئلة مقترحة", copy:"نسخ", copied:"تم النسخ", note:"مساعد وثائقي، وليس فتوى.", libraryDesc:"المراجع السبعة المفهرسة في ميزان. افتح ملف PDF للاطلاع على المرجع الأصلي.", openPdf:"فتح ملف PDF", openPage:"فتح الصفحة المستشهد بها", labels:["النصاب","زكاة الشركات","معايير أيوفي"], questions:["ما نصاب الذهب والفضة؟","كيف تحسب زكاة الشركات؟","ما حكم السنة الشمسية والسنة القمرية وفق معيار أيوفي؟"]
  },
} as const;
type Turn = { id: number; question: string; response?: ChatResponse; error?: boolean };
type Drawer = { kind: "library" } | { kind: "source"; source: Source };

function Brand({ onClick }: { onClick?: () => void }) {
  return <button type="button" className="brand" onClick={onClick} aria-label="Mizān">
    <Image className="brand-logo" src="/brand/mizan-entete.svg" alt="" width={804} height={208} priority unoptimized/>
  </button>;
}

export default function Home() {
  const [lang, setLang] = useState<Language>("FR");
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [drawer, setDrawer] = useState<Drawer | null>(null);
  const [suggestions, setSuggestions] = useState(false);
  const [copied, setCopied] = useState<number | null>(null);
  const [orbSnapshot, setOrbSnapshot] = useState<string | null>(null);
  const reduced = useReducedMotion();
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const nextId = useRef(0);
  // Animation plays automatically, except when the system requests reduced motion.
  const active = !reduced;
  const t = copy[lang];
  const hasChat = turns.length > 0;
  const liveOrbId = turns.find(turn => !turn.response && !turn.error)?.id ?? turns.at(-1)?.id;
  const dur = reduced ? 0 : 0.48;

  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(() => {
    if (hasChat) endRef.current?.scrollIntoView({ behavior: reduced ? "instant" : "smooth", block: "end" });
  }, [turns, busy, hasChat, reduced]);
  useEffect(() => {
    const key = (event: KeyboardEvent) => { if (event.key === "Escape") { setDrawer(null); setSuggestions(false); } };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);

  async function send(value: string, retryId?: number) {
    const q = value.trim();
    if (!q || q.length > 2000 || abortRef.current) return;
    const id = retryId ?? ++nextId.current;
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setQuestion("");
    setSuggestions(false);
    setTurns(prev => retryId ? prev.map(turn => turn.id === id ? { id, question: q } : turn) : [...prev, { id, question: q }]);
    try {
      const result = await askMizan(q, controller.signal);
      if (!controller.signal.aborted) setTurns(prev => prev.map(turn => turn.id === id ? { ...turn, response: result } : turn));
    } catch {
      if (!controller.signal.aborted) setTurns(prev => prev.map(turn => turn.id === id ? { ...turn, error: true } : turn));
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setBusy(false);
      }
    }
  }

  function reset() {
    abortRef.current?.abort();
    abortRef.current = null;
    setBusy(false);
    setTurns([]);
    setQuestion("");
    setDrawer(null);
    setSuggestions(false);
  }

  function prefill(value: string) {
    setQuestion(value);
    setSuggestions(false);
    requestAnimationFrame(() => inputRef.current?.focus());
  }

  const iconList = [Diamond, Building2, Layers3];

  function renderComposer() {
    return <div className="composer-wrap">
      <AnimatePresence>
        {suggestions && <motion.div className="suggestion-menu" initial={{ opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 7 }} transition={{ duration: dur }} dir={lang === "AR" ? "rtl" : "ltr"}>
          <p>{t.suggestions}</p>
          {t.questions.map(q => <button key={q} type="button" onClick={() => prefill(q)}>{q}<ArrowUpRight size={14}/></button>)}
        </motion.div>}
      </AnimatePresence>
      <form className="composer" onSubmit={e => { e.preventDefault(); void send(question); }}>
        <button className="plus-button" type="button" onClick={() => setSuggestions(v => !v)} aria-label={t.suggestions} aria-expanded={suggestions}><Plus size={23} strokeWidth={1.65}/></button>
        <textarea ref={inputRef} value={question} onChange={e => setQuestion(e.target.value)} rows={1} maxLength={2000} className="question-input" placeholder={t.placeholder} aria-label={t.placeholder} dir={question ? "auto" : lang === "AR" ? "rtl" : "ltr"} lang={isArabic(question) || (!question && lang === "AR") ? "ar" : undefined} onKeyDown={e => { if(e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(question); } }} />
        <button className="send-button" type="submit" disabled={!question.trim() || busy} aria-label={t.send}><ArrowUp size={25} strokeWidth={1.8}/></button>
      </form>
    </div>;
  }

  return <main className={`mizan ${hasChat ? "has-chat" : ""}`} lang={lang.toLowerCase()}>
    <div className="ambient" aria-hidden="true" />
    <Waves playing={active} />
    <header className="header">
      <Brand onClick={reset}/>
      <nav className="navigation" aria-label={t.library}>
        {hasChat && <button className="nav-button new-chat" onClick={reset} title={t.newChat} aria-label={t.newChat}><Plus size={18}/><span>{t.newChat}</span></button>}
        <button className="nav-button library-button" onClick={() => setDrawer({ kind:"library" })}><BookOpen size={19} strokeWidth={1.7}/><span>{t.library}</span></button>
        <span className="nav-divider" />
        <HeaderControls lang={lang} onLanguageChange={setLang} />
      </nav>
    </header>

    <AnimatePresence mode="wait" initial={false}>
      {!hasChat ? <motion.section key="welcome" className="welcome" initial={{ opacity:0, y:12 }} animate={{ opacity:1, y:0 }} exit={{ opacity:0, y:-12 }} transition={{ duration: dur }}>
        <OrganicScene playing={active}/>
        <motion.div className="welcome-copy" initial={{ opacity:0 }} animate={{ opacity:1 }} transition={{ duration: dur }} dir={lang === "AR" ? "rtl" : "ltr"}>
          <h1>{t.title} <em>{t.accent}</em></h1>
          <p>{t.desc}</p>
          {renderComposer()}
          <div className="suggestions">{t.labels.map((label, i) => { const Icon = iconList[i]; return <button key={label} onClick={() => prefill(t.questions[i])}><Icon size={17} strokeWidth={1.65}/>{label}</button>})}</div>
        </motion.div>
      </motion.section> :
      <motion.section key="conversation" className="chat" initial={{ opacity:0, y:12 }} animate={{ opacity:1, y:0 }} exit={{ opacity:0 }} transition={{ duration:dur }}>
        <div className="thread" aria-live="polite">
          {turns.map(turn => <article key={turn.id} className="turn">
            <motion.div className="user-message" initial={{ opacity:0, y:8 }} animate={{ opacity:1, y:0 }} transition={{ duration:dur }} dir="auto" lang={isArabic(turn.question) ? "ar" : undefined}>{turn.question}</motion.div>
            <div className="assistant-message">
              <div className="assistant-brand" aria-label="Mizān">
                <div className={`assistant-orb ${!turn.response && !turn.error ? "orb-thinking" : ""}`} aria-hidden="true">
                  {turn.id === liveOrbId
                    ? <OrganicScene playing={active} variant="mini" onSnapshot={orbSnapshot ? undefined : setOrbSnapshot}/>
                    : orbSnapshot
                      ? <Image src={orbSnapshot} alt="" width={64} height={64} unoptimized/>
                      : <span className="orb-neutral"/>}
                </div>
                {!turn.response && !turn.error && <div className="inline-loading" role="status">{t.searching}<span className="search-dots"><i/><i/><i/></span></div>}
              </div>
              {turn.response && <motion.div initial={{ opacity:0, y:8 }} animate={{ opacity:1, y:0 }} transition={{duration:dur}}>
                <div className="answer" dir="auto" lang={isArabic(turn.response.answer) ? "ar" : undefined}>
                  <ReactMarkdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[[rehypeKatex, {trust:false, strict:"ignore", throwOnError:false}]]} components={{ a: ({href, children}) => {
                    const id = href?.match(/^#citation-(S\d+)$/)?.[1];
                    const source = turn.response?.sources.find(s => s.id === id);
                    return source ? <button type="button" className="inline-cite" onClick={() => setDrawer({kind:"source",source})}>{children}</button> : <span>{children}</span>;
                  } }}>{formatAnswer(turn.response.answer, turn.response.sources.map(s => s.id))}</ReactMarkdown>
                </div>
                {turn.response.sources.length > 0 && <div className="source-list" aria-label={t.sources}>{turn.response.sources.map(source => <button key={source.id} className="source-card" onClick={() => setDrawer({kind:"source",source})}><span className="source-icon"><BookOpen size={17}/></span><span><strong>{documentTitle(source.source)}</strong><small>{t.pdfPage} {source.page} · {source.id}</small></span><ArrowUpRight size={15}/></button>)}</div>}
                <button className="copy-button" type="button" onClick={async () => { try { await navigator.clipboard.writeText(turn.response?.answer ?? ""); setCopied(turn.id); } catch { setCopied(null); } }} aria-label={copied === turn.id ? t.copied : t.copy} title={copied === turn.id ? t.copied : t.copy}>{copied === turn.id ? <Check size={16}/> : <Copy size={16}/>}</button>
              </motion.div>}
              {turn.error && <div className="error-box" role="alert"><p>{t.error}</p><button onClick={() => void send(turn.question, turn.id)} disabled={busy}><RotateCcw size={16}/>{t.retry}</button></div>}
            </div>
          </article>)}
          <div ref={endRef} />
        </div>
        <div className="chat-composer">{renderComposer()}<small>{t.note}</small></div>
      </motion.section>}
    </AnimatePresence>

    <footer className="footer">
      <button className="availability" onClick={() => setDrawer({kind:"library"})}><span/>{t.available}</button>
    </footer>

    <AnimatePresence>
      {drawer && <motion.div className="drawer-overlay" initial={{opacity:0}} animate={{opacity:1}} exit={{opacity:0}} transition={{duration:dur}} onClick={() => setDrawer(null)}>
        <motion.aside className="drawer" role="dialog" aria-modal="true" aria-label={drawer.kind === "library" ? t.library : documentTitle(drawer.source.source)} initial={{ x: "105%" }} animate={{ x:0 }} exit={{x:"105%"}} transition={{duration:dur,ease:[0.22,1,0.36,1]}} onClick={e => e.stopPropagation()} dir={lang === "AR" ? "rtl" : "ltr"}>
          <button className="drawer-close" onClick={() => setDrawer(null)} aria-label={t.close}><X size={21}/></button>
          {drawer.kind === "library" ? <><h2>{t.library}</h2><p className="drawer-meta">{t.libraryDesc}</p><div className="library-list">{documents.map(doc => <a className="library-document" key={doc.file} href={documentUrl(doc.file)} target="_blank" rel="noopener noreferrer" aria-label={`${t.openPdf} — ${doc.title}`}><BookOpen size={20}/><span><strong dir="auto">{doc.title}</strong><small>{doc.lang} · PDF</small></span><ArrowUpRight className="document-arrow" size={17}/></a>)}</div></> : <>
            <p className="drawer-meta">{drawer.source.id} · {t.sources}</p>
            <h2 dir="auto">{documentTitle(drawer.source.source)}</h2>
            <p className="drawer-meta">{drawer.source.source} · {t.pdfPage} {drawer.source.page}</p>
            <div className="excerpt-label"><BookOpen size={17}/>{t.excerpt}</div>
            <blockquote className="excerpt" dir="auto" lang={isArabic(drawer.source.excerpt) ? "ar" : undefined}>{drawer.source.excerpt}</blockquote>
            {documentUrl(drawer.source.source, drawer.source.page) && <a className="page-chip" href={documentUrl(drawer.source.source, drawer.source.page)} target="_blank" rel="noopener noreferrer"><span>{t.openPage} · {t.pdfPage} {drawer.source.page}</span><ArrowUpRight size={17}/></a>}
          </>}
        </motion.aside>
      </motion.div>}
    </AnimatePresence>
  </main>;
}
