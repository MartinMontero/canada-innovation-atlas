// App shell in the style of a strategy map: top bar (modes, headline counts, search, actions), a grouped
// lens rail, a floating legend card and a welcome card that opens once. Every number shown here is
// counted from the bundle; labels and explanations are words only.
import { useEffect, useMemo, useRef, useState, type ReactNode, type Ref } from "react";
import { ABOUT } from "../guide";
import { RAMP } from "../colors";
import { layerReason, LENSES, METRIC_LABELS, colon, num, period, t } from "../i18n";
import type { LegendItem, LensStyle } from "../lens";
import type { Bundle, Finding, Lang, LensId } from "../types";
import { Icon } from "./GuideVisuals";

export const SHELL = {
  modeAnalysis: { en: "Innovation analysis", fr: "Analyse de l'innovation" },
  modeGame: { en: "Economy map", fr: "Carte économique" },
  gameTag: { en: "GAME STYLE", fr: "STYLE JEU" },
  globe: { en: "3D globe", fr: "Globe 3D" },
  globeTag: { en: "BETA", fr: "BÊTA" },
  globeSoon: { en: "The same hexes on a 3D globe, raised by their legend class, over real terrain.", fr: "Les mêmes hexagones sur un globe 3D, surélevés selon leur classe de légende, sur le vrai relief." },
  globeHeight: { en: "On the globe, taller hexes are in higher classes. Grey hexes have no ranked value and stay low.", fr: "Sur le globe, les hexagones plus hauts sont dans des classes plus élevées. Les gris n'ont pas de valeur classée et restent bas." },
  globeTerrain: { en: "On the globe, the terrain lens shows real imagery instead of hexes.", fr: "Sur le globe, la lentille du relief montre l'imagerie réelle au lieu des hexagones." },
  heightScale: { en: "Column height by legend class", fr: "Hauteur des colonnes par classe de légende" },
  tour: { en: "Tour", fr: "Visite" },
  tourFindings: { en: "Tour key findings", fr: "Visiter les constats clés" },
  previousFinding: { en: "Previous finding", fr: "Constat précédent" },
  nextFinding: { en: "Next finding", fr: "Constat suivant" },
  stopTour: { en: "Stop tour", fr: "Arrêter la visite" },
  globeUnavailable: { en: "3D is not available on this device; showing the 2D map.", fr: "La 3D n’est pas disponible sur cet appareil; la carte 2D est affichée." },
  find: { en: "Find a city", fr: "Trouver une ville" },
  stories: { en: "Stories", fr: "Histoires" },
  explorer: { en: "Explorer", fr: "Explorateur" },
  guide: { en: "Field guide", fr: "Guide pratique" },
  maps: { en: "Maps", fr: "Cartes" },
  places: { en: "Places", fr: "Lieux" },
  comingLater: { en: "coming with better data", fr: "à venir avec de meilleures données" },
  statCma: { en: "metropolitan areas", fr: "régions métropolitaines" },
  statCities: { en: "cities on the map", fr: "villes sur la carte" },
  statWonders: { en: "University Wonders", fr: "Merveilles universitaires" },
  statClusters: { en: "innovation clusters", fr: "grappes d'innovation" },
  quality: { en: "Data", fr: "Données" },
  source: { en: "Source", fr: "Source" },
  howRead: { en: "How to read this map", fr: "Comment lire cette carte" },
  markers: { en: "On the map", fr: "Sur la carte" },
  welcomeKicker: { en: "ATLAS OF CANADIAN INNOVATION", fr: "ATLAS DE L'INNOVATION CANADIENNE" },
  welcomeTitle: { en: "Where do Canadian ideas become companies, and where do they stall?", fr: "Où les idées canadiennes deviennent-elles des entreprises, et où calent-elles?" },
  welcomeNote: {
    en: "Some layers are official statistics, some are estimates (≈), and some are still blocked and say why. Every figure shows its source; the field guide sets out the method. Corrections are welcome.",
    fr: "Certaines couches sont des statistiques officielles, d'autres des estimations (≈), et d'autres sont encore bloquées et disent pourquoi. Chaque chiffre indique sa source; le guide pratique expose la méthode. Les corrections sont bienvenues.",
  },
  pickStart: { en: "Pick a start", fr: "Choisissez un point de départ" },
  exploreSelf: { en: "Explore the map yourself", fr: "Explorer la carte vous-même" },
  welcomeFoot: {
    en: "Data built {date}. The economy map, in strategy-game style, is one click away at the top. This card opens only once; Stories brings it back.",
    fr: "Données construites le {date}. La carte économique, en style jeu de stratégie, est à un clic en haut. Cette carte ne s'ouvre qu'une fois; Histoires la ramène.",
  },
  chainStory: { en: "Where the chain breaks: what is live and what is pending", fr: "Où la chaîne se brise : ce qui est en service et ce qui attend" },
  chainStoryLine: { en: "Four stages from lab to scale-up, six diagnoses, and the data each one still needs.", fr: "Quatre étapes du labo à l'expansion, six diagnostics, et les données qu'il manque à chacun." },
  gameStory: { en: "The economy map, game style", fr: "La carte économique, style jeu" },
  gameStoryLine: { en: "Cities as banners with gold, science, industry and growth yields.", fr: "Les villes en bannières avec leurs rendements : or, science, industrie et croissance." },
  findings: { en: "Key findings", fr: "Constats clés" },
  showOnMap: { en: "Show on map", fr: "Voir sur la carte" },
  close: { en: "Close", fr: "Fermer" },
  menu: { en: "Maps and places", fr: "Cartes et lieux" },
  details: { en: "Details, markers and method", fr: "Détails, repères et méthode" },
  fewer: { en: "Fewer details", fr: "Moins de détails" },
} as const;

