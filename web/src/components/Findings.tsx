import { colon, num, period, t } from "../i18n";
import type { Finding, Lang } from "../types";

interface Props {
  findings: Finding[];
  lang: Lang;
  nCma: number;
  active: Finding | null;
  onPick: (f: Finding | null) => void;
}

const ways = (nCma: string) => [
  {
    en: ["Pick a lens", "Switch between terrain, GDP per person, business density and venture capital. Lenses that are not verified yet are listed, with the reason."],
    fr: ["Choisissez une lentille", "Passez du relief au PIB par habitant, à la densité d'entreprises et au capital de risque. Les lentilles non encore vérifiées sont listées, avec la raison."],
  },
  {
    en: ["Inspect a place", "Select a hex or a city to see every figure for that region, with its year and source. Estimates are marked ≈."],
    fr: ["Examinez un lieu", "Sélectionnez un hexagone ou une ville pour voir chaque donnée de la région, avec son année et sa source. Les estimations sont marquées ≈."],
  },
  {
    en: ["Compare regions", `Use the rankings table or the Region Explorer to compare the ${nCma} census metropolitan areas on any two measures.`],
    fr: ["Comparez les régions", `Utilisez le tableau des classements ou l'explorateur pour comparer les ${nCma} RMR selon deux mesures.`],
  },
];

export function Findings({ findings, lang, nCma, active, onPick }: Props) {
  return (
    <div className="findings">
      <h3 className="visually-hidden">{t("intro", lang)}</h3>
      <div className="ways">
        {ways(num(nCma, lang)).map((w, i) => (
          <div key={i} className="way">
            <span className="way-num" aria-hidden="true">{i + 1}</span>
            <div>
              <strong>{w[lang][0]}</strong>
              <p>{w[lang][1]}</p>
            </div>
          </div>
        ))}
      </div>
      <h3>{t("findings", lang)}</h3>
      <div className="cards">
        {findings.map((f) => {
          const on = active?.id === f.id;
          return (
            <button key={f.id} type="button" className={`card${on ? " active" : ""}`} aria-pressed={on}
                    onClick={() => onPick(on ? null : f)}>
              <strong>{f.title[lang]}</strong>
              <span>{f.text[lang]}</span>
              <span className="small caveat">{f.caveat[lang]}</span>
              <span className="small source">{t("source", lang)}{colon(lang)} {f.source} · {period(f.year, lang)}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
