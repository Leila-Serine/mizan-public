"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Check, ChevronDown, Globe2, PencilLine, UserRound } from "lucide-react";

export type Language = "FR" | "EN" | "AR";

const LOCALES = [
  { value: "FR", name: "Français", code: "FR", lang: "fr" },
  { value: "EN", name: "English", code: "EN", lang: "en" },
  { value: "AR", name: "العربية", code: "AR", lang: "ar" },
] as const;

const words = {
  FR: { language: "Langue", profile: "Mon profil", name: "Nom d’affichage", local: "Modifiable et enregistré sur cet appareil.", save: "Enregistrer", cancel: "Annuler", edit: "Modifier mon profil" },
  EN: { language: "Language", profile: "My profile", name: "Display name", local: "Editable and saved on this device.", save: "Save", cancel: "Cancel", edit: "Edit my profile" },
  AR: { language: "اللغة", profile: "ملفي الشخصي", name: "الاسم المعروض", local: "يمكن تعديله ويُحفظ على هذا الجهاز.", save: "حفظ", cancel: "إلغاء", edit: "تعديل الملف الشخصي" },
} as const;

const NAME_STORAGE = "mizan.profile.displayName.v1";
const LANG_STORAGE = "mizan.language.v1";
const DEFAULT_NAME = "Leila Sérine";

function initials(name: string) {
  const parts = name.trim().split(/\s+/u).filter(Boolean);
  if (!parts.length) return "?";
  const first = Array.from(parts[0])[0] || "";
  const last = parts.length > 1 ? Array.from(parts[parts.length - 1])[0] || "" : "";
  return (first + last).toLocaleUpperCase();
}

