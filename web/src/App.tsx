import { useCallback, useEffect, useMemo, useState } from "react";
import { Explorer } from "./components/Explorer";
import { Findings } from "./components/Findings";
import { HexMap, gridBounds, type Bounds, type PresetId } from "./components/HexMap";
import { HowToRead } from "./components/HowToRead";
import { Inspector } from "./components/Inspector";
import { Rankings } from "./components/Rankings";
import { loadBundle, loadInset } from "./data";
import { key } from "./hex";
import { LAYER_REASON_FR, LENSES, t } from "./i18n";
import { buildLens } from "./lens";
import { computeStats } from "./stats";
import type { Bundle, Finding, Grid, Lang, LensId, Selection, Wonder } from "./types";

const PRESETS: { id: PresetId; en: string; fr: string; inset?: string; pr?: string[] }[] = [
  { id: "national", en: "Canada", fr: "Canada" },
  { id: "qc_windsor", en: "Windsor–Québec", fr: "Windsor–Québec", inset: "qc_windsor" },
  { id: "bc_coast", en: "BC coast", fr: "Côte de la C.-B.", inset: "bc_coast" },
  { id: "ab_corridor", en: "Calgary–Edmonton", fr: "Calgary–Edmonton", inset: "ab_corridor" },
  { id: "atlantic", en: "Atlantic", fr: "Atlantique", pr: ["10", "11", "12", "13"] },
  { id: "north", en: "North", fr: "Nord", pr: ["60", "61", "62"] },
];

type Panel = "findings" | "rankings" | "explorer";

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem("atlas-lang");
    if (saved === "en" || saved === "fr") return saved;
  } catch {
    /* storage unavailable: fall through */
  }
  return navigator.language?.toLowerCase().startsWith("fr") ? "fr" : "en";
}

