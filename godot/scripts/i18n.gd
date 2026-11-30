class_name I18n
extends RefCounted
## EN/FR strings and number formatting, ported from web/src/i18n.ts so both clients
## say the same thing. Every figure shown comes from the bundle; this file holds only
## words and formatting rules.

const UI := {
	"title": {"en": "Atlas of Canadian Innovation", "fr": "Atlas de l'innovation canadienne"},
	"subtitle4x": {"en": "4X hex view · same bundle, same rules as the 2D atlas",
		"fr": "Vue hexagonale 4X · mêmes données, mêmes règles que l'atlas 2D"},
	"lens": {"en": "Lens", "fr": "Lentille"},
	"language": {"en": "Français", "fr": "English"},
	"view2d": {"en": "2D atlas", "fr": "Atlas 2D"},
	"close": {"en": "Close", "fr": "Fermer"},
	"loading": {"en": "Loading the atlas…", "fr": "Chargement de l'atlas…"},
	"loadError": {"en": "The atlas data could not be loaded.", "fr": "Les données de l'atlas n'ont pas pu être chargées."},
	"selectHint": {"en": "Select a hex, a city banner or a Wonder to inspect a region.",
		"fr": "Sélectionnez un hexagone, une bannière de ville ou une Merveille pour examiner une région."},
	"zoomIn": {"en": "Zoom in", "fr": "Zoom avant"},
	"zoomOut": {"en": "Zoom out", "fr": "Zoom arrière"},
	"home": {"en": "Fit Canada", "fr": "Voir tout le Canada"},
	"detail10": {"en": "10 km detail", "fr": "Détail à 10 km"},
	"hiddenLens": {"en": "Not shown yet", "fr": "Pas encore affiché"},
	"estimated": {"en": "estimated", "fr": "estimation"},
	"notAvailable": {"en": "Not available", "fr": "Non disponible"},
	"na": {"en": "N/A", "fr": "S.O."},
	"pending": {"en": "Pending verification", "fr": "En attente de vérification"},
	"cma": {"en": "Census metropolitan area", "fr": "Région métropolitaine de recensement"},
	"ca": {"en": "Census agglomeration", "fr": "Agglomération de recensement"},
	"er": {"en": "Economic region", "fr": "Région économique"},
	"pr": {"en": "Province or territory", "fr": "Province ou territoire"},
	"economy": {"en": "Economy", "fr": "Économie"},
	"business": {"en": "Business", "fr": "Entreprises"},
	"science": {"en": "Science", "fr": "Science"},
	"chain": {"en": "Innovation chain", "fr": "Chaîne d'innovation"},
	"unavailableData": {"en": "Not available yet", "fr": "Pas encore disponible"},
	"stageScores": {"en": "Stage percentiles (0–100, median 50)", "fr": "Centiles par étape (0 à 100, médiane 50)"},
	"outcome": {"en": "Diagnosis", "fr": "Diagnostic"},
	"notComputable": {"en": "Not computable: missing", "fr": "Impossible à calculer : il manque"},
	"boundaryFlag": {"en": "GDP uses older CMA boundaries than population; compare with care.",
		"fr": "Le PIB repose sur des limites de RMR plus anciennes que la population; comparer avec prudence."},
	"wonders": {"en": "University Wonders", "fr": "Merveilles universitaires"},
	"beacons": {"en": "Global Innovation Cluster head office", "fr": "Siège d'une grappe d'innovation mondiale"},
	"beaconNote": {"en": "Head office only; cluster members and projects are across Canada.",
		"fr": "Siège seulement; les membres et les projets de la grappe sont répartis partout au Canada."},
	"govHq": {"en": "Government research headquartered here is not credited to this city: {n} government bodies ({w} of their own works, 2021–2025) are reported as government totals.",
		"fr": "La recherche gouvernementale dont le siège est ici n'est pas attribuée à cette ville : {n} organismes gouvernementaux ({w} de leurs propres publications, 2021-2025) sont présentés comme total gouvernemental."},
	"govHqRegion": {"en": "Government research headquartered here is not credited to this region: {n} government bodies ({w} of their own works, 2021–2025) are reported as government totals.",
		"fr": "La recherche gouvernementale dont le siège est ici n'est pas attribuée à cette région : {n} organismes gouvernementaux ({w} de leurs propres publications, 2021-2025) sont présentés comme total gouvernemental."},
	"coverage": {"en": "Counts cover the {q} most active of {i} institutions here ({c}% of their output).",
		"fr": "Les données couvrent les {q} établissements les plus actifs sur {i} ({c} % de leur production)."},
	"aiCompute": {"en": "AI compute & infrastructure (BC only)", "fr": "Calcul et infrastructures d'IA (C.-B. seulement)"},
	"aiComputeCredit": {"en": "BC AI Ecosystem Compass, bc-aicompass.ca (CC BY 4.0)", "fr": "BC AI Ecosystem Compass, bc-aicompass.ca (CC BY 4.0)"},
	"checked": {"en": "checked", "fr": "vérifié le"},
	"precisionCentroid": {"en": "city-level location", "fr": "localisation à l'échelle de la ville"},
	"sourceShow": {"en": "source", "fr": "source"},
	"sourceTitle": {"en": "Where this figure comes from", "fr": "D'où vient ce chiffre"},
	"fetched": {"en": "fetched", "fr": "téléchargé le"},
	"openSource": {"en": "Open the source", "fr": "Ouvrir la source"},
	"vintage": {"en": "vintage", "fr": "millésime"},
	"noProvenance": {"en": "No raw input recorded for this source", "fr": "Aucune donnée brute enregistrée pour cette source"},
	"sources": {"en": "Sources", "fr": "Sources"},
	"sourcesIntro": {"en": "Every figure on this map is built from these public inputs. Each one lists its publisher, table, vintage, when it was fetched and its SHA-256, so the numbers can be rebuilt and checked.",
		"fr": "Chaque chiffre de cette carte est construit à partir de ces données publiques. Chacune indique son éditeur, son tableau, son millésime, sa date de téléchargement et son empreinte SHA-256, pour qu'on puisse refaire et vérifier les calculs."},
	"builtAt": {"en": "Bundle built", "fr": "Données construites le"},
	"knownGaps": {"en": "Known gaps", "fr": "Lacunes connues"},
	"knownGapsIntro": {"en": "Layers not shown yet, and why. Missing data is shown as N/A, never as zero.",
		"fr": "Couches pas encore affichées, et pourquoi. Les données manquantes sont indiquées S.O., jamais zéro."},
	"caveats": {"en": "Caveats on the layers shown", "fr": "Mises en garde sur les couches affichées"},
	"sourceLanguage": {"en": "", "fr": " (texte de la source, en anglais)"},
	"conditions": {"en": "Conditions", "fr": "Conditions"},
	"aiTalent": {"en": "AI talent (Canada CIFAR AI Chairs)", "fr": "Talents en IA (chaires en IA Canada-CIFAR)"},
	"peers": {"en": "Compared with CMAs of similar size", "fr": "Comparaison avec les RMR de taille semblable"},
	"peersIntro": {"en": "Median of the CMAs with {band}. Only published values count: estimates (≈) and N/A are left out.",
		"fr": "Médiane des RMR de {band}. Seules les valeurs publiées comptent : les estimations (≈) et les S.O. sont exclues."},
	"median": {"en": "median", "fr": "médiane"},
	"aboveMedian": {"en": "above the median", "fr": "au-dessus de la médiane"},
	"belowMedian": {"en": "below the median", "fr": "sous la médiane"},
	"atMedian": {"en": "at the median", "fr": "à la médiane"},
	"dataVintage": {"en": "Data", "fr": "Données"},
	"compareWith": {"en": "Compare with another city", "fr": "Comparer avec une autre ville"},
	"pickSecond": {"en": "Pick a second city on the map (Esc to cancel).", "fr": "Choisissez une deuxième ville sur la carte (Échap pour annuler)."},
	"cancel": {"en": "Cancel", "fr": "Annuler"},
	"compareTitle": {"en": "Compare", "fr": "Comparer"},
	"compareIntro": {"en": "Values as published, side by side; nothing is ranked or combined. Each figure says whether the two can be compared.",
		"fr": "Valeurs publiées, côte à côte; rien n'est classé ni combiné. Chaque chiffre indique si les deux sont comparables."},
	"verdict_ok": {"en": "Comparable on every figure shown", "fr": "Comparables sur tous les chiffres affichés"},
	"verdict_care": {"en": "Comparable with care: read the note under each figure", "fr": "Comparables avec prudence : lisez la note sous chaque chiffre"},
	"verdict_cannot": {"en": "Cannot be compared on these figures", "fr": "Impossible à comparer sur ces chiffres"},
	"state_ok": {"en": "Comparable", "fr": "Comparable"},
	"state_care": {"en": "With care", "fr": "Avec prudence"},
	"state_cannot": {"en": "Cannot compare", "fr": "Comparaison impossible"},
	"reasonMissing": {"en": "not available for {x}", "fr": "non disponible pour {x}"},
	"reasonEstimated": {"en": "one value is an estimate (≈)", "fr": "une valeur est une estimation (≈)"},
	"reasonYears": {"en": "different years: {a} and {b}", "fr": "années différentes : {a} et {b}"},
	"reasonSource": {"en": "different sources", "fr": "sources différentes"},
	"reasonBoundary": {"en": "GDP uses older CMA boundaries for at least one of them", "fr": "le PIB repose sur des limites de RMR plus anciennes pour au moins l'une d'elles"},
	"endCompare": {"en": "End comparison", "fr": "Terminer la comparaison"},
	"lessMotion": {"en": "Less motion", "fr": "Moins d'animation"},
	"coverageTitle": {"en": "Coverage", "fr": "Couverture"},
	"coverageIntro": {"en": "How many places have each figure, counted from the bundle. Estimated values carry ≈; N/A means the source publishes nothing for that place; not available means the source is blocked.",
		"fr": "Combien de lieux ont chaque chiffre, compté à partir des données. Les estimations portent ≈; S.O. signifie que la source ne publie rien pour ce lieu; non disponible signifie que la source est bloquée."},
	"lvl_cma": {"en": "CMAs", "fr": "RMR"},
	"lvl_ca": {"en": "CAs", "fr": "AR"},
	"lvl_er": {"en": "Economic regions", "fr": "Régions économiques"},
	"lvl_pr": {"en": "Provinces", "fr": "Provinces"},
	"col_figure": {"en": "Figure", "fr": "Chiffre"},
	"col_where": {"en": "Places", "fr": "Lieux"},
	"col_ok": {"en": "published", "fr": "publiés"},
	"col_est": {"en": "≈", "fr": "≈"},
	"col_na": {"en": "N/A", "fr": "S.O."},
	"col_blocked": {"en": "not avail.", "fr": "non disp."},
	"wonderRank": {"en": "Wonder", "fr": "Merveille"},
	"citations": {"en": "citations received 2021–2025", "fr": "citations reçues 2021-2025"},
	"legend": {"en": "Legend", "fr": "Légende"},
	"noData": {"en": "no data", "fr": "aucune donnée"},
	"noDeals": {"en": "no deals", "fr": "aucune transaction"},
	"caEstimated": {"en": "census agglomeration (estimated, not ranked)", "fr": "agglomération de recensement (estimation, non classée)"},
	"outsideCma": {"en": "outside a CMA", "fr": "hors RMR"},
	"yields": {"en": "City yields", "fr": "Rendements de la ville"},
	"yieldKey": {"en": "City yields: ≈ estimated · N/A not available · … pending verification",
		"fr": "Rendements : ≈ estimation · S.O. non disponible · … en attente de vérification"},
	"disclaimer": {"en": "Personal project, not an official Government of Canada, Statistics Canada, or ISED product.",
		"fr": "Projet personnel, et non un produit officiel du gouvernement du Canada, de Statistique Canada ou d'ISDE."},
	"population": {"en": "Population", "fr": "Population"},
	"source": {"en": "Source", "fr": "Source"},
}

