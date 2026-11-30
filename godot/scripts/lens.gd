class_name Lens
extends RefCounted
## Lens colouring, ported one-for-one from web/src/lens.ts and web/src/colors.ts so the
## 4X view classifies every hex exactly like the 2D atlas.

const BIOME_COLORS := {
	"boreal_forest": Color("#3f6b46"),
	"temperate_forest": Color("#6a9a4a"),
	"prairie_cropland": Color("#d8c27e"),
	"tundra": Color("#b3b8a1"),
	"wetland": Color("#6aa49a"),
	"alpine_barren": Color("#c4beb4"),
	"urban": Color("#b5524a"),
	"water": Color("#7d9cc4"),
}
const RAMP: Array[Color] = [Color("#ffffcc"), Color("#a1dab4"), Color("#41b6c4"), Color("#2c7fb8"), Color("#253494")]
const NO_DATA := Color("#9aa0a6")
const NO_DEALS := Color("#e8e2d6")
const WONDER := Color("#7b3fa0")
const BEACON := Color("#1f78b4")
const COMPUTE := Color("#e66101")
const MUTE_TOWARD := Color("#f3f1ec")

var id: String = "terrain"
var metric: String = ""
var level: String = ""
var is_data_lens: bool = false

var _order: Array = []
var _cma: Dictionary = {}
var _pr: Dictionary = {}
var _breaks: Array = []
var _cma_any_type: bool = false ## science lens colours CAs too (lens.ts)
var _ramp: Array = []


static func mute(c: Color, toward: Color, amount: float) -> Color:
	# colors.ts mute(): per-channel blend rounded to 8 bits.
	var r := roundf(c.r8 + (toward.r8 - c.r8) * amount)
	var g := roundf(c.g8 + (toward.g8 - c.g8) * amount)
	var b := roundf(c.b8 + (toward.b8 - c.b8) * amount)
	return Color8(int(r), int(g), int(b))


static func quantile_breaks(values: Array, n: int) -> Array:
	var xs := values.duplicate()
	xs.sort()
	var breaks := []
	for i in range(1, n):
		var idx := mini(xs.size() - 1, int(floor(float(i * xs.size()) / n)))
		breaks.append(float(xs[idx]) if idx >= 0 else 0.0)
	return breaks


func class_of(v: float) -> int:
	var c := 0
	while c < _breaks.size() and v >= float(_breaks[c]):
		c += 1
	return c


func biome_color(b: int) -> Color:
	if b < 0 or b >= _order.size():
		return NO_DATA
	return BIOME_COLORS.get(_order[b], NO_DATA)


func muted(b: int) -> Color:
	return mute(biome_color(b), MUTE_TOWARD, 0.72)


static func build(bundle: Dictionary, lens_id: String) -> Lens:
	var L := Lens.new()
	L.id = lens_id
	L._order = bundle["grid"].meta.get("biome_order", [])
	var regions: Dictionary = bundle["regions"]
	if lens_id == "science":
		# Distinct research works per 100k (2021-25), as lens.ts: classes from the CMAs; CAs with a
		# measured value use the same classes; areas without research institutions are "no data".
		L.is_data_lens = true
		L.metric = "science_works_per_100k"
		L.level = "cma"
		L._cma_any_type = true
		var vals := []
		for c in regions.get("cma", []):
			L._cma[c["id"]] = c
			var m: Variant = c["metrics"].get(L.metric)
			if c.get("cmatype") == "B" and typeof(m) == TYPE_DICTIONARY and m.get("status") == "ok":
				vals.append(float(m["value"]))
		L._breaks = quantile_breaks(vals, RAMP.size())
		L._ramp = RAMP.duplicate()
	elif lens_id == "economy_gdp" or lens_id == "business_density":
		L.is_data_lens = true
		L.metric = "gdp_per_capita" if lens_id == "economy_gdp" else "business_locations_per_1k"
		L.level = "cma"
		var vals := []
		for c in regions.get("cma", []):
			L._cma[c["id"]] = c
			var m: Variant = c["metrics"].get(L.metric)
			if c.get("cmatype") == "B" and typeof(m) == TYPE_DICTIONARY and m.get("status") == "ok":
				vals.append(float(m["value"]))
		L._breaks = quantile_breaks(vals, RAMP.size())
		L._ramp = RAMP.duplicate()
	elif lens_id == "venture_capital":
		L.is_data_lens = true
		L.metric = "vc_per_capita"
		L.level = "pr"
		var vals := []
		for p in regions.get("pr", []):
			L._pr[p["id"]] = p
			var deals: Variant = p["metrics"].get("vc_deals", {}).get("value")
			var vpc: Dictionary = p["metrics"].get("vc_per_capita", {})
			if deals and vpc.get("status") == "ok":
				vals.append(float(vpc["value"]))
		L._breaks = quantile_breaks(vals, mini(RAMP.size(), vals.size()))
		L._ramp = RAMP.slice(RAMP.size() - (L._breaks.size() + 1))
	else:
		L.id = "terrain"
	return L


func color_of(cma: String, pr: String, b: int) -> Color:
	if level == "cma":
		if cma == "":
			return muted(b)
		var c: Variant = _cma.get(cma)
		if c == null:
			return muted(b)
		if c.get("cmatype") != "B" and not _cma_any_type:
			return NO_DATA
		var m: Variant = c["metrics"].get(metric)
		if typeof(m) != TYPE_DICTIONARY or m.get("status") != "ok" or not I18n.is_number(m.get("value")):
			return NO_DATA
		return _ramp[class_of(float(m["value"]))] if class_of(float(m["value"])) < _ramp.size() else NO_DATA
	if level == "pr":
		var p: Variant = _pr.get(pr)
		if p == null:
			return NO_DATA
		if not p["metrics"].get("vc_deals", {}).get("value"):
			return NO_DEALS
		var v: Variant = p["metrics"].get("vc_per_capita", {}).get("value")
		if I18n.is_number(v):
			var k := class_of(float(v))
			return _ramp[k] if k < _ramp.size() else NO_DATA
		return NO_DATA
	return biome_color(b)


## Legend rows [Color, label], identical to lens.ts legend().
func legend(lang: String) -> Array:
	if level == "cma":
		var items := _ramp_legend(lang)
		items.append([NO_DATA, I18n.t("caEstimated" if id == "economy_gdp" else "noData", lang)])
		items.append([muted(0), I18n.t("outsideCma", lang)])
		return items
	if level == "pr":
		var items := _ramp_legend(lang)
		items.append([NO_DEALS, I18n.t("noDeals", lang)])
		return items
	var out := []
	for b in _order:
		out.append([BIOME_COLORS.get(b, NO_DATA), I18n.pick(I18n.BIOME_LABELS, b, lang)])
	return out


func _ramp_legend(lang: String) -> Array:
	var d := I18n.decimals_for(metric)
	var label := I18n.pick(I18n.METRIC_LABELS, metric, lang)
	var items := []
	for i in range(_breaks.size() + 1):
		var lo: Variant = null if i == 0 else _breaks[i - 1]
		var hi: Variant = _breaks[i] if i < _breaks.size() else null
		var rng: String
		if lo == null:
			rng = "< " + I18n.num(float(hi) if hi != null else 0.0, lang, d)
		elif hi == null:
			rng = "≥ " + I18n.num(float(lo), lang, d)
		else:
			rng = I18n.num(float(lo), lang, d) + " – " + I18n.num(float(hi), lang, d)
		var col: Color = _ramp[i] if i < _ramp.size() else NO_DATA
		items.append([col, label + I18n.colon(lang) + " " + rng if i == 0 else rng])
	return items