type L = Record<Lang, string>;
const tx = (o: L, lang: Lang) => o[lang];

// Lens groups for the rail; ids come from i18n LENSES so labels stay in one place.
const GROUPS: { title: L; items: { id: LensId; icon: string }[] }[] = [
  { title: { en: "Overview", fr: "Aperçu" }, items: [{ id: "terrain", icon: "terrain" }] },
  { title: { en: "Economy", fr: "Économie" }, items: [{ id: "economy_gdp", icon: "gold" }, { id: "business_density", icon: "industry" }, { id: "stem_workforce", icon: "people" }] },
  { title: { en: "Capital", fr: "Capital" }, items: [{ id: "venture_capital", icon: "growth" }, { id: "tech_funding", icon: "chip" }] },
  { title: { en: "Science", fr: "Science" }, items: [{ id: "science", icon: "science" }, { id: "research_chairs", icon: "lab" }, { id: "ai_talent", icon: "spark" }] },
  { title: { en: "Innovation chain", fr: "Chaîne d'innovation" }, items: [{ id: "innovation_chain", icon: "chain" }, { id: "federal_reach", icon: "compare" }, { id: "patents_ip", icon: "shield" }, { id: "intl_patents", icon: "globe" }] },
];

// What kind of data each lens rests on (words, not figures).
const QUALITY: Record<string, L> = {
  terrain: { en: "Official land cover (NRCan 2020)", fr: "Couverture terrestre officielle (RNCan 2020)" },
  economy_gdp: { en: "Official statistics · CAs estimated (≈)", fr: "Statistiques officielles · AR estimées (≈)" },
  business_density: { en: "Official statistics · metropolitan areas only", fr: "Statistiques officielles · RMR seulement" },
  venture_capital: { en: "Industry report · provinces only", fr: "Rapport sectoriel · provinces seulement" },
  science: { en: "Research database (OpenAlex) · re-audited", fr: "Base de données de recherche (OpenAlex) · revérifiée" },
  stem_workforce: { en: "Census 2021 · CMAs and CAs", fr: "Recensement 2021 · RMR et AR" },
  research_chairs: { en: "Council award files · by host institution", fr: "Fichiers des conseils · selon l'établissement hôte" },
  ai_talent: { en: "CIFAR roster · by university and institute", fr: "Liste du CIFAR · selon l'université et l'institut" },
  tech_funding: { en: "Federal agreements · commitments, keyword-tagged", fr: "Ententes fédérales · engagements, repérés par mots clés" },
  patents_ip: { en: "CIPO filings in Canada · by inventor address (home or workplace)", fr: "Demandes à l'OPIC · selon l'adresse de l'inventeur (domicile ou travail)" },
  intl_patents: { en: "OECD REGPAT · by inventor address, census divisions", fr: "REGPAT de l'OCDE · selon l'adresse de l'inventeur, divisions de recensement" },
  federal_reach: { en: "Federal agreements · commitments by recipient", fr: "Ententes fédérales · engagements selon le bénéficiaire" },
  innovation_chain: { en: "Diagnosis from four stages · built from ranks", fr: "Diagnostic sur quatre étapes · fondé sur des rangs" },
};