const LENSES := [
	{"id": "terrain", "en": "Terrain", "fr": "Relief et couverture"},
	{"id": "economy_gdp", "en": "Economy: GDP per person", "fr": "Économie : PIB par habitant"},
	{"id": "business_density", "en": "Business density", "fr": "Densité d'entreprises"},
	{"id": "venture_capital", "en": "Venture capital", "fr": "Capital de risque"},
	{"id": "science", "en": "Science & citations", "fr": "Science et citations"},
	{"id": "innovation_chain", "en": "Where the chain breaks", "fr": "Où la chaîne se brise"},
	{"id": "federal_reach", "en": "Deep tech & federal reach", "fr": "Technologies de pointe et portée fédérale"},
	{"id": "patents_ip", "en": "Patents & IP retention", "fr": "Brevets et rétention de la PI"},
]

const LAYER_REASON_FR := {
	"science": "Les règles N1 (organismes gouvernementaux) et N2 (régions économiques) sont mises en œuvre, mais pas encore vérifiées de façon indépendante.",
	"innovation_chain": "Les étapes Brevets et Expansion sont bloquées; aucun diagnostic n'est calculable.",
	"federal_reach": "Le tableau de correspondance des subventions et la répartition des codes postaux selon la population ne sont pas encore construits.",
	"patents_ip": "Les données sur les brevets ne sont pas disponibles.",
	"ai_talent": "cifar.ca refuse les clients automatisés; les pages de la liste des chaires en IA Canada-CIFAR doivent être enregistrées depuis un navigateur avant de construire cette couche.",
	"cluster_beacons": "Aucune source primaire n'indique l'emplacement des grappes (les pages d'ISDE n'en nomment aucun).",
}

