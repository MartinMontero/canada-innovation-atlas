class_name Peers
extends RefCounted
## "Places of the same size": compares a CMA with the median of the CMAs in its population band.
## Only CMAs (cmatype B) with an `ok` value take part: estimated (≈), N/A and blocked values are
## excluded, never zero-filled. Every input figure comes from regions.json; the median is the only
## derived number and the panel says how many CMAs it is taken over.

const BANDS := [
	{"lo": 0.0, "hi": 250000.0, "en": "under 250,000 people", "fr": "moins de 250 000 habitants"},
	{"lo": 250000.0, "hi": 500000.0, "en": "250,000 to 500,000 people", "fr": "250 000 à 500 000 habitants"},
	{"lo": 500000.0, "hi": 1000000.0, "en": "500,000 to 1 million people", "fr": "500 000 à 1 million d'habitants"},
	{"lo": 1000000.0, "hi": INF, "en": "over 1 million people", "fr": "plus de 1 million d'habitants"},
]
const MIN_PEERS := 3

## metric -> layer that must be displayed for the comparison to show
const METRICS := {
	"gdp_per_capita": "economy_gdp",
	"business_locations_per_1k": "business_density",
	"ki_business_locations_per_1k": "business_density",
	"science_works_per_100k": "science",
}


static func _ok_number(m: Variant) -> bool:
	return typeof(m) == TYPE_DICTIONARY and m.get("status") == "ok" and I18n.is_number(m.get("value"))


static func band_of(pop: float) -> int:
	for i in BANDS.size():
		if pop >= BANDS[i]["lo"] and pop < BANDS[i]["hi"]:
			return i
	return -1


static func median(xs: Array) -> float:
	var v := xs.duplicate()
	v.sort()
	var n := v.size()
	if n == 0:
		return NAN
	return float(v[n / 2]) if n % 2 == 1 else (float(v[n / 2 - 1]) + float(v[n / 2])) / 2.0


## {band, label, n, median, value} for one CMA and metric, or {} when not comparable.
static func compare(bundle: Dictionary, cma: Dictionary, metric: String, lang: String) -> Dictionary:
	if cma.get("cmatype") != "B":
		return {}
	var pop: Variant = cma["metrics"].get("population")
	var own: Variant = cma["metrics"].get(metric)
	if not _ok_number(pop) or not _ok_number(own):
		return {}
	var band := band_of(float(pop["value"]))
	if band < 0:
		return {}
	var vals := []
	for c in bundle["regions"].get("cma", []):
		if c.get("cmatype") != "B":
			continue
		var p: Variant = c["metrics"].get("population")
		var m: Variant = c["metrics"].get(metric)
		if _ok_number(p) and _ok_number(m) and band_of(float(p["value"])) == band:
			vals.append(float(m["value"]))
	if vals.size() < MIN_PEERS:
		return {}
	return {"band": band, "label": BANDS[band][lang], "n": vals.size(), "median": median(vals), "value": float(own["value"])}