const LENS_WHAT: Record<string, L> = {
  terrain: { en: "Land cover on equal-area hexagons. Pick a map on the left to colour it by a measure.", fr: "Couverture terrestre sur des hexagones à aires égales. Choisissez une carte à gauche pour la colorer selon une mesure." },
  economy_gdp: { en: "GDP per person in each census metropolitan area, in five equal-sized groups.", fr: "PIB par habitant de chaque RMR, en cinq groupes de même taille." },
  business_density: { en: "Employer business locations per 1,000 people, in five equal-sized groups.", fr: "Établissements employeurs pour 1 000 habitants, en cinq groupes de même taille." },
  venture_capital: { en: "Venture capital per person, by province.", fr: "Capital de risque par habitant, par province." },
  science: { en: "Distinct research works per 100,000 people (2021–2025).", fr: "Publications distinctes pour 100 000 habitants (2021-2025)." },
  stem_workforce: { en: "Share of workers in science, technology, engineering and math occupations, 2021 Census.", fr: "Part des travailleurs dans des professions en sciences, technologie, génie et mathématiques, Recensement de 2021." },
  research_chairs: { en: "Canada Research Chairs and Canada Excellence Research Chairs per 100,000 people, by host institution (2024–25).", fr: "Chaires de recherche du Canada et chaires d'excellence en recherche du Canada pour 100 000 habitants, selon l'établissement hôte (2024-2025)." },
  ai_talent: { en: "Canada CIFAR AI Chairs per 100,000 people, counted once in each place where a chair's university or research institute is (roster on cifar.ca, December 2026).", fr: "Chaires en IA Canada-CIFAR pour 100 000 habitants, comptées une fois dans chaque lieu où se trouve l'université ou l'institut de recherche de la chaire (liste sur cifar.ca, décembre 2026)." },
  tech_funding: { en: "Federal grants and contributions naming AI, quantum or semiconductors, per person per year (commitments, 2021–22 to 2024–25).", fr: "Subventions et contributions fédérales qui mentionnent l'IA, le quantique ou les semi-conducteurs, par habitant et par an (engagements, 2021-2022 à 2024-2025)." },
  patents_ip: { en: "Patent applications filed in Canada per 100,000 people per year (2017–2021 average), by the inventor's address, which is often a workplace. The inspector shows the share owned by Canadians, which mostly reflects who filed, and the share transferred abroad after filing.", fr: "Demandes de brevet déposées au Canada pour 100 000 habitants par an (moyenne 2017-2021), selon l'adresse de l'inventeur, souvent celle du travail. L'inspecteur indique la part détenue par des Canadiens, qui reflète surtout qui a déposé, et la part cédée à l'étranger après le dépôt." },
  intl_patents: { en: "International (PCT) patent applications per 100,000 people per year (annual mean), by inventor address (priority years 2019–2023); the inspector also shows applications to the European Patent Office (2018–2022). Inventors are located by census division, so towns in one division share its rate.", fr: "Demandes de brevet internationales (PCT) pour 100 000 habitants par an (moyenne annuelle), selon l'adresse des inventeurs (années de priorité 2019-2023); l'inspecteur indique aussi les demandes à l'Office européen des brevets (2018-2022). Les inventeurs sont situés par division de recensement : les villes d'une même division partagent son taux." },
  federal_reach: { en: "IRAP, Strategic Innovation Fund and innovation-cluster commitments per person per year (2021–22 to 2024–25).", fr: "Engagements du PARI, du Fonds stratégique pour l'innovation et des grappes d'innovation par habitant et par an (2021-2022 à 2024-2025)." },
  innovation_chain: { en: "Where each city's chain from lab to scale-up breaks, from its four stage ranks.", fr: "Où se brise la chaîne de chaque ville, du labo à l'expansion, selon ses rangs aux quatre étapes." },
};