const METRIC_LABELS := {
	"population": {"en": "Population", "fr": "Population"},
	"gdp_musd": {"en": "GDP ($ millions)", "fr": "PIB (millions $)"},
	"gdp_per_capita": {"en": "GDP per person ($)", "fr": "PIB par habitant ($)"},
	"business_locations_per_1k": {"en": "Employer business locations per 1,000", "fr": "Établissements employeurs pour 1 000 hab."},
	"ki_business_locations_per_1k": {"en": "Knowledge-intensive business locations per 1,000", "fr": "Établissements à forte intensité de savoir pour 1 000 hab."},
	"science_works_2021_2025": {"en": "Distinct research works (2021–25)", "fr": "Publications distinctes (2021-2025)"},
	"science_works_per_100k": {"en": "Research works per 100k (2021–25)", "fr": "Publications pour 100 000 hab. (2021-2025)"},
	"science_top10_share_pct": {"en": "Share in global top 10% cited (%)", "fr": "Part dans le 10 % le plus cité (%)"},
	"patents_per_100k": {"en": "Patents per 100k", "fr": "Brevets pour 100 000 hab."},
	"ip_retention_pct": {"en": "Domestic IP retention (%)", "fr": "Rétention de la PI au pays (%)"},
	"vc_per_capita": {"en": "Venture capital per person ($)", "fr": "Capital de risque par habitant ($)"},
	"vc_musd": {"en": "Venture capital ($ millions)", "fr": "Capital de risque (millions $)"},
	"vc_deals": {"en": "Venture capital deals", "fr": "Transactions de capital de risque"},
	"gerd_pct_gdp": {"en": "R&D spending (% of GDP)", "fr": "Dépenses de R-D (% du PIB)"},
	"federal_reach": {"en": "Federal & deep-tech reach", "fr": "Portée fédérale et technologies de pointe"},
}

