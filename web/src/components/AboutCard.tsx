import { useState } from "react";
import { ABOUT, STAGES4 } from "../guide";
import type { Bundle, Lang } from "../types";
import { ChainFlow, Icon } from "./GuideVisuals";

interface Props {
  bundle: Bundle;
  lang: Lang;
  onGuide: () => void;
  onExample: () => void;
  onClose?: () => void;
}

/** The atlas's introduction, top right while nothing is selected: a one-line lead, the four stages
 *  as a mini flow, then the rest on demand (progressive disclosure). */
export function AboutCard({ bundle, lang, onGuide, onExample, onClose }: Props) {
  const [more, setMore] = useState(false);
  const regions = bundle.scores.cma.regions;
  const status = Object.fromEntries(STAGES4.map((s) => [
    s.id,
    regions.some((r) => r.stages[s.id].score !== null) && (s.id !== "science" || bundle.layers.science?.display) ? "live" : "pending",
  ])) as Record<string, "live" | "pending">;

  return (
    <aside className="inspector about-card" aria-labelledby="about-title">
      {onClose && <button type="button" className="insp-close" onClick={onClose} aria-label={lang === "en" ? "Close" : "Fermer"}>×</button>}
      <h2 id="about-title">{ABOUT.title[lang]}</h2>
      <p className="about-lead">{ABOUT.lead[lang]}</p>
      <figure className="about-flow">
        <ChainFlow compact labels={STAGES4.map((s) => ({ id: s.id, label: s[lang], icon: s.icon }))} status={status} />
        <figcaption>{ABOUT.stagesLabel[lang]}</figcaption>
      </figure>
      <div id="about-more" hidden={!more}>
        {ABOUT.more.map((p, i) => <p key={i}>{p[lang]}</p>)}
      </div>
      <button type="button" className="link-btn" aria-expanded={more} aria-controls="about-more" onClick={() => setMore(!more)}>
        {more ? ABOUT.readLess[lang] : ABOUT.readMore[lang]}
      </button>
      <button type="button" className="example-btn" onClick={onExample}>
        <Icon name="alarm" size={18} /><span>{ABOUT.example[lang]}</span><span aria-hidden="true">→</span>
      </button>
      <button type="button" className="primary-btn" onClick={onGuide}>{ABOUT.openGuide[lang]}</button>
      <p className="about-start"><Icon name="pin" size={16} /> {ABOUT.start[lang]}</p>
    </aside>
  );
}