export function TopBar({ bundle, lang, onFind, onStories, onExplorer, onGuide, onLang, lens, onMenu, view, onView, onAsk, askRef }: {
  bundle: Bundle; lang: Lang; lens: LensId;
  onFind: (id: string) => void; onStories: () => void; onExplorer: () => void; onGuide: () => void; onLang: () => void; onMenu: () => void;
  view: "map" | "globe"; onView: (v: "map" | "globe") => void;
  /** Ask the atlas button; omitted (nothing rendered) unless the site is built with VITE_ASK=1. */
  onAsk?: () => void; askRef?: Ref<HTMLButtonElement>;
}) {
  const nCma = bundle.regions.cma.filter((c) => c.cmatype === "B").length;
  const nCities = bundle.features.cities.length;
  const nWonders = bundle.features.wonders.items.length;
  const nBeacons = bundle.layers.cluster_beacons?.display ? bundle.features.beacons.items.length : 0;
  const [q, setQ] = useState("");
  const names = useMemo(() => bundle.regions.cma.map((c) => ({ id: c.id, name: c.name })).sort((a, b) => a.name.localeCompare(b.name)), [bundle]);
  const submit = (value: string) => {
    const v = value.trim().toLowerCase();
    if (!v) return;
    const hit = names.find((n) => n.name.toLowerCase() === v) ?? names.find((n) => n.name.toLowerCase().startsWith(v));
    if (hit) { onFind(hit.id); setQ(""); }
  };
  return (
    <header className="topbar">
      <button type="button" className="menu-btn" onClick={onMenu} aria-label={tx(SHELL.menu, lang)}><Icon name="menu" /></button>
      <div className="brand-mark">
        <span className="brand-small">{lang === "en" ? "ATLAS OF" : "ATLAS DE"}</span>
        <span className="brand-big">{lang === "en" ? "Canadian Innovation" : "l'innovation canadienne"}</span>
      </div>
      <nav className="modes" aria-label={lang === "en" ? "Map style" : "Style de carte"}>
        <button type="button" className={`mode${view === "map" ? " on" : ""}`} aria-pressed={view === "map"} onClick={() => onView("map")}><Icon name="spark" size={16} />{tx(SHELL.modeAnalysis, lang)}</button>
        <a className="mode" href={`godot/index.html?lang=${lang}&lens=${lens}`}><Icon name="hex" size={16} />{tx(SHELL.modeGame, lang)}<sup>{tx(SHELL.gameTag, lang)}</sup></a>
        <button type="button" className={`mode${view === "globe" ? " on" : ""}`} aria-pressed={view === "globe"} title={tx(SHELL.globeSoon, lang)} onClick={() => onView("globe")}><Icon name="globe" size={16} />{tx(SHELL.globe, lang)}<sup>{tx(SHELL.globeTag, lang)}</sup></button>
      </nav>
      <div className="stats">
        <Stat icon="pin" value={num(nCma, lang)} label={tx(SHELL.statCma, lang)} />
        <Stat icon="gold" value={num(nCities, lang)} label={tx(SHELL.statCities, lang)} />
        <Stat icon="wonder" value={num(nWonders, lang)} label={tx(SHELL.statWonders, lang)} />
        {nBeacons > 0 && <Stat icon="beacon" value={num(nBeacons, lang)} label={tx(SHELL.statClusters, lang)} />}
      </div>
      <form className="find" role="search" onSubmit={(e) => { e.preventDefault(); submit(q); }}>
        <input type="search" list="city-names" value={q} placeholder={tx(SHELL.find, lang)} aria-label={tx(SHELL.find, lang)}
               onChange={(e) => { setQ(e.target.value); if (names.some((n) => n.name === e.target.value)) submit(e.target.value); }} />
        <datalist id="city-names">{names.map((n) => <option key={n.id} value={n.name} />)}</datalist>
      </form>
      <div className="actions">
        <button type="button" onClick={onStories}><Icon name="compass" size={18} /><span>{tx(SHELL.stories, lang)}</span></button>
        <button type="button" onClick={onExplorer}><Icon name="chart" size={18} /><span>{tx(SHELL.explorer, lang)}</span></button>
        <button type="button" onClick={onGuide}><Icon name="info" size={18} /><span>{tx(SHELL.guide, lang)}</span></button>
        {onAsk && <button type="button" ref={askRef} onClick={onAsk} aria-label={lang === "fr" ? "Interroger l'atlas" : "Ask the atlas"}><Icon name="spark" size={18} /><span>{lang === "fr" ? "Interroger l'atlas" : "Ask the atlas"}</span></button>}
        <button type="button" lang={lang === "en" ? "fr" : "en"} aria-label={t("languageLabel", lang)} onClick={onLang}>{lang === "en" ? "FR" : "EN"}</button>
      </div>
    </header>
  );
}