## The four 4X yields, the layer that gates each, and its display name.
const YIELDS := {
	"gold": {"layer": "economy_gdp", "en": "Gold", "fr": "Or"},
	"science": {"layer": "science", "en": "Science", "fr": "Science"},
	"industry": {"layer": "business_density", "en": "Industry", "fr": "Industrie"},
	"growth": {"layer": "venture_capital", "en": "Growth", "fr": "Croissance"},
}
const YIELD_ORDER := ["gold", "science", "industry", "growth"]

const STAGES := {
	"science": {"en": "Science", "fr": "Science"},
	"patents": {"en": "Patents & IP", "fr": "Brevets et PI"},
	"startups": {"en": "Startups", "fr": "Jeunes pousses"},
	"scaleup": {"en": "Scale-up & capital", "fr": "Expansion et capital"},
}

const OUTCOMES := {
	"not computable": {"en": "Not computable", "fr": "Impossible à calculer"},
	"Chain works": {"en": "Chain works", "fr": "La chaîne fonctionne"},
	"Science ahead of startups": {"en": "Science ahead of startups", "fr": "La science devance les jeunes pousses"},
	"Patents leaking abroad": {"en": "Patents leaking abroad", "fr": "Brevets qui fuient à l'étranger"},
	"Startups ahead of scaleups": {"en": "Startups ahead of scale-ups", "fr": "Les jeunes pousses devancent l'expansion"},
	"Growth ahead of research": {"en": "Growth ahead of research", "fr": "La croissance devance la recherche"},
	"Low across stages / No clear break": {"en": "Low across stages / no clear break", "fr": "Faible à toutes les étapes / aucune rupture nette"},
}

