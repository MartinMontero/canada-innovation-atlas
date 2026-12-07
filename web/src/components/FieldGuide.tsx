import { useEffect, useMemo, useRef, useState } from "react";
import { CHAIN, GUIDE, NUMBERS, READ, REACH, STAGES4, YIELDS, type GuideTab } from "../guide";
import { layerReason, METRIC_LABELS, OUTCOMES, STAGES, num, t } from "../i18n";
import { computeStats } from "../stats";
import type { Bundle, Lang, LensId } from "../types";
import { ChainFlow, HexArea, Icon, PatternBars, PercentileMeter, ReachQuadrant, StatusBar } from "./GuideVisuals";
import { Reference } from "./HowToRead";

interface Props {
  bundle: Bundle;
  lang: Lang;
  open: boolean;
  tab: GuideTab;
  focus?: string | null; // a diagnosis id to open (e.g. "Patents leaking abroad")
  onTab: (t: GuideTab) => void;
  onClose: () => void;
  onLens: (l: LensId) => void;
  onPreset: (id: string) => void;
}

const TABS: GuideTab[] = ["chain", "reach", "yields", "read", "limits"];
const fill = (s: string, m: Record<string, string>) => Object.entries(m).reduce((a, [k, v]) => a.split(`{${k}}`).join(v), s);

export function FieldGuide({ bundle, lang, open, tab, focus, onTab, onClose, onPreset }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog ref={ref} className="guide" onClose={onClose} aria-labelledby="guide-title">
      <header className="guide-head">
        <div>
          <h2 id="guide-title">{GUIDE.title[lang]}</h2>
          <p>{GUIDE.subtitle[lang]}</p>
        </div>
        <button type="button" className="icon-btn" onClick={onClose} aria-label={t("close", lang)}>×</button>
      </header>
      <nav className="guide-tabs" role="tablist" aria-label={GUIDE.title[lang]}>
        {TABS.map((id) => (
          <button key={id} type="button" role="tab" id={`gt-${id}`} aria-selected={tab === id} aria-controls={`gp-${id}`}
                  onClick={() => onTab(id)}>{GUIDE.tabs[id][lang]}</button>
        ))}
      </nav>
      <div className="guide-body" role="tabpanel" id={`gp-${tab}`} aria-labelledby={`gt-${tab}`}>
        {tab === "chain" && <ChainTab bundle={bundle} lang={lang} focus={focus} />}
        {tab === "reach" && <ReachTab bundle={bundle} lang={lang} />}
        {tab === "yields" && <YieldsTab bundle={bundle} lang={lang} />}
        {tab === "read" && <ReadTab bundle={bundle} lang={lang} onPreset={(p) => { onPreset(p); onClose(); }} />}
        {tab === "limits" && <div className="reference"><Reference bundle={bundle} lang={lang} /></div>}
      </div>
    </dialog>
  );
}

function Status({ live, lang, children }: { live: boolean; lang: Lang; children: React.ReactNode }) {
  return (
    <p className={`status-line ${live ? "live" : "pending"}`}>
      <span className="dot" aria-hidden="true" />
      <strong>{live ? GUIDE.live[lang] : GUIDE.pending[lang]}</strong> {children}
    </p>
  );
}

function Practical({ ground, ask, lang }: { ground: string; ask: string; lang: Lang }) {
  return (
    <div className="practical">
      <p className="tag">{GUIDE.editorial[lang]}</p>
      <div className="practical-row"><Icon name="pin" size={18} /><div><strong>{GUIDE.onGround[lang]}</strong><p>{ground}</p></div></div>
      <div className="practical-row"><Icon name="lens" size={18} /><div><strong>{GUIDE.ask[lang]}</strong><p>{ask}</p></div></div>
    </div>
  );
}

