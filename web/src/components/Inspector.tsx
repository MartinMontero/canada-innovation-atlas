import { LAYER_REASON_FR, METRIC_LABELS, OUTCOMES, STAGES, colon, formatMetric, num, period, provinceName, regionName, t } from "../i18n";
import type { Bundle, ComputeSite, Lang, MetricRecord, ScienceRegionContext, ScoredRegion, Selection, Wonder } from "../types";

interface Props {
  bundle: Bundle;
  selection: Selection;
  lang: Lang;
  wondersByCma: Map<string, Wonder[]>;
  onClose: () => void;
}

function MetricRow({ k, m, lang }: { k: string; m: MetricRecord | undefined; lang: Lang }) {
  const label = METRIC_LABELS[k]?.[lang] ?? k;
  return (
    <div className={`metric metric-${m?.status ?? "na"}`}>
      <span className="metric-label">{label}</span>
      <span className="metric-value">{formatMetric(k, m, lang)}</span>
      <span className="metric-badges">
        {m?.year && m.status !== "blocked" && <span className="badge" title={m.source ?? ""}>{period(m.year, lang)}</span>}
        {m?.status === "estimated" && <span className="badge badge-est">{t("estimated", lang)}</span>}
      </span>
      {(m?.status === "blocked" || m?.status === "na") && m.note && <span className="metric-note">{m.note}</span>}
    </div>
  );
}

// Disclosures required by the science re-audits (M1 for CMAs and ERs, m2): government research
// headquartered here and not credited to the region, and the top-100 coverage note.
function ScienceNotes({ ctx, lang, region = false }: { ctx: ScienceRegionContext | undefined; lang: Lang; region?: boolean }) {
  if (!ctx) return null;
  return (
    <>
      {ctx.government_records > 0 && (
        <p className="caveat">{t(region ? "govHqRegion" : "govHq", lang).replace("{n}", num(ctx.government_records, lang))
          .replace("{w}", num(ctx.government_own_works, lang))}</p>
      )}
      {ctx.coverage_pct !== undefined && ctx.coverage_pct < 100 && (
        <p className="small">{t("coverage", lang).replace("{q}", num(ctx.institutions_queried ?? 0, lang))
          .replace("{i}", num(ctx.institutions ?? 0, lang)).replace("{c}", num(ctx.coverage_pct, lang, 1))}</p>
      )}
    </>
  );
}

// AI compute & infrastructure sites (BC AI Ecosystem Compass) in this area, each with its source and check date.
function ComputeSites({ bundle, lang, match }: { bundle: Bundle; lang: Lang; match: (s: ComputeSite) => boolean }) {
  if (!bundle.layers.ai_compute?.display) return null;
  const sites = bundle.features.ai_compute.items.filter(match);
  if (!sites.length) return null;
  return (
    <Section title={t("aiCompute", lang)}>
      <ul className="compute-list">
        {sites.map((s) => (
          <li key={s.id}>
            <strong>{s.name}</strong>{s.location ? ` · ${s.location}` : ""}
            {s.geo_precision === "centroid" ? ` (${t("precisionCentroid", lang)})` : ""}{" "}
            {s.source_url && <a href={s.source_url} target="_blank" rel="noreferrer">{t("source", lang)}</a>}
            {s.source_date ? `, ${t("checked", lang)} ${s.source_date}` : ""}
          </li>
        ))}
      </ul>
      <p className="small">{t("aiComputeCredit", lang)}</p>
    </Section>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="insp-section">
      <h3>{title}</h3>
      {children}
    </section>
  );
}

function Pending({ layer, bundle, lang }: { layer: string; bundle: Bundle; lang: Lang }) {
  const reason = lang === "fr" ? LAYER_REASON_FR[layer] : bundle.layers[layer]?.reason;
  return (
    <p className="pending">
      <strong>{t("pending", lang)}.</strong> {reason}
    </p>
  );
}