const BIOME_LABELS := {
	"boreal_forest": {"en": "Boreal forest", "fr": "Forêt boréale"},
	"temperate_forest": {"en": "Temperate forest", "fr": "Forêt tempérée"},
	"prairie_cropland": {"en": "Prairie & cropland", "fr": "Prairie et terres cultivées"},
	"tundra": {"en": "Tundra", "fr": "Toundra"},
	"wetland": {"en": "Wetland", "fr": "Milieu humide"},
	"alpine_barren": {"en": "Alpine & barren", "fr": "Alpin et terres stériles"},
	"urban": {"en": "Urban", "fr": "Urbain"},
	"water": {"en": "Water", "fr": "Eau"},
}

const NBSP := " "


static func t(key: String, lang: String) -> String:
	var e: Dictionary = UI.get(key, {})
	return e.get(lang, key) if not e.is_empty() else key


static func pick(d: Dictionary, key: String, lang: String) -> String:
	var e: Dictionary = d.get(key, {})
	return e.get(lang, key) if not e.is_empty() else key


static func is_number(v: Variant) -> bool:
	return typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT


## Intl.NumberFormat("en-CA" | "fr-CA") equivalent: grouping and fixed decimals.
static func num(v: float, lang: String, digits: int = 0) -> String:
	digits = clampi(digits, 0, 2)
	var neg := v < 0.0
	var s: String = ("%." + str(digits) + "f") % absf(v)
	var parts := s.split(".")
	var ip: String = parts[0]
	var sep := "," if lang == "en" else NBSP
	var grouped := ""
	while ip.length() > 3:
		grouped = sep + ip.substr(ip.length() - 3) + grouped
		ip = ip.substr(0, ip.length() - 3)
	grouped = ip + grouped
	if digits > 0:
		grouped += ("." if lang == "en" else ",") + parts[1]
	if neg and grouped.strip_edges() != "0":
		grouped = "-" + grouped
	return grouped


static func decimals_for(metric: String) -> int:
	if metric in ["ki_business_locations_per_1k", "business_locations_per_1k", "gerd_pct_gdp", "science_top10_share_pct"]:
		return 1
	if metric == "vc_per_capita":
		return 2
	return 0


## Never shows a blocked or n/a value as a number; prefixes ≈ on estimates.
static func format_metric(key: String, m: Variant, lang: String) -> String:
	if typeof(m) != TYPE_DICTIONARY:
		return t("na", lang)
	var status: String = str(m.get("status", "na"))
	var v: Variant = m.get("value")
	if status == "blocked":
		return t("notAvailable", lang)
	if status == "na" or v == null:
		return t("na", lang)
	if typeof(v) == TYPE_BOOL:
		return "✓" if v else "—"
	var s := num(float(v), lang, decimals_for(key))
	return "≈ " + s if status == "estimated" else s


