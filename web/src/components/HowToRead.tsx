import { useState } from "react";
import { FEEDBACK_URL } from "../config";
import { LAYER_REASON_FR, LENSES, num, period, t } from "../i18n";
import { computeStats, type Stats } from "../stats";
import type { Bundle, Lang } from "../types";
import { PRESERVATION_TITLE, PreservationRecord } from "./Preservation";


// Prose templates: every count comes from computeStats(bundle). The 10 km inset spacing and the
// 10%/20% high-growth thresholds are published definitions, not statistics.
const method = (s: Stats, lang: Lang): string[] => lang === "en" ? [
  `Every hexagon covers the same ground area: ${num(s.hexKm2, lang)} km² (${num(s.spacingKm, lang)} km across), drawn in the Canada Albers Equal Area projection, so large northern regions are not exaggerated. The Windsor–Québec, BC coast and Calgary–Edmonton corridors also have a 10 km detail layer.`,
  `Each region measure is ranked as a percentile within its peer group (the ${num(s.nCma, lang)} census metropolitan areas, or the ${num(s.nEr, lang)} economic regions), so 50 is the median. Missing or suppressed values are left out, never counted as zero.`,
  "Terrain comes from the NRCan 2020 Land Cover of Canada. Cities are placed on the hex nearest the centre of their census metropolitan area or agglomeration.",
] : [
  `Chaque hexagone couvre la même superficie : ${num(s.hexKm2, lang)} km² (${num(s.spacingKm, lang)} km de largeur), dans la projection conique équivalente d'Albers pour le Canada; les grandes régions du Nord ne sont donc pas exagérées. Les corridors Windsor–Québec, de la côte de la C.-B. et Calgary–Edmonton ont aussi une couche détaillée à 10 km.`,
  `Chaque mesure est classée en centile au sein de son groupe de comparaison (les ${num(s.nCma, lang)} RMR ou les ${num(s.nEr, lang)} régions économiques); la médiane vaut donc 50. Les valeurs manquantes ou confidentielles sont exclues, jamais comptées comme zéro.`,
  "Le relief provient de la Couverture terrestre du Canada 2020 de RNCan. Les villes sont placées sur l'hexagone le plus proche du centre de leur RMR ou AR.",
];

const caveats = (s: Stats, lang: Lang): string[] => lang === "en" ? [
  `GDP by census metropolitan area is the ${s.gdpYear} edition. For ${num(s.olderBoundaryCma, lang)} areas it uses older boundaries than the population figures; the ${num(s.flaggedCma, lang)} areas where this matters are marked †.`,
  "Census agglomerations have no official GDP. Their values are estimated from the rest of the province and shown with ≈; they are not ranked.",
  "Business counts are employer locations, not firms, and are published for metropolitan areas only.",
  `Venture capital (CVCA) is published by province (${period(s.vcPeriod, lang)}).`,
  "Federal and provincial government research bodies are headquartered in capitals; their output is reported as government totals rather than credited to one city.",
  "Census employment counts people where they live, not where they work.",
  "High-growth firm definitions differ: Eurostat uses more than 10% a year, Statistics Canada more than 20% a year.",
] : [
  `Le PIB par RMR est celui de l'édition ${s.gdpYear}. Pour ${num(s.olderBoundaryCma, lang)} régions, il repose sur des limites plus anciennes que la population; les ${num(s.flaggedCma, lang)} régions où cela compte sont marquées †.`,
  "Les agglomérations de recensement n'ont pas de PIB officiel. Leurs valeurs sont estimées à partir du reste de la province, affichées avec ≈ et non classées.",
  "Les dénombrements d'entreprises portent sur les établissements employeurs, et non sur les entreprises, et ne sont publiés que pour les RMR.",
  `Le capital de risque (CVCA) est publié par province (${period(s.vcPeriod, lang)}).`,
  "Les organismes de recherche fédéraux et provinciaux ont leur siège dans les capitales; leur production est présentée comme total gouvernemental plutôt qu'attribuée à une ville.",
  "Le recensement compte les travailleurs selon leur lieu de résidence, et non leur lieu de travail.",
  "Les définitions d'entreprise à forte croissance diffèrent : plus de 10 % par année pour Eurostat, plus de 20 % pour Statistique Canada.",
];