function Chain({ s, bundle, lang }: { s: ScoredRegion | undefined; bundle: Bundle; lang: Lang }) {
  if (!s) return null;
  const scienceShown = bundle.layers.science?.display;
  const order = ["science", "patents", "startups", "scaleup"] as const;
  const outcome = s.track1.outcome;
  return (
    <Section title={t("chain", lang)}>
      <p className="small">{t("stageScores", lang)}</p>
      <div className="stages" role="list">
        {order.map((st) => {
          const sc = s.stages[st].score;
          const hidden = st === "science" && !scienceShown;
          const val = hidden || sc === null ? null : sc;
          return (
            <div key={st} className="stage" role="listitem">
              <span className="stage-name">{STAGES[st]?.[lang]}</span>
              <span className="stage-bar">
                {val !== null && <span className={`stage-fill${val > 60 ? " strong" : ""}`} style={{ width: `${val}%` }} />}
              </span>
              <span className="stage-val">{hidden ? t("pending", lang) : val === null ? t("notAvailable", lang) : num(val, lang)}</span>
            </div>
          );
        })}
      </div>
      <p className="outcome">
        <strong>{t("outcome", lang)}{colon(lang)}</strong>{" "}
        {outcome.label === "not computable"
          ? `${t("notComputable", lang)} ${(outcome.missing_stages ?? []).map((m) => STAGES[m]?.[lang] ?? m).join(", ")}`
          : OUTCOMES[outcome.label]?.[lang] ?? outcome.label}
      </p>
    </Section>
  );
}

