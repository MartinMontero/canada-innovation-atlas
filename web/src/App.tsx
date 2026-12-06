import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Explorer } from "./components/Explorer";
import { Findings } from "./components/Findings";
import { HexMap, gridBounds, type Bounds, type PresetId } from "./components/HexMap";
import { AboutCard } from "./components/AboutCard";
import { FieldGuide } from "./components/FieldGuide";
import { ABOUT, type GuideTab } from "./guide";
import { LegendCard, LensRail, Modal, SHELL, TopBar, WelcomeCard } from "./components/Shell";
import { Inspector } from "./components/Inspector";
import { Rankings } from "./components/Rankings";
import { loadBundle, loadInset } from "./data";
import { key } from "./hex";
import { t } from "./i18n";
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
const WELCOME_KEY = "atlas-welcome-v1";
// The 3D globe (Cesium, ~4 MB) loads only when someone opens it.
const GlobeView = lazy(() => import("./components/GlobeView"));
type View = "map" | "globe";
// Ask the atlas is a separate chunk that exists only in builds made with VITE_ASK=1.
const ASK_ON = import.meta.env.VITE_ASK === "1";
const AskPanel = ASK_ON ? lazy(() => import("./components/AskPanel").then((m) => ({ default: m.AskPanel }))) : null;
const initialView = (): View => (new URLSearchParams(window.location.search).get("view") === "globe" ? "globe" : "map");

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
  const [guideOpen, setGuideOpen] = useState(false);
  const [guideTab, setGuideTab] = useState<GuideTab>("chain");
  const [guideFocus, setGuideFocus] = useState<string | null>(null);
  const openGuide = (tab: GuideTab = "chain", focus: string | null = null) => {
    setGuideTab(tab);
    setGuideFocus(focus);
    setGuideOpen(true);
  };
  const [preset, setPreset] = useState<PresetId>("national");
  const [view, setView] = useState<View>(initialView);
  const [globeNotice, setGlobeNotice] = useState(false);
  const [welcome, setWelcome] = useState<boolean>(() => {
    try { return localStorage.getItem(WELCOME_KEY) !== "1"; } catch { return true; }
  });
  const [explorerOpen, setExplorerOpen] = useState(false);
  const [askOpen, setAskOpen] = useState(false);
  const [askMounted, setAskMounted] = useState(false);
  const askBtn = useRef<HTMLButtonElement>(null);
  const openAsk = () => { setAskMounted(true); setAskOpen(true); };
  const closeAsk = useCallback(() => { setAskOpen(false); askBtn.current?.focus(); }, []);
  const [railOpen, setRailOpen] = useState(false);
  // Phones open on the map; the About card waits behind its chip.
  const [aboutOpen, setAboutOpen] = useState(() => window.innerWidth >= 900);
  const [vw, setVw] = useState(() => window.innerWidth);
  useEffect(() => {
    const on = () => setVw(window.innerWidth);
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  const [inset, setInset] = useState<Grid | null>(null);
  const [fitRequest, setFitRequest] = useState<{ bounds: Bounds; seq: number } | null>(null);
  const [tourIndex, setTourIndex] = useState<number | null>(null);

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

  // Screen space covered by the floating panels, so fits centre the map in what is left.
  const safe = useMemo(() => vw < 900
    ? { top: 64, right: 0, bottom: 0, left: 0 }
    : { top: 78, right: selection !== null || aboutOpen ? 400 : 0, bottom: 0, left: vw >= 1500 ? 380 : 210 }, [vw, selection, aboutOpen]);
  // The globe is framed clear of the legend card too (216 px + 300 px wide), not just the rail:
  // a tilted globe has no empty margin to hide it in, so Halifax or Toronto would sit under it.
  // While touring, the caption covers the top of the screen; frame the finding below it.
  const touring = tourIndex !== null;
  const globeSafe = useMemo(() => {
    // Phones: the caption takes about 250 px at the top and the legend (Tour button) up to 40% at the bottom.
    if (vw < 900) return touring ? { ...safe, top: 260, bottom: Math.round(window.innerHeight * 0.4) } : safe;
    return { ...safe, top: touring ? 240 : safe.top, left: Math.max(safe.left, 524) };
  }, [vw, safe, touring]);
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

  const stopTour = useCallback(() => {
    setTourIndex(null);
    setHighlight(null);
  }, []);

  useEffect(() => {
    if (tourIndex === null || !bundle) return;
    const finding = bundle.findings[tourIndex];
    if (!finding) { stopTour(); return; }
    if (bundle.layers[finding.layer]?.display) setLens(finding.layer as LensId);
    pickFinding(finding);
  }, [tourIndex, bundle, pickFinding, stopTour]);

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

  // Switch between the 2D hex map and the 3D globe; keep ?view= in the address so it can be shared.
  const switchView = (v: View) => {
    if (v === "globe") setGlobeNotice(false);
    setView(v);
    const u = new URL(window.location.href);
    if (v === "globe") u.searchParams.set("view", "globe"); else u.searchParams.delete("view");
    window.history.replaceState(null, "", u);
  };

  if (error) return <main className="status"><p>{t("loadError", lang)}</p><pre>{error}</pre></main>;
  if (!bundle || !lensStyle || !stats) return <main className="status"><p>{t("loading", lang)}</p></main>;

  const welcomeDone = () => {
    setWelcome(false);
    try { localStorage.setItem(WELCOME_KEY, "1"); } catch { /* storage unavailable */ }
  };
  const paneOpen = selection !== null || aboutOpen;
  const tourFinding = tourIndex === null ? null : bundle.findings[tourIndex] ?? null;
  const findCity = (id: string) => selectAndFit({ level: "cma", id });

  return (
    <div className={`app-shell${paneOpen ? " has-pane" : ""}`}>
      <a className="skip" href="#map">{t("skip", lang)}</a>
      <h1 className="visually-hidden">{t("title", lang)}</h1>
      <div className="map-stage" id="map">
        {view === "globe"
          ? <Suspense fallback={<div className="globe-busy">{lang === "en" ? "Loading the 3D globe…" : "Chargement du globe 3D…"}</div>}>
              <GlobeView bundle={bundle} lens={lensStyle} lensId={lens} lang={lang} selection={selection}
                         inset={inset} fitRequest={fitRequest} onSelect={setSelection} safe={globeSafe}
                         onFallback={() => { setGlobeNotice(true); switchView("map"); }} />
            </Suspense>
          : <HexMap bundle={bundle} lens={lensStyle} lang={lang} selection={selection} highlight={highlight}
                    inset={inset} fitRequest={fitRequest} onSelect={setSelection} safe={safe} />}
      </div>

      <TopBar bundle={bundle} lang={lang} lens={lens} onFind={findCity} onStories={() => setWelcome(true)}
              onExplorer={() => setExplorerOpen(true)} onGuide={() => openGuide()} onMenu={() => setRailOpen(!railOpen)}
              onLang={() => setLang(lang === "en" ? "fr" : "en")} view={view} onView={switchView}
              onAsk={ASK_ON ? openAsk : undefined} askRef={askBtn} />
      {globeNotice && <p className="globe-fallback" role="status">{SHELL.globeUnavailable[lang]}</p>}

      <LensRail bundle={bundle} lang={lang} lens={lens} open={railOpen} onClose={() => setRailOpen(false)}
                onLens={(l) => { if (l === "terrain" || bundle.layers[l]?.display) setLens(l); }}
                presets={PRESETS} preset={preset} onPreset={(id) => { const p = PRESETS.find((x) => x.id === id); if (p) void goPreset(p); }} />

      <LegendCard bundle={bundle} lang={lang} lens={lens} style={lensStyle} onGuide={() => openGuide("read")}
                  globe={view === "globe"} onTour={() => setTourIndex(0)} />
      {view === "globe" && tourFinding && (
        <section className="tour-caption" aria-label={tourFinding.title[lang]} aria-live="polite">
          <h2>{tourFinding.title[lang]}</h2>
          <p>{tourFinding.text[lang]}</p>
          <div className="tour-controls">
            <button type="button" disabled={tourIndex === 0} onClick={() => setTourIndex((i) => Math.max(0, (i ?? 0) - 1))}>{SHELL.previousFinding[lang]}</button>
            <button type="button" disabled={tourIndex === bundle.findings.length - 1} onClick={() => setTourIndex((i) => Math.min(bundle.findings.length - 1, (i ?? 0) + 1))}>{SHELL.nextFinding[lang]}</button>
            <button type="button" onClick={stopTour}>{SHELL.stopTour[lang]}</button>
          </div>
        </section>
      )}
      {inset && <span className="detail-badge">{t("detail10", lang)}</span>}

      <div className="pane">
        {selection
          ? <Inspector bundle={bundle} selection={selection} lang={lang} wondersByCma={wondersByCma}
                       onClose={() => setSelection(null)} />
          : aboutOpen
            ? <AboutCard bundle={bundle} lang={lang} onGuide={() => openGuide()} onClose={() => setAboutOpen(false)}
                         onExample={() => openGuide("chain", "Patents leaking abroad")} />
            : <button type="button" className="about-chip" onClick={() => setAboutOpen(true)}>{ABOUT.title[lang]}</button>}
      </div>

      {AskPanel && askMounted && (
        <Suspense fallback={null}>
          <AskPanel lang={lang} selection={selection} lens={lens} open={askOpen}
                    onSelect={(s) => { selectAndFit(s); if (vw <= 900) closeAsk(); }} onClose={closeAsk} />
        </Suspense>
      )}

      <Modal open={explorerOpen} onClose={() => setExplorerOpen(false)} labelledBy="explorer-title" className="explorer-modal">
        <header className="modal-head">
          <h2 id="explorer-title">{SHELL.explorer[lang]}</h2>
          <button type="button" className="round-btn" onClick={() => setExplorerOpen(false)} aria-label={t("close", lang)}>×</button>
        </header>
        <div className="tabs" role="tablist">
          {(["findings", "rankings", "explorer"] as Panel[]).map((p) => (
            <button key={p} type="button" role="tab" aria-selected={panel === p} onClick={() => setPanel(p)}>{t(p, lang)}</button>
          ))}
        </div>
        <div className="modal-body">
          {panel === "findings" && <Findings findings={bundle.findings} lang={lang} nCma={stats.nCma} active={highlight}
                                             onPick={(f) => { pickFinding(f); if (f) setExplorerOpen(false); }} />}
          {panel === "rankings" && <Rankings bundle={bundle} lang={lang} selection={selection}
                                             onSelect={(s) => { selectAndFit(s); setExplorerOpen(false); }} />}
          {panel === "explorer" && <Explorer bundle={bundle} lang={lang} selection={selection}
                                             onSelect={(s) => { selectAndFit(s); setExplorerOpen(false); }} />}
        </div>
      </Modal>

      <WelcomeCard bundle={bundle} lang={lang} open={welcome} onClose={welcomeDone} findings={bundle.findings.slice(0, 2)}
                   onFinding={(f) => { welcomeDone(); pickFinding(f); }}
                   onChain={() => { welcomeDone(); openGuide("chain"); }} />
      <FieldGuide bundle={bundle} lang={lang} open={guideOpen} tab={guideTab} focus={guideFocus}
                  onTab={setGuideTab} onClose={() => setGuideOpen(false)}
                  onLens={(l) => { if (l === "terrain" || bundle.layers[l]?.display) setLens(l); }}
                  onPreset={(id) => { const p = PRESETS.find((x) => x.id === id); if (p) void goPreset(p); }} />
    </div>
  );
}