export default function HeaderControls({ lang, onLanguageChange }: {
  lang: Language;
  onLanguageChange: (lang: Language) => void;
}) {
  const [open, setOpen] = useState<"language" | "profile" | null>(null);
  const [name, setName] = useState(DEFAULT_NAME);
  const [draft, setDraft] = useState(DEFAULT_NAME);
  const groupRef = useRef<HTMLDivElement>(null);
  const langRef = useRef<HTMLButtonElement>(null);
  const profileRef = useRef<HTMLButtonElement>(null);
  const nameRef = useRef<HTMLInputElement>(null);
  const optionRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const reduced = useReducedMotion();
  const t = words[lang];
  const dir = lang === "AR" ? "rtl" : "ltr";
  const duration = reduced ? 0 : 0.18;

  // Restore only local preferences, never forward the display name to an API.
  useEffect(() => {
    try {
      const savedName = localStorage.getItem(NAME_STORAGE)?.trim();
      if (savedName) {
        setName(savedName.slice(0, 80));
        setDraft(savedName.slice(0, 80));
      }
      const savedLanguage = localStorage.getItem(LANG_STORAGE);
      if (savedLanguage === "FR" || savedLanguage === "EN" || savedLanguage === "AR") {
        onLanguageChange(savedLanguage);
      }
    } catch { /* localStorage may be disabled; session preferences still work. */ }
  }, [onLanguageChange]);

  useEffect(() => {
    document.documentElement.lang = lang.toLowerCase();
  }, [lang]);

  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !groupRef.current?.contains(event.target)) setOpen(null);
    };
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpen(null);
        (open === "language" ? langRef : profileRef).current?.focus();
      }
    };
    window.addEventListener("pointerdown", outside);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("pointerdown", outside);
      window.removeEventListener("keydown", escape);
    };
  }, [open]);

  useEffect(() => {
    if (open === "profile") {
      const frame = requestAnimationFrame(() => nameRef.current?.focus());
      return () => cancelAnimationFrame(frame);
    }
    if (open === "language") {
      const frame = requestAnimationFrame(() => optionRefs.current[LOCALES.findIndex(l => l.value === lang)]?.focus());
      return () => cancelAnimationFrame(frame);
    }
  }, [open, lang]);

  function choose(value: Language) {
    onLanguageChange(value);
    try { localStorage.setItem(LANG_STORAGE, value); } catch {}
    setOpen(null);
    langRef.current?.focus();
  }

  function save() {
    const clean = draft.trim().replace(/\s+/gu, " ").slice(0, 80);
    if (!clean) return;
    setName(clean);
    try { localStorage.setItem(NAME_STORAGE, clean); } catch {}
    setOpen(null);
    profileRef.current?.focus();
  }

  function optionKey(event: KeyboardEvent<HTMLButtonElement>, i: number) {
    const n = LOCALES.length;
    let target: number | undefined;
    if (event.key === "ArrowDown") target = (i + 1) % n;
    if (event.key === "ArrowUp") target = (i - 1 + n) % n;
    if (event.key === "Home") target = 0;
    if (event.key === "End") target = n - 1;
    if (target !== undefined) {
      event.preventDefault();
      optionRefs.current[target]?.focus();
    }
  }

  return (
    <div className="header-controls" ref={groupRef}>
      <div className="control-anchor">
        <button ref={langRef} type="button" className="language-trigger" aria-label={t.language} aria-haspopup="menu" aria-controls="mizan-language-menu" aria-expanded={open === "language"} onClick={() => setOpen(v => v === "language" ? null : "language")}>
          <Globe2 size={16} className="language-globe" strokeWidth={1.6}/>
          <span>{lang}</span>
          <ChevronDown size={13} className={open === "language" ? "control-chevron is-open" : "control-chevron"}/>
        </button>
        <AnimatePresence>
          {open === "language" && (
            <motion.div id="mizan-language-menu" className="header-popover language-popover" role="menu" aria-label={t.language} dir={dir} initial={{opacity:0,y:-5,scale:0.98}} animate={{opacity:1,y:0,scale:1}} exit={{opacity:0,y:-5,scale:0.98}} transition={{duration}}>
              <div className="popover-label">{t.language}</div>
              {LOCALES.map((locale, i) => (
                <button key={locale.value} type="button" ref={el => { optionRefs.current[i] = el; }} role="menuitemradio" aria-checked={lang === locale.value} className={`language-option ${lang === locale.value ? "selected" : ""}`} onClick={() => choose(locale.value)} onKeyDown={e => optionKey(e,i)}>
                  <span className="language-code">{locale.code}</span>
                  <span className="language-name" lang={locale.lang}>{locale.name}</span>
                  {lang === locale.value && <Check size={16} strokeWidth={2.2} className="selected-check"/>}
                </button>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <div className="control-anchor">
        <button ref={profileRef} type="button" className="avatar profile-trigger" title={name} aria-label={`${t.edit} — ${name}`} aria-haspopup="dialog" aria-controls="mizan-profile" aria-expanded={open === "profile"} onClick={() => { setDraft(name); setOpen(v => v === "profile" ? null : "profile"); }}>
          {initials(name)}
        </button>
        <AnimatePresence>
          {open === "profile" && (
            <motion.div id="mizan-profile" className="header-popover profile-popover" role="dialog" aria-label={t.profile} dir={dir} initial={{opacity:0,y:-5,scale:0.98}} animate={{opacity:1,y:0,scale:1}} exit={{opacity:0,y:-5,scale:0.98}} transition={{duration}}>
              <div className="profile-heading">
                <div className="profile-big-avatar" aria-hidden="true">{initials(draft || name)}</div>
                <div><h2>{t.profile}</h2><p dir="auto">{name}</p></div>
                <UserRound size={18} className="profile-heading-icon" aria-hidden="true"/>
              </div>
              <form onSubmit={e => { e.preventDefault(); save(); }}>
                <label className="profile-label" htmlFor="mizan-display-name">{t.name}</label>
                <div className="profile-field">
                  <PencilLine size={16} strokeWidth={1.7} aria-hidden="true"/>
                  <input id="mizan-display-name" ref={nameRef} value={draft} onChange={e => setDraft(e.target.value)} maxLength={80} autoComplete="name" dir="auto" required/>
                </div>
                <p className="profile-local">{t.local}</p>
                <div className="profile-actions">
                  <button type="button" className="profile-cancel" onClick={() => { setOpen(null); profileRef.current?.focus(); }}>{t.cancel}</button>
                  <button type="submit" className="profile-save" disabled={!draft.trim()}>{t.save}</button>
                </div>
              </form>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
