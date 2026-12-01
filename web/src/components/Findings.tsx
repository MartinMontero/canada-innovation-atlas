import { READ } from "../guide";
import { colon, num, period, t } from "../i18n";
import type { Finding, Lang } from "../types";
import { Icon } from "./GuideVisuals";

interface Props {
  findings: Finding[];
  lang: Lang;
  nCma: number;
  active: Finding | null;
  onPick: (f: Finding | null) => void;
}

// The full wording of each way in stays available as the step's tooltip.
const ways = (nCma: string) => [
  {
    en: "Switch between terrain, GDP per person, business density and venture capital. Lenses that are not verified yet are listed, with the reason.",
    fr: "Passez du relief au PIB par habitant, à la densité d'entreprises et au capital de risque. Les lentilles non encore vérifiées sont listées, avec la raison.",
  },
  {
    en: "Select a hex or a city to see every figure for that region, with its year and source. Estimates are marked ≈.",
    fr: "Sélectionnez un hexagone ou une ville pour voir chaque donnée de la région, avec son année et sa source. Les estimations sont marquées ≈.",
  },
  {
    en: `Use the rankings table or the Region Explorer to compare the ${nCma} census metropolitan areas on any two measures.`,
    fr: `Utilisez le tableau des classements ou l'explorateur pour comparer les ${nCma} RMR selon deux mesures.`,
  },
];

const SOURCE_TOGGLE = { en: "Source & caveat", fr: "Source et mise en garde" };
const SHOW_ON_MAP = { en: "Show on map", fr: "Voir sur la carte" };
const SHOWN = { en: "Shown on map", fr: "Affiché sur la carte" };

export function Findings({ findings, lang, nCma, active, onPick }: Props) {
  const long = ways(num(nCma, lang));
  return (
    <div className="findings">
      <h3 className="visually-hidden">{t("intro", lang)}</h3>
      <ol className="ways compact">
        {READ.steps.map((st, i) => (
          <li key={i} className="way" title={long[i]?.[lang]}>
            <span className="way-icon" aria-hidden="true"><Icon name={st.icon} /></span>
            <span><strong>{st[lang][0]}</strong> <span className="way-line">{st[lang][1]}</span></span>
          </li>
        ))}
      </ol>
      <h3>{t("findings", lang)}</h3>
      <div className="cards">
        {findings.map((f) => {
          const on = active?.id === f.id;
          return (
            <article key={f.id} className={`card${on ? " active" : ""}`}>
              <strong>{f.title[lang]}</strong>
              <span>{f.text[lang]}</span>
              <div className="card-actions">
                <button type="button" className="chip-btn" aria-pressed={on} onClick={() => onPick(on ? null : f)}>
                  {on ? SHOWN[lang] : SHOW_ON_MAP[lang]}
                </button>
                <details>
                  <summary>{SOURCE_TOGGLE[lang]}</summary>
                  <span className="small caveat">{f.caveat[lang]}</span>
                  <span className="small source">{t("source", lang)}{colon(lang)} {f.source} · {period(f.year, lang)}</span>
                </details>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