export function App() {
  const [bundle, setBundle] = useState<Bundle | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lang, setLang] = useState<Lang>(initialLang);
  const [lens, setLens] = useState<LensId>("economy_gdp");
  const [selection, setSelection] = useState<Selection>(null);
  const [highlight, setHighlight] = useState<Finding | null>(null);
  const [panel, setPanel] = useState<Panel>("findings");
  const [howto, setHowto] = useState(false);
  const [preset, setPreset] = useState<PresetId>("national");
  const [inset, setInset] = useState<Grid | null>(null);
  const [fitRequest, setFitRequest] = useState<{ bounds: Bounds; seq: number } | null>(null);

  useEffect(() => {
    loadBundle().then(setBundle).catch((e: unknown) => setError(String(e)));
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = t("title", lang);
    try {
      localStorage.setItem("atlas-lang", lang);
    } catch {
      /* ignore */
    }
  }, [lang]);

  const lensStyle = useMemo(() => (bundle ? buildLens(bundle, lens) : null), [bundle, lens]);
  const stats = useMemo(() => (bundle ? computeStats(bundle) : null), [bundle]);

  const wondersByCma = useMemo(() => {
    const m = new Map<string, Wonder[]>();
    if (!bundle) return m;
    const c = bundle.grid.columns;
    const idx = new Map<string, number>();
    for (let i = 0; i < c.q.length; i++) idx.set(key(c.q[i]!, c.r[i]!), i);
    for (const w of bundle.features.wonders.items) {
      const i = idx.get(key(w.q, w.r));
      const cma = i === undefined ? null : c.cma[i];
      if (cma) m.set(cma, [...(m.get(cma) ?? []), w]);
    }
    return m;
  }, [bundle]);

  const fitTo = useCallback((b: Bounds) => setFitRequest((f) => ({ bounds: b, seq: (f?.seq ?? 0) + 1 })), []);

  const regionBounds = useCallback((s: Selection): Bounds | null => {
    if (!bundle || !s) return null;
    const c = bundle.grid.columns;
    const col = s.level === "pr" ? c.pr : s.level === "er" ? c.er : c.cma;
    const b = gridBounds(bundle.grid, (i) => col[i] === s.id);
    if (!Number.isFinite(b[0])) {
      const city = bundle.features.cities.find((x) => x.id === s.id);
      if (!city) return null;
      const d = bundle.grid.meta.spacing_m;
      const x = d * (city.q + city.r / 2);
      const y = 1.5 * (d / Math.sqrt(3)) * city.r;
      return [x - 4 * d, y - 4 * d, x + 4 * d, y + 4 * d];
    }
    const pad = Math.max(0, 6 * bundle.grid.meta.spacing_m - (b[2] - b[0])) / 2;
    return [b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad];
  }, [bundle]);

  const selectAndFit = useCallback((s: Selection) => {
    setSelection(s);
    const b = regionBounds(s);
    if (b) fitTo(b);
  }, [regionBounds, fitTo]);

  const pickFinding = useCallback((f: Finding | null) => {
    setHighlight(f);
    if (!f || !bundle) return;
    const c = bundle.grid.columns;
    const ids = new Set(f.highlight.ids);
    const col = f.highlight.level === "pr" ? c.pr : f.highlight.level === "er" ? c.er : c.cma;
    const b = gridBounds(bundle.grid, (i) => ids.has(col[i] ?? ""));
    if (Number.isFinite(b[0])) fitTo(b);
  }, [bundle, fitTo]);

  const goPreset = useCallback(async (p: (typeof PRESETS)[number]) => {
    if (!bundle) return;
    setPreset(p.id);
    if (p.inset) {
      const g = await loadInset(p.inset);
      setInset(g);
      fitTo(gridBounds(g));
    } else {
      setInset(null);
      const prs = p.pr ? new Set(p.pr) : null;
      fitTo(gridBounds(bundle.grid, prs ? (i) => prs.has(bundle.grid.columns.pr[i]!) : undefined));
    }
  }, [bundle, fitTo]);

  if (error) return <main className="status"><p>{t("loadError", lang)}</p><pre>{error}</pre></main>;
  if (!bundle || !lensStyle || !stats) return <main className="status"><p>{t("loading", lang)}</p></main>;

  const lensReason = (id: string) => (lang === "fr" ? LAYER_REASON_FR[id] : bundle.layers[id]?.reason) ?? "";

  return (
    <div className="app">
      <a className="skip" href="#map">{t("skip", lang)}</a>
      <header className="top">
        <div className="brand">
          <h1>{t("title", lang)}</h1>
          <p>{t("subtitle", lang)}</p>
        </div>
        <div className="controls">
          <label className="lens-ctl">
            <span>{t("lens", lang)}</span>
            <select value={lens} onChange={(e) => {
              // Defence in depth: never switch to a gated lens, even if the disabled option is bypassed.
              const next = e.target.value as LensId;
              if (next === "terrain" || bundle.layers[next]?.display) setLens(next);
              else e.target.value = lens;
            }}>
              {LENSES.map((l) => {
                const shown = l.id === "terrain" || bundle.layers[l.id]?.display;
                return (
                  <option key={l.id} value={l.id} disabled={!shown} title={shown ? undefined : lensReason(l.id)}>
                    {l[lang]}{shown ? "" : ` — ${t("hiddenLens", lang)}`}
                  </option>
                );
              })}
            </select>
          </label>
          <button type="button" onClick={() => setHowto(true)}>{t("howToRead", lang)}</button>
          <a className="button-link" href={`godot/index.html?lang=${lang}&lens=${lens}`}
             title={t("view4xLabel", lang)}>{t("view4x", lang)}</a>
          <button type="button" lang={lang === "en" ? "fr" : "en"} aria-label={t("languageLabel", lang)}
                  onClick={() => setLang(lang === "en" ? "fr" : "en")}>{t("language", lang)}</button>
        </div>
      </header>

      <nav className="presets" aria-label={t("zoom", lang)}>
        {PRESETS.map((p) => (
          <button key={p.id} type="button" aria-pressed={preset === p.id} onClick={() => void goPreset(p)}>
            {p[lang]}{p.inset ? " ·10" : ""}
          </button>
        ))}
        {inset && <span className="badge detail">{t("detail10", lang)}</span>}
      </nav>

      <div className="main">
        <div className="map-col" id="map">
          <HexMap bundle={bundle} lens={lensStyle} lang={lang} selection={selection} highlight={highlight}
                  inset={inset} fitRequest={fitRequest} onSelect={setSelection} />
          <div className="legend" aria-label={t("legend", lang)}>
            {lensStyle.legend(lang).map((it) => (
              <div key={it.label} className="legend-item">
                <span className="swatch" style={{ background: it.color }} aria-hidden="true" />
                {it.label}
              </div>
            ))}
            <div className="legend-item"><span className="swatch wonder" aria-hidden="true">◆</span>{t("wonders", lang)}</div>
            {bundle.layers.cluster_beacons?.display && (
              <div className="legend-item"><span className="swatch beacon" aria-hidden="true">◆</span>{t("beacons", lang)}</div>
            )}
            {bundle.layers.ai_compute?.display && (
              <div className="legend-item">
                <span className="swatch compute" aria-hidden="true" />
                {t("aiCompute", lang)} ·{" "}
                <a href="https://bc-aicompass.ca/" target="_blank" rel="noreferrer">{t("aiComputeCredit", lang)}</a>
              </div>
            )}
          </div>
        </div>
        <Inspector bundle={bundle} selection={selection} lang={lang} wondersByCma={wondersByCma}
                   onClose={() => setSelection(null)} />
      </div>

      <section className="panel">
        <div className="tabs" role="tablist">
          {(["findings", "rankings", "explorer"] as Panel[]).map((p) => (
            <button key={p} type="button" role="tab" aria-selected={panel === p} onClick={() => setPanel(p)}>{t(p, lang)}</button>
          ))}
        </div>
        {panel === "findings" && <Findings findings={bundle.findings} lang={lang} nCma={stats.nCma} active={highlight} onPick={pickFinding} />}
        {panel === "rankings" && <Rankings bundle={bundle} lang={lang} selection={selection} onSelect={selectAndFit} />}
        {panel === "explorer" && <Explorer bundle={bundle} lang={lang} selection={selection} onSelect={selectAndFit} />}
      </section>

      <footer className="foot">
        <p>{t("disclaimer", lang)}</p>
      </footer>
      <HowToRead bundle={bundle} lang={lang} open={howto} onClose={() => setHowto(false)} />
    </div>
  );
}