export function Inspector({ bundle, selection, lang, wondersByCma, onClose }: Props) {
  if (!selection) {
    return (
      <aside className="inspector inspector-empty" aria-live="polite">
        <p>{t("selectHint", lang)}</p>
      </aside>
    );
  }
  const prById = new Map(bundle.regions.pr.map((p) => [p.id, p]));
  const scienceShown = bundle.layers.science?.display;
  let header: React.ReactNode = null;
  let body: React.ReactNode = null;

  if (selection.level === "cma") {
    const c = bundle.regions.cma.find((r) => r.id === selection.id);
    if (!c) return null;
    const m = c.metrics;
    const score = bundle.scores.cma.regions.find((r) => r.id === c.id);
    const wonders = wondersByCma.get(c.id) ?? [];
    header = (
      <>
        <h2>{c.name}</h2>
        <p className="insp-kind">{c.cmatype === "B" ? t("cma", lang) : t("ca", lang)} · {c.pruids.map((p) => provinceName(prById.get(p), lang)).join(" / ")}</p>
      </>
    );
    body = (
      <>
        <Section title={t("economy", lang)}>
          <MetricRow k="population" m={m.population} lang={lang} />
          <MetricRow k="gdp_musd" m={m.gdp_musd} lang={lang} />
          <MetricRow k="gdp_per_capita" m={m.gdp_per_capita} lang={lang} />
          {m.gdp_boundary_flag?.value === true && <p className="caveat">{t("boundaryFlag", lang)}</p>}
        </Section>
        <Section title={t("business", lang)}>
          <MetricRow k="business_locations_per_1k" m={m.business_locations_per_1k} lang={lang} />
          <MetricRow k="ki_business_locations_per_1k" m={m.ki_business_locations_per_1k} lang={lang} />
          <MetricRow k="business_opening_rate" m={m.business_opening_rate} lang={lang} />
          <MetricRow k="large_employer_locations_per_10k" m={m.large_employer_locations_per_10k} lang={lang} />
          <MetricRow k="stem_share_pct" m={m.stem_share_pct} lang={lang} />
          {bundle.layers.cluster_beacons?.display && bundle.features.beacons.items.filter((b) => b.cma === c.id).map((b) => (
            <p key={b.name} className="small">
              <span className="beacon-dot" aria-hidden="true">◆</span> {t("beacons", lang)}: <strong>{b.name}</strong>{" "}
              (<a href={b.source_url} rel="noreferrer" target="_blank">{b.postal_code}</a>). {t("beaconNote", lang)}
            </p>
          ))}
        </Section>
        <Section title={t("science", lang)}>
          {scienceShown ? (
            <>
              <MetricRow k="science_works_per_100k" m={m.science_works_per_100k} lang={lang} />
              <MetricRow k="science_top10_share_pct" m={m.science_top10_share_pct} lang={lang} />
              <MetricRow k="tricouncil_grants_per_capita" m={m.tricouncil_grants_per_capita} lang={lang} />
              <MetricRow k="research_chairs" m={m.research_chairs} lang={lang} />
              <MetricRow k="research_chairs_per_100k" m={m.research_chairs_per_100k} lang={lang} />
              <ScienceNotes ctx={bundle.science.by_cma[c.id]} lang={lang} />
            </>
          ) : (
            <Pending layer="science" bundle={bundle} lang={lang} />
          )}
          {wonders.length > 0 && (
            <ul className="wonders">
              {wonders.map((w) => (
                <li key={w.openalex_id}>
                  <span className="wonder-dot" aria-hidden="true">◆</span> {t("wonderRank", lang)} #{w.rank}: {w.name}
                  <span className="small"> — {num(w.citations_received_2021_2025, lang)} {t("citations", lang)}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>
        <ComputeSites bundle={bundle} lang={lang} match={(s) => s.cma === c.id} />
        {c.cmatype === "B" && <Chain s={score} bundle={bundle} lang={lang} />}
        <Section title={t("patentsFunding", lang)}>
          {(["patents_per_100k", "ip_retention_pct", "federal_reach", "tech_funding_per_capita"] as const).map((k) => (
            <MetricRow key={k} k={k} m={m[k]} lang={lang} />
          ))}
        </Section>
        <Section title={t("unavailableData", lang)}>
          <MetricRow k="vc_per_capita" m={m.vc_per_capita} lang={lang} />
        </Section>
      </>
    );
  } else if (selection.level === "er") {
    const e = bundle.regions.er.find((r) => r.id === selection.id);
    if (!e) return null;
    const score = bundle.scores.er.regions.find((r) => r.id === e.id);
    header = (
      <>
        <h2>{regionName(e.name, lang)}</h2>
        <p className="insp-kind">{t("er", lang)} · {provinceName(prById.get(e.pruids[0] ?? ""), lang)}</p>
      </>
    );
    body = (
      <>
        <Section title={t("economy", lang)}>
          <MetricRow k="population" m={e.metrics.population} lang={lang} />
        </Section>
        <Section title={t("science", lang)}>
          {scienceShown ? (
            <>
              <MetricRow k="science_works_per_100k" m={e.metrics.science_works_per_100k} lang={lang} />
              <MetricRow k="science_top10_share_pct" m={e.metrics.science_top10_share_pct} lang={lang} />
              <MetricRow k="tricouncil_grants_per_capita" m={e.metrics.tricouncil_grants_per_capita} lang={lang} />
              <MetricRow k="research_chairs_per_100k" m={e.metrics.research_chairs_per_100k} lang={lang} />
              <ScienceNotes ctx={bundle.science.by_er[e.id]} lang={lang} region />
            </>
          ) : (
            <Pending layer="science" bundle={bundle} lang={lang} />
          )}
        </Section>
        <Section title={t("patentsFunding", lang)}>
          {(["patents_per_100k", "ip_retention_pct", "federal_reach", "tech_funding_per_capita"] as const).map((k) => (
            <MetricRow key={k} k={k} m={e.metrics[k]} lang={lang} />
          ))}
        </Section>
        <ComputeSites bundle={bundle} lang={lang} match={(s) => s.er === e.id} />
        <Chain s={score} bundle={bundle} lang={lang} />
      </>
    );
  } else {
    const p = prById.get(selection.id);
    if (!p) return null;
    header = (
      <>
        <h2>{provinceName(p, lang)}</h2>
        <p className="insp-kind">{t("pr", lang)}</p>
      </>
    );
    body = (
      <>
        <Section title={t("economy", lang)}>
          {(["population", "gdp_musd", "gerd_pct_gdp"] as const).map((k) => <MetricRow key={k} k={k} m={p.metrics[k]} lang={lang} />)}
        </Section>
        <Section title={t("capital", lang)}>
          {(["vc_musd", "vc_deals", "vc_per_capita"] as const).map((k) => <MetricRow key={k} k={k} m={p.metrics[k]} lang={lang} />)}
        </Section>
      </>
    );
  }

  return (
    <aside className="inspector" aria-live="polite">
      <button type="button" className="insp-close" onClick={onClose} aria-label={t("close", lang)}>×</button>
      {header}
      {body}
    </aside>
  );
}