const TEXT = {
  scienceTitle: { en: "How research output is counted", fr: "Comment la production de recherche est comptée" },
  scienceRule: {
    en: "Science counts distinct research works (2021–2025, OpenAlex) with at least one author at an institution located in the region. A paper co-written by two local institutions counts once.",
    fr: "La science compte les publications distinctes (2021-2025, OpenAlex) ayant au moins un auteur dans un établissement situé dans la région. Un article co-écrit par deux établissements locaux compte une fois.",
  },
  govLine: {
    en: "{n} federal and provincial government bodies ({w} of their own works) are headquartered in capitals and work across their jurisdiction, so they are reported as government totals rather than credited to one city.",
    fr: "{n} organismes gouvernementaux fédéraux et provinciaux ({w} de leurs propres publications) ont leur siège dans les capitales et travaillent dans tout leur territoire; ils sont présentés comme total gouvernemental plutôt qu'attribués à une ville.",
  },
  umbLine: {
    en: "{n} umbrella networks ({w} of their own works) whose members are mostly in other cities are not credited to their head office.",
    fr: "{n} réseaux-cadres ({w} de leurs propres publications) dont les membres sont surtout dans d'autres villes ne sont pas attribués à leur siège.",
  },
  unlocLine: {
    en: "{n} institutions ({w} of their own works) are located only to a province or country, so they cannot be placed in a city.",
    fr: "{n} établissements ({w} de leurs propres publications) ne sont localisés qu'à l'échelle d'une province ou du pays; ils ne peuvent pas être placés dans une ville.",
  },
  capLine: {
    en: "In the largest regions only the {n} most active institutions are counted; the inspector shows the share of output this covers.",
    fr: "Dans les plus grandes régions, seuls les {n} établissements les plus actifs sont comptés; l'inspecteur indique la part de la production couverte.",
  },
  largestGov: { en: "Largest government bodies reported as totals", fr: "Principaux organismes gouvernementaux présentés comme total" },
  ownWorksNote: {
    en: "Excluded totals count each body's own works; they overlap with city counts through co-authorship.",
    fr: "Les totaux exclus comptent les publications propres de chaque organisme; ils recoupent les données des villes par la co-écriture.",
  },
  hiddenTitle: { en: "Not shown yet, and why", fr: "Pas encore affiché, et pourquoi" },
  methodTitle: { en: "Method", fr: "Méthode" },
  caveatTitle: { en: "Read with care", fr: "À lire avec prudence" },
  vintageTitle: { en: "Data and vintages", fr: "Données et millésimes" },
  feedbackTitle: { en: "Send a suggestion", fr: "Envoyer une suggestion" },
  feedbackNone: { en: "The suggestion channel has not been set up yet.", fr: "Le canal de suggestions n'a pas encore été configuré." },
  feedbackLink: { en: "Send a suggestion or report a mistake", fr: "Envoyer une suggestion ou signaler une erreur" },
  built: { en: "Built", fr: "Construit le" },
  aboutTitle: { en: "About", fr: "À propos" },
  about: {
    en: "This atlas shows, region by region, where Canada turns science into companies, and where that chain breaks. It uses public data only.",
    fr: "Cet atlas montre, région par région, où le Canada transforme la science en entreprises, et où cette chaîne se brise. Il n'utilise que des données publiques.",
  },
};

/** Every method note, caveat, science-counting rule, hidden layer, vintage and the feedback link,
 *  as expandable sections (progressive disclosure) for the Field guide's "Limits & sources" tab. */
export function Reference({ bundle, lang }: { bundle: Bundle; lang: Lang }) {
  const stats = computeStats(bundle);
  const hidden = Object.entries(bundle.layers).filter(([, l]) => !l.display);
  const lensName = (id: string) => LENSES.find((l) => l.id === id)?.[lang] ?? id.replace(/_/g, " ");
  const inputs = bundle.provenance.inputs.filter((i) => i.table_id || i.source);
  const [preservationOpen, setPreservationOpen] = useState(false);

  return (
    <>
      <details open>
        <summary>{TEXT.caveatTitle[lang]}</summary>
        <ul>{caveats(stats, lang).map((c, i) => <li key={i}>{c}</li>)}</ul>
      </details>
      <details>
        <summary>{TEXT.hiddenTitle[lang]}</summary>
        <ul>
          {hidden.map(([id, l]) => (
            <li key={id}><strong>{lensName(id)}</strong> — {lang === "fr" ? LAYER_REASON_FR[id] ?? l.reason : l.reason}</li>
          ))}
        </ul>
      </details>
      <details>
        <summary>{TEXT.methodTitle[lang]}</summary>
        {method(stats, lang).map((p, i) => <p key={i}>{p}</p>)}
      </details>
      <details>
        <summary>{TEXT.scienceTitle[lang]}</summary>
        <p>{TEXT.scienceRule[lang]}</p>
        <ul>
          <li>{TEXT.govLine[lang].replace("{n}", num(bundle.science.government.records, lang))
            .replace("{w}", num(bundle.science.government.own_works_2021_2025, lang))}</li>
          <li>{TEXT.umbLine[lang].replace("{n}", num(bundle.science.umbrellas.records, lang))
            .replace("{w}", num(bundle.science.umbrellas.own_works_2021_2025, lang))}</li>
          <li>{TEXT.unlocLine[lang].replace("{n}", num(bundle.science.unlocated.records, lang))
            .replace("{w}", num(bundle.science.unlocated.own_works_2021_2025, lang))}</li>
          <li>{TEXT.capLine[lang].replace("{n}", num(bundle.science.top_n_cap, lang))}</li>
        </ul>
        <details>
          <summary>{TEXT.largestGov[lang]}</summary>
          <ul className="small">
            {bundle.science.government.top.map((r) => (
              <li key={r.name}>{r.name}: {num(r.own_works_2021_2025, lang)}</li>
            ))}
          </ul>
        </details>
        <p className="small">{TEXT.ownWorksNote[lang]}</p>
      </details>
      <details>
        <summary>{TEXT.vintageTitle[lang]}</summary>
        <div className="table-scroll">
          <table className="vintages">
            <tbody>
              {inputs.map((i) => (
                <tr key={i.path}>
                  <th scope="row">{i.table_id ?? i.path.split("/").pop()}</th>
                  <td>{i.source}</td>
                  <td>{i.data_year ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small">{TEXT.built[lang]} {bundle.provenance.built_at}</p>
      </details>
      <details onToggle={(e) => setPreservationOpen(e.currentTarget.open)}>
        <summary>{PRESERVATION_TITLE[lang]}</summary>
        <PreservationRecord lang={lang} active={preservationOpen} />
      </details>
      <details>
        <summary>{TEXT.aboutTitle[lang]}</summary>
        <p>{TEXT.about[lang]}</p>
        <p className="disclaimer">{t("disclaimer", lang)}</p>
      </details>
      <details>
        <summary>{TEXT.feedbackTitle[lang]}</summary>
        {FEEDBACK_URL
          ? <p><a href={`${FEEDBACK_URL}?lang=${lang}`} target="_blank" rel="noreferrer">{TEXT.feedbackLink[lang]}</a></p>
          : <p>{TEXT.feedbackNone[lang]}</p>}
      </details>
    </>
  );
}