function Stat({ icon, value, label }: { icon: string; value: string; label: string }) {
  return (
    <div className="stat"><Icon name={icon} size={20} /><div><strong>{value}</strong><span>{label}</span></div></div>
  );
}

export function LensRail({ bundle, lang, lens, onLens, presets, preset, onPreset, open, onClose }: {
  bundle: Bundle; lang: Lang; lens: LensId; onLens: (l: LensId) => void;
  presets: { id: string; en: string; fr: string; inset?: string }[]; preset: string; onPreset: (id: string) => void;
  open: boolean; onClose: () => void;
}) {
  const name = (id: LensId) => LENSES.find((l) => l.id === id)?.[lang] ?? id;
  const reason = (id: string) => layerReason(id, bundle.layers[id]?.reason, lang);
  return (
    <aside className={`rail${open ? " open" : ""}`} aria-label={tx(SHELL.menu, lang)}>
      {GROUPS.map((g) => (
        <div key={g.title.en} className="rail-group">
          <h2>{g.title[lang]}</h2>
          {g.items.map((it) => {
            const shown = it.id === "terrain" || !!bundle.layers[it.id]?.display;
            const on = lens === it.id;
            return (
              <button key={it.id} type="button" className={`rail-item${on ? " on" : ""}`} aria-pressed={on} disabled={!shown}
                      title={shown ? undefined : reason(it.id)} onClick={() => { onLens(it.id); onClose(); }}>
                <Icon name={it.icon} size={18} />
                <span>{name(it.id)}{!shown && <small>{tx(SHELL.comingLater, lang)}</small>}</span>
              </button>
            );
          })}
        </div>
      ))}
      <div className="rail-group">
        <h2>{tx(SHELL.places, lang)}</h2>
        <div className="place-chips">
          {presets.map((p) => (
            <button key={p.id} type="button" className={`chip-btn${preset === p.id ? " on" : ""}`} aria-pressed={preset === p.id}
                    onClick={() => { onPreset(p.id); onClose(); }}>{p[lang]}{p.inset ? " · 10 km" : ""}</button>
          ))}
        </div>
      </div>
    </aside>
  );
}