function ChainTab({ bundle, lang, focus }: { bundle: Bundle; lang: Lang; focus?: string | null }) {
  const regions = bundle.scores.cma.regions;
  const scored = useMemo(() => Object.fromEntries(STAGES4.map((s) => [
    s.id, regions.filter((r) => r.stages[s.id].score !== null && (s.id !== "science" || bundle.layers.science?.display)).length,
  ])), [bundle, regions]);
  const status = Object.fromEntries(STAGES4.map((s) => [s.id, (scored[s.id] ?? 0) > 0 ? "live" : "pending"])) as Record<string, "live" | "pending">;
  const outcomes = useMemo(() => {
    const m = new Map<string, number>();
    for (const r of [...bundle.scores.cma.regions, ...bundle.scores.er.regions]) m.set(r.track1.outcome.label, (m.get(r.track1.outcome.label) ?? 0) + 1);
    return m;
  }, [bundle]);
  const [stage, setStage] = useState<string>("science");
  const [open, setOpen] = useState<string | null>(focus ?? null);
  useEffect(() => { if (focus) setOpen(focus); }, [focus]);
  useEffect(() => {
    if (open) document.getElementById(`dx-${open.replace(/\W+/g, "-")}`)?.scrollIntoView({ block: "nearest" });
  }, [open]);
  const live = STAGES4.filter((s) => status[s.id] === "live").map((s) => STAGES[s.id]?.[lang] ?? s.id);
  const pending = STAGES4.filter((s) => status[s.id] === "pending").map((s) => STAGES[s.id]?.[lang] ?? s.id);
  const st = STAGES4.find((s) => s.id === stage)!;

  return (
    <div className="model">
      <p className="model-q">{CHAIN.question[lang]}</p>
      <ChainFlow labels={STAGES4.map((s) => ({ id: s.id, label: s[lang], icon: s.icon }))} status={status}
                 active={stage} onPick={setStage} />
      <div className="stage-card">
        <div className="stage-head"><Icon name={st.icon} /><strong>{st.long[lang]}</strong>
          <span className={`pill ${status[st.id]}`}>{status[st.id] === "live" ? GUIDE.live[lang] : GUIDE.pending[lang]}</span></div>
        <p>{CHAIN.stageWhat[st.id]?.[lang]}</p>
        <p className="small">{fill(CHAIN.scored[lang], { n: num(scored[st.id] ?? 0, lang), total: num(regions.length, lang) })}</p>
      </div>
      <div className="rules">
        <div className="rule-chip"><PercentileMeter /><span>{CHAIN.how[lang]}</span></div>
        <div className="rule-chip"><span className="chip strong">{CHAIN.strong[lang]}</span><span className="chip break">{CHAIN.break[lang]}</span></div>
      </div>
      <Status live={pending.length === 0} lang={lang}>
        {pending.length ? fill(CHAIN.status[lang], { live: live.join(", "), pending: pending.join(", ") }) : CHAIN.statusLive[lang]}
      </Status>
      <h3 className="section-label">{lang === "en" ? "Six diagnoses" : "Six diagnostics"}</h3>
      <div className="dx-grid">
        {CHAIN.diagnoses.map((d) => {
          const on = open === d.id;
          const n = outcomes.get(d.id) ?? 0;
          const name = OUTCOMES[d.id]?.[lang] ?? d.id;
          return (
            <div key={d.id} id={`dx-${d.id.replace(/\W+/g, "-")}`} className={`dx${on ? " open" : ""}${d.leak ? " leak" : ""}`}>
              <button type="button" className="dx-head" aria-expanded={on} onClick={() => setOpen(on ? null : d.id)}>
                <PatternBars shape={d.shape} leak={d.leak} label={`${name}: ${GUIDE.illustrative[lang]}`} />
                <span className="dx-name">{d.leak && <Icon name="alarm" size={16} />} {name}</span>
                <span className="dx-count" title={GUIDE.regionsNow[lang]}>{num(n, lang)}</span>
              </button>
              {on && (
                <div className="dx-body">
                  <p><span className="tag">{GUIDE.rule[lang]}</span> {d.rule[lang]}</p>
                  <Practical ground={d.ground[lang]} ask={d.ask[lang]} lang={lang} />
                  {d.leak && !bundle.layers.patents_ip?.display && (
                    <Status live={false} lang={lang}>
                      {GUIDE.whyPending[lang]}{lang === "fr" ? " : " : ": "}{layerReason("patents_ip", bundle.layers.patents_ip?.reason, lang)}
                    </Status>
                  )}
                  {d.leak && bundle.layers.patents_ip?.display && bundle.scores.cma.rules?.ip_leakage_assessable === false && (
                    <Status live={false} lang={lang}>{CHAIN.leakNotAssessable[lang]}</Status>
                  )}
                  <p className="small">{GUIDE.illustrative[lang]} · {GUIDE.regionsNow[lang]}: {num(n, lang)}</p>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function ReachTab({ bundle, lang }: { bundle: Bundle; lang: Lang }) {
  const [cat, setCat] = useState<string>("Base ahead of reach");
  const c = REACH.categories.find((x) => x.id === cat)!;
  const reason = layerReason("federal_reach", bundle.layers.federal_reach?.reason, lang);
  const live = !!bundle.layers.federal_reach?.display;
  const names: Record<string, Record<Lang, string>> = {
    "Strong base, strong reach": { en: "Strong base, strong reach", fr: "Base forte, portée forte" },
    "Base ahead of reach": { en: "Base ahead of reach", fr: "Base devant la portée" },
    "Reach ahead of base": { en: "Reach ahead of base", fr: "Portée devant la base" },
    "Small base": { en: "Small base", fr: "Petite base" },
    "In line": { en: "In line", fr: "Alignées" },
  };
  return (
    <div className="model">
      <p className="model-q">{REACH.question[lang]}</p>
      <div className="reach-grid">
        <ReachQuadrant active={cat} onPick={setCat}
                       labels={{ base: lang === "en" ? "Base →" : "Base →", reach: lang === "en" ? "Reach →" : "Portée →" }} />
        <div>
          <div className="cat-list" role="listbox" aria-label={GUIDE.tabs.reach[lang]}>
            {REACH.categories.map((x) => (
              <button key={x.id} type="button" role="option" aria-selected={cat === x.id} onClick={() => setCat(x.id)}>
                {names[x.id]?.[lang] ?? x.id}
              </button>
            ))}
          </div>
          <div className="stage-card">
            <p><span className="tag">{GUIDE.rule[lang]}</span> {c.rule[lang]}</p>
            <Practical ground={c.ground[lang]} ask={c.ask[lang]} lang={lang} />
          </div>
        </div>
      </div>
      <ul className="defs">
        <li>{REACH.base[lang]}</li>
        <li>{REACH.reachDef[lang]}</li>
      </ul>
      <Status live={live} lang={lang}>{live ? "" : fill(REACH.status[lang], { reason })}</Status>
    </div>
  );
}

function YieldsTab({ bundle, lang }: { bundle: Bundle; lang: Lang }) {
  const cities = bundle.features.cities;
  const layerOf: Record<string, string> = { gold: "economy_gdp", science: "science", industry: "business_density", growth: "venture_capital" };
  const icon: Record<string, string> = { gold: "gold", science: "science", industry: "industry", growth: "growth" };
  const rows = (["gold", "science", "industry", "growth"] as const).map((k) => {
    const counts = { ok: 0, estimated: 0, na: 0, blocked: 0 };
    let metric = "";
    for (const c of cities) {
      const y = c.yields[k];
      metric = metric || y.metric;
      const s = y.status === "ok" && y.value === null ? "na" : y.status;
      counts[s as keyof typeof counts] += 1;
    }
    const shown = !!bundle.layers[layerOf[k] ?? ""]?.display;
    return { k, counts, metric, shown };
  });
  const lbl = { ok: lang === "en" ? "published" : "publiés", estimated: "≈", na: t("na", lang), blocked: t("notAvailable", lang) };
  return (
    <div className="model">
      <p className="model-q">{YIELDS.question[lang]}</p>
      <div className="yield-grid">
        {rows.map((r) => (
          <div key={r.k} className={`yield-card y-${r.k}`}>
            <div className="yield-head"><Icon name={icon[r.k] ?? r.k} size={28} /><strong>{YIELDS.names[r.k]?.[lang]}</strong>
              {!r.shown && <span className="pill pending">{GUIDE.pending[lang]}</span>}</div>
            <p>{METRIC_LABELS[r.metric]?.[lang] ?? r.metric}</p>
            <StatusBar counts={r.counts} total={cities.length} labels={lbl} />
            <p className="small counts">
              {(Object.keys(r.counts) as (keyof typeof r.counts)[]).filter((s) => r.counts[s]).map((s) =>
                <span key={s} className={`c-${s}`}>{lbl[s]} {num(r.counts[s], lang)}</span>)}
              <span> / {num(cities.length, lang)} {YIELDS.cities[lang]}</span>
            </p>
          </div>
        ))}
      </div>
      <p className="note">{YIELDS.rule[lang]}</p>
      <p className="small">{YIELDS.extra[lang]}</p>
      <a className="button-link primary" href={`godot/index.html?lang=${lang}`}>{YIELDS.open4x[lang]} →</a>
    </div>
  );
}

function ReadTab({ bundle, lang, onPreset }: { bundle: Bundle; lang: Lang; onPreset: (id: string) => void }) {
  const s = computeStats(bundle);
  return (
    <div className="model">
      <div className="read-steps">
        {READ.steps.map((st, i) => (
          <div key={i} className="read-step"><span className="step-icon"><Icon name={st.icon} /></span>
            <div><strong>{st[lang][0]}</strong><p>{st[lang][1]}</p></div></div>
        ))}
      </div>
      <div className="read-grid">
        <div className="read-card"><HexArea km={`${num(s.hexKm2, lang)} km²`} />
          <p>{fill(READ.hex[lang], { km: num(s.hexKm2, lang), w: num(s.spacingKm, lang) })}</p></div>
        <div className="read-card"><PercentileMeter /><p>{READ.percentile[lang]}</p></div>
        <div className="read-card marks">
          <p><span className="mark est">≈</span>{READ.est[lang].replace(/^≈\s*/, "")}</p>
          <p><span className="mark">{t("na", lang)}</span>{READ.na[lang].replace(/^(N\/A|S\.O\.)\s*/, "")}</p>
          <p><span className="mark">{t("notAvailable", lang)}</span>{READ.blocked[lang].replace(/^(Not available|Non disponible)\s*/, "")}</p>
          <p><span className="mark">†</span>{READ.dagger[lang].replace(/^†\s*/, "")}</p>
        </div>
        <div className="read-card"><p>{READ.insets[lang]}</p>
          <button type="button" onClick={() => onPreset("qc_windsor")}>{READ.insetBtn[lang]}</button></div>
      </div>
      <section className="numbers" aria-labelledby="numbers-title">
        <h3 id="numbers-title">{NUMBERS.title[lang]}</h3>
        <p>{NUMBERS.intro[lang]}</p>
        {NUMBERS.items.map((it) => (
          <details key={it.id}>
            <summary>{it.title[lang]}</summary>
            <p>{it.body[lang]}</p>
            {it.link && it.linkLabel && <p className="small"><a href={it.link[lang]} target="_blank" rel="noreferrer">{it.linkLabel[lang]}</a></p>}
          </details>
        ))}
        <p className="small"><a href="https://github.com/suhailkhalid/canciv" target="_blank" rel="noreferrer">{NUMBERS.credit[lang]}</a></p>
      </section>
    </div>
  );
}
