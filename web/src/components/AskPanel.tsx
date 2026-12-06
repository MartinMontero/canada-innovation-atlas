// "Ask the atlas" side panel. Words only: every figure in an answer comes from the Worker, which has
// checked it against the cited sources. Answer text is rendered as text nodes, never as HTML, and
// nothing typed or returned is stored (no localStorage, no analytics).
import { useEffect, useRef, useState } from "react";
import { ASK_MAX, ASK_OFF, ask, askBody, answerParts, followAction, sourceByN, type AskResult, type AskSource } from "../ask";
import type { Lang, LensId, Selection } from "../types";

const T = {
  title: { en: "Ask the atlas", fr: "Interroger l'atlas" },
  placeholder: { en: "Ask about a place or a measure", fr: "Posez une question sur un lieu ou une mesure" },
  send: { en: "Ask", fr: "Demander" },
  close: { en: "Close", fr: "Fermer" },
  thinking: { en: "Checking the sources…", fr: "Vérification des sources…" },
  sources: { en: "Sources", fr: "Sources" },
  showOnMap: { en: "Show on map", fr: "Voir sur la carte" },
  source: { en: "Source", fr: "Source" },
  opensNew: { en: "opens in a new tab", fr: "s'ouvre dans un nouvel onglet" },
  suggested: { en: "Suggested questions", fr: "Questions suggérées" },
  scope: { en: "Answers use only the atlas's data, its method notes and approved policy documents. Every number is checked against its source.",
    fr: "Les réponses n'utilisent que les données de l'atlas, ses notes de méthode et des documents de politique approuvés. Chaque nombre est vérifié dans sa source." },
  no_match: { en: "The atlas has nothing on that. Try one of the suggested questions.", fr: "L'atlas n'a rien à ce sujet. Essayez une des questions suggérées." },
  unchecked: { en: "Here is what the atlas has on this.", fr: "Voici ce que l'atlas contient à ce sujet." },
  allowance: { en: "Answers resume at 00:00 UTC. Matching sources:", fr: "Les réponses reprennent à 0 h UTC. Sources correspondantes :" },
  busy: { en: "The service is busy. Matching sources:", fr: "Le service est occupé. Sources correspondantes :" },
  error: { en: "Something went wrong. Please try again.", fr: "Une erreur s'est produite. Veuillez réessayer." },
  rate_limited: { en: "Too many questions, try again in a minute.", fr: "Trop de questions, réessayez dans une minute." },
  off: { en: "Ask the atlas is not available here.", fr: "Interroger l'atlas n'est pas offert ici." },
  label: { "Atlas data": { en: "Atlas data", fr: "Données de l'atlas" }, "Atlas method": { en: "Atlas method", fr: "Méthode de l'atlas" },
    "Policy document": { en: "Policy document", fr: "Document de politique" } },
} as const;

const SUGGESTED = {
  en: ["What does this atlas measure?", "Why are some values N/A?", "What does the Strategic Response Fund do?", "Where does the innovation chain break here?"],
  fr: ["Que mesure cet atlas?", "Pourquoi certaines valeurs sont-elles S.O.?", "À quoi sert le Fonds de réponse stratégique?", "Où la chaîne d'innovation se brise-t-elle ici?"],
};

// Stays mounted once opened (hidden when closed) so the last answer survives a close on phones.
export function AskPanel({ lang, selection, lens, open, onSelect, onClose }: {
  lang: Lang; selection: Selection; lens: LensId; open: boolean; onSelect: (s: Selection) => void; onClose: () => void;
}) {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<AskResult | null>(null);
  const [off, setOff] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  // Drop answers that arrive after a newer question or after the panel closed.
  const seq = useRef(0);
  useEffect(() => () => { seq.current++; }, []);
  // Focus moves to the input on open. Esc closes from anywhere unless a modal dialog is showing.
  useEffect(() => {
    if (!open) return;
    input.current?.focus();
    const esc = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || e.defaultPrevented || document.querySelector("dialog[open]")) return;
      onClose();
    };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [open, onClose]);

  const submit = async (question: string) => {
    if (!question.trim() || busy) return;
    const mine = ++seq.current;
    setBusy(true); setRes(null); setOff(false);
    let out: AskResult | null = null;
    let isOff = false;
    try { out = await ask(askBody(question, lang, selection, lens)); }
    catch (e) { if (e instanceof Error && e.message === ASK_OFF) isOff = true; else out = { mode: "sources", reason: "error", sources: [] }; }
    if (mine !== seq.current) return;
    setRes(out); setOff(isOff); setBusy(false);
  };

  const follow = (s: AskSource) => {
    const a = followAction(s);
    if (a.kind === "map") onSelect(a.selection);
    else if (a.kind === "open") window.open(a.url, "_blank", "noopener,noreferrer");
  };

  const sourceItem = (s: AskSource) => (
    <li key={s.id}>
      <span className="ask-n">{s.n}</span> <span className="ask-label">{T.label[s.label][lang]}</span>{" "}
      {s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a> : <span>{s.title}</span>}
      {s.vintage ? ` (${s.vintage})` : ""}
      {s.region && s.level && (
        <button type="button" className="ask-map" onClick={() => follow(s)}>{T.showOnMap[lang]}</button>
      )}
    </li>
  );

  const lists = res ? [res.mode === "answer" ? res.citations : [], res.sources] : [];

  return (
    <aside className="ask-panel" role="dialog" aria-modal="false" aria-labelledby="ask-title" hidden={!open}>
      <header>
        <h2 id="ask-title">{T.title[lang]}</h2>
        <button type="button" className="round-btn" onClick={onClose} aria-label={T.close[lang]}>×</button>
      </header>
      <p className="small">{T.scope[lang]}</p>
      <form onSubmit={(e) => { e.preventDefault(); void submit(q); }}>
        <input ref={input} type="text" value={q} maxLength={ASK_MAX} placeholder={T.placeholder[lang]} aria-label={T.placeholder[lang]}
               onChange={(e) => setQ(e.target.value)} />
        <button type="submit" disabled={busy || !q.trim()}>{T.send[lang]}</button>
      </form>
      <p className="small ask-count" aria-hidden="true">{q.length}/{ASK_MAX}</p>
      {!res && !busy && !off && (
        <ul className="ask-suggested" aria-label={T.suggested[lang]}>
          {SUGGESTED[lang].map((s) => <li key={s}><button type="button" onClick={() => { setQ(s); void submit(s); }}>{s}</button></li>)}
        </ul>
      )}
      <div aria-live="polite" aria-busy={busy}>
        {busy && <p>{T.thinking[lang]}</p>}
        {off && <p>{T.off[lang]}</p>}
        {res && (
          <>
            {res.mode === "answer"
              ? <p className="ask-answer">{answerParts(res.text).map((p, i) => {
                  if (p.kind === "text") return <span key={i}>{p.text}</span>;
                  const s = sourceByN(lists, p.n);
                  if (!s) return <span key={i}>[{p.n}]</span>;
                  const toMap = Boolean(s.region && s.level);
                  return (
                    <button key={i} type="button" className="ask-cite" onClick={() => follow(s)}
                            aria-label={`${T.source[lang]} ${p.n}: ${s.title}${toMap ? ` (${T.showOnMap[lang]})` : ` (${T.opensNew[lang]})`}`}>[{p.n}]</button>
                  );
                })}</p>
              : <p>{T[res.reason][lang]}</p>}
            {res.sources.length > 0 && <><h3>{T.sources[lang]}</h3><ol className="ask-sources">{res.sources.map(sourceItem)}</ol></>}
          </>
        )}
      </div>
    </aside>
  );
}