static func period(s: Variant, lang: String) -> String:
	if s == null or str(s) == "":
		return ""
	var out := str(s)
	if lang == "en":
		return out
	var re := RegEx.create_from_string("YTD Q(\\d) (\\d{4})")
	out = re.sub(out, "cumul au T$1 $2")
	out = RegEx.create_from_string("\\bJune\\b").sub(out, "juin")
	out = RegEx.create_from_string("\\bpop\\b").sub(out, "pop.")
	return out


static func colon(lang: String) -> String:
	return NBSP + ":" if lang == "fr" else ":"


static func region_name(name: String, lang: String) -> String:
	var parts := name.split(" / ")
	if parts.size() == 2:
		return parts[1] if lang == "fr" else parts[0]
	return name


static func province_name(p: Variant, lang: String) -> String:
	if typeof(p) != TYPE_DICTIONARY:
		return ""
	return str(p.get("name_fr", "")) if lang == "fr" else str(p.get("name", ""))


static func layer_reason(layers: Dictionary, id: String, lang: String) -> String:
	if lang == "fr":
		return LAYER_REASON_FR.get(id, "")
	var l: Dictionary = layers.get(id, {})
	return str(l.get("reason", ""))


## A yield as shown on a city banner: the state decides the glyph, never a fake number.
## state: "ok" | "estimated" | "na" | "blocked" | "pending"
static func yield_view(kind: String, y: Variant, layers: Dictionary, lang: String) -> Dictionary:
	var layer_id: String = YIELDS[kind]["layer"]
	var layer: Dictionary = layers.get(layer_id, {})
	if not bool(layer.get("display", false)):
		return {"state": "pending", "short": "…", "long": t("pending", lang) + ". " + layer_reason(layers, layer_id, lang)}
	if typeof(y) != TYPE_DICTIONARY:
		return {"state": "na", "short": t("na", lang), "long": t("na", lang)}
	var status: String = str(y.get("status", "na"))
	var v: Variant = y.get("value")
	var metric: String = str(y.get("metric", ""))
	if status == "blocked":
		return {"state": "blocked", "short": t("na", lang), "long": t("notAvailable", lang)}
	if status == "na" or not is_number(v):
		return {"state": "na", "short": t("na", lang), "long": t("na", lang)}
	var est := status == "estimated" or bool(y.get("is_estimated", false))
	var short := _compact(kind, float(v), lang)
	var long := num(float(v), lang, decimals_for(metric))
	if est:
		short = "≈" + short
		long = "≈ " + long
	var yr := period(y.get("year"), lang)
	if yr != "":
		long += " (" + yr + ")"
	return {"state": "estimated" if est else "ok", "short": short, "long": long}


static func _compact(kind: String, v: float, lang: String) -> String:
	match kind:
		"gold": # GDP, $ millions
			if v >= 1000.0:
				return "$" + num(v / 1000.0, lang, 1) + "B" if lang == "en" else num(v / 1000.0, lang, 1) + NBSP + "G$"
			return "$" + num(v, lang) + "M" if lang == "en" else num(v, lang) + NBSP + "M$"
		"science": # distinct works
			if v >= 1000.0:
				return num(v / 1000.0, lang, 1) + ("k" if lang == "en" else NBSP + "k")
			return num(v, lang)
		"industry":
			return num(v, lang, 1)
		"growth":
			return "$" + num(v, lang, 2) if lang == "en" else num(v, lang, 2) + NBSP + "$"
	return num(v, lang)


## Compact population for city banners (status-aware, like format_metric).
static func compact_population(m: Variant, lang: String) -> String:
	if typeof(m) != TYPE_DICTIONARY:
		return ""
	var status: String = str(m.get("status", "na"))
	var v: Variant = m.get("value")
	if status in ["blocked", "na"] or not is_number(v):
		return ""
	var x := float(v)
	var s: String
	if x >= 1.0e6:
		s = num(x / 1.0e6, lang, 1) + ("M" if lang == "en" else NBSP + "M")
	elif x >= 1.0e3:
		s = num(x / 1.0e3, lang, 0) + ("k" if lang == "en" else NBSP + "k")
	else:
		s = num(x, lang)
	return "≈" + s if status == "estimated" else s