function HeightScale({ items, lang }: { items: LegendItem[]; lang: Lang }) {
  const ranked = items.filter((item) => RAMP.includes(item.color)).slice(0, RAMP.length);
  if (ranked.length !== RAMP.length) return null;
  return (
    <svg className="height-scale" viewBox="0 0 280 112" role="img" aria-label={tx(SHELL.heightScale, lang)}>
      <title>{tx(SHELL.heightScale, lang)}</title>
      {ranked.map((item, i) => {
        const range = item.label.replace(/^.*?:\s*/u, "");
        const parts = range.split(" – ");
        const height = (i + 1) * 9;
        const x = 6 + i * 55;
        return (
          <g key={item.color}>
            <title>{item.label}</title>
            <rect x={x} y={62 - height} width="44" height={height} fill={item.color} stroke="#0f222d" />
            <text x={x + 22} y="78" textAnchor="middle">
              <tspan x={x + 22}>{parts[0]}</tspan>
              {parts[1] && <tspan x={x + 22} dy="13">– {parts[1]}</tspan>}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function LegendCard({ bundle, lang, lens, style, onGuide, globe = false, onTour }: {
  bundle: Bundle; lang: Lang; lens: LensId; style: LensStyle; onGuide: () => void; globe?: boolean; onTour?: () => void;
}) {
  // Phones start with the legend folded to its title so the map shows first.
  const [open, setOpen] = useState(() => window.innerWidth >= 900);
  const [more, setMore] = useState(false);
  const name = LENSES.find((l) => l.id === lens)?.[lang] ?? lens;
  const layer = bundle.layers[lens];
  // Most common year and source among the published values this lens colours.
  const vintage = useMemo(() => {
    if (!style.metric || !style.level) return "";
    const recs = style.level === "pr" ? bundle.regions.pr : bundle.regions.cma.filter((c) => c.cmatype === "B");
    const years = new Map<string, number>();
    const srcs = new Map<string, number>();
    for (const r of recs) {
      const m = r.metrics[style.metric];
      if (m?.status !== "ok") continue;
      years.set(m.year ?? "", (years.get(m.year ?? "") ?? 0) + 1);
      srcs.set(m.source ?? "", (srcs.get(m.source ?? "") ?? 0) + 1);
    }
    const top = (m: Map<string, number>) => [...m.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "";
    const y = top(years);
    const s = top(srcs);
    return [period(y, lang), s].filter(Boolean).join(" · ");
  }, [bundle, style, lang]);
  const items: LegendItem[] = style.legend(lang);
  return (
    <section className={`legend-card${open ? "" : " closed"}`} aria-label={t("legend", lang)}>
      <header>
        <h2>{name}</h2>
        <button type="button" className="round-btn" aria-expanded={open} onClick={() => setOpen(!open)}
                aria-label={open ? tx(SHELL.close, lang) : name}>{open ? "▾" : "▴"}</button>
      </header>
      {open && (
        <>
          {QUALITY[lens] && <span className="quality">{tx(SHELL.quality, lang)}{colon(lang)} {QUALITY[lens]?.[lang]}</span>}
          {LENS_WHAT[lens] && <p className="what">{LENS_WHAT[lens]?.[lang]}</p>}
          <ul className="legend-list">
            {items.map((it) => (
              <li key={it.label}><span className="sw" style={{ background: it.color }} aria-hidden="true" />{it.label}</li>
            ))}
          </ul>
          {globe && <p className="globe-note">{tx(style.metric ? SHELL.globeHeight : SHELL.globeTerrain, lang)}</p>}
          {globe && style.metric && <HeightScale items={items} lang={lang} />}
          {globe && onTour && <button type="button" className="tour-btn" onClick={onTour} aria-label={tx(SHELL.tourFindings, lang)}>{tx(SHELL.tour, lang)}</button>}
          {vintage && <p className="src"><strong>{tx(SHELL.source, lang)}{colon(lang)}</strong> {vintage}</p>}
          <button type="button" className="link-btn" aria-expanded={more} onClick={() => setMore(!more)}>
            {more ? tx(SHELL.fewer, lang) : tx(SHELL.details, lang)}
          </button>
          {more && <>
          {layer?.scope && <p className="note">{layer.scope}</p>}
          {(layer?.caveats ?? []).map((c) => <p key={c} className="note" lang="en">{c}</p>)}
          {style.metric && <p className="src">{METRIC_LABELS[style.metric]?.[lang] ?? ""}</p>}
          <h3>{tx(SHELL.markers, lang)}</h3>
          <ul className="legend-list markers">
            <li><span className="mk wonder" aria-hidden="true">◆</span>{t("wonders", lang)}</li>
            {bundle.layers.cluster_beacons?.display && <li><span className="mk beacon" aria-hidden="true">◆</span>{t("beacons", lang)}</li>}
            {bundle.layers.ai_compute?.display && (
              <li><span className="mk compute" aria-hidden="true" />{t("aiCompute", lang)} · <a href="https://bc-aicompass.ca/" target="_blank" rel="noreferrer">{t("aiComputeCredit", lang)}</a></li>
            )}
          </ul>
          <button type="button" className="link-btn" onClick={onGuide}>{tx(SHELL.howRead, lang)}</button>
          <p className="disc">{t("disclaimer", lang)}</p>
          </>}
        </>
      )}
    </section>
  );
}

export function Modal({ open, onClose, labelledBy, className, children }: {
  open: boolean; onClose: () => void; labelledBy: string; className?: string; children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return <dialog ref={ref} className={`modal ${className ?? ""}`} onClose={onClose} aria-labelledby={labelledBy}>{children}</dialog>;
}

export function WelcomeCard({ bundle, lang, open, onClose, onFinding, onChain, findings }: {
  bundle: Bundle; lang: Lang; open: boolean; onClose: () => void;
  onFinding: (f: Finding) => void; onChain: () => void; findings: Finding[];
}) {
  const date = bundle.provenance.built_at.slice(0, 10);
  const icons: Record<string, string> = { economy: "gold", business: "industry", venture: "growth", science: "science", rd: "lab" };
  const iconFor = (f: Finding) => {
    const k = Object.keys(icons).find((x) => f.layer.includes(x) || f.metric.includes(x) || f.id.includes(x));
    return k ? icons[k]! : "spark";
  };
  return (
    <Modal open={open} onClose={onClose} labelledBy="welcome-title" className="welcome">
      <button type="button" className="round-btn corner" onClick={onClose} aria-label={tx(SHELL.close, lang)}>×</button>
      <p className="kicker">{tx(SHELL.welcomeKicker, lang)}</p>
      <h2 id="welcome-title">{tx(SHELL.welcomeTitle, lang)}</h2>
      <p className="lead">{ABOUT.lead[lang]} {tx(SHELL.pickStart, lang)}.</p>
      <p className="beta-note">{tx(SHELL.welcomeNote, lang)}</p>
      <div className="starts">
        <button type="button" className="start" onClick={onChain}>
          <Icon name="chain" size={24} /><span><strong>{tx(SHELL.chainStory, lang)}</strong><span>{tx(SHELL.chainStoryLine, lang)}</span></span>
        </button>
        {findings.map((f) => (
          <button key={f.id} type="button" className="start" onClick={() => onFinding(f)}>
            <Icon name={iconFor(f)} size={24} /><span><strong>{f.title[lang]}</strong><span>{f.text[lang]}</span></span>
          </button>
        ))}
        <a className="start" href={`godot/index.html?lang=${lang}`}>
          <Icon name="hex" size={24} /><span><strong>{tx(SHELL.gameStory, lang)}</strong><span>{tx(SHELL.gameStoryLine, lang)}</span></span>
        </a>
      </div>
      <button type="button" className="link-btn" onClick={onClose}>{tx(SHELL.exploreSelf, lang)}</button>
      <p className="foot-note">{tx(SHELL.welcomeFoot, lang).replace("{date}", date)}</p>
    </Modal>
  );
}
