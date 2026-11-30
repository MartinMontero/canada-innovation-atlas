extends SceneTree
## Offline checks for the 4X client against the real bundle (no network, no browser, no GPU):
##   godot --headless --path godot --script res://tests/run_checks.gd [-- --data-dir=<folder>]
## Exit code 0 when every check passes, 1 otherwise. Groups follow the layered-test idea:
## bundle shape, referential integrity, display rules (never a number for blocked/N/A, ≈ for
## estimates), layer gating, provenance coverage, and the derived figures (lens classes, peers).

var _fail := 0
var _pass := 0


func _check(name: String, ok: bool, detail: Variant = null) -> void:
	if ok:
		_pass += 1
	else:
		_fail += 1
		print("FAIL ", name, "" if detail == null else "  :: " + str(detail))


func _load(dir: String, name: String) -> Variant:
	var p := dir.path_join(name)
	if not FileAccess.file_exists(p):
		return null
	return JSON.parse_string(FileAccess.get_file_as_string(p))


func _init() -> void:
	var dir := ""
	for d in AtlasData.candidate_dirs():
		if FileAccess.file_exists(d.path_join("hex20.json")):
			dir = d
			break
	if dir == "":
		print("FAIL bundle not found in ", AtlasData.candidate_dirs())
		quit(1)
		return
	print("bundle: ", dir)
	var bundle := {}
	for k in AtlasData.FILES:
		var v: Variant = _load(dir, AtlasData.FILES[k])
		_check("bundle file loads: " + AtlasData.FILES[k], v != null)
		bundle[k] = v if v != null else {}
	if _fail > 0:
		quit(1)
		return
	bundle["grid"] = HexGrid.from_json(bundle["grid"])
	_shape(bundle)
	_integrity(bundle, dir)
	_display_rules()
	_gating(bundle)
	_provenance(bundle)
	_derived(bundle)
	_comparisons(bundle)
	_contrast()
	print("%d passed, %d failed" % [_pass, _fail])
	quit(1 if _fail > 0 else 0)


func _shape(b: Dictionary) -> void:
	var g: HexGrid = b["grid"]
	_check("grid count matches meta", g.count == int(g.meta.get("count", -1)), [g.count, g.meta.get("count")])
	_check("grid has biome_order", g.meta.get("biome_order", []).size() == 8)
	_check("hex geometry: centre of (0,0) is origin", HexGeo.center(0, 0, g.d) == Vector2.ZERO)
	var ok_round := true
	for i in range(0, g.count, 97):
		if HexGeo.point_to_hex(g.center(i), g.d) != Vector2i(g.q[i], g.r[i]):
			ok_round = false
	_check("hex geometry: centre -> hex round trip", ok_round)
	for k in ["cma", "er", "pr"]:
		_check("regions." + k + " non-empty", b["regions"].get(k, []).size() > 0)
	_check("provenance lists inputs", b["provenance"].get("inputs", []).size() > 0)


func _integrity(b: Dictionary, dir: String) -> void:
	var g: HexGrid = b["grid"]
	var cma := {}
	var er := {}
	var pr := {}
	for c in b["regions"]["cma"]:
		cma[c["id"]] = c
	for e in b["regions"]["er"]:
		er[e["id"]] = e
	for p in b["regions"]["pr"]:
		pr[p["id"]] = p
	var bad := []
	for i in g.count:
		if g.cma[i] != "" and not cma.has(g.cma[i]):
			bad.append("cma " + g.cma[i])
		if not er.has(g.er[i]):
			bad.append("er " + g.er[i])
		if not pr.has(g.pr[i]):
			bad.append("pr " + g.pr[i])
		if bad.size() > 5:
			break
	_check("every hex's cma/er/pr exists in regions.json", bad.is_empty(), bad)
	var feats: Dictionary = b["features"]
	bad = []
	for c in feats.get("cities", []):
		if not cma.has(c["id"]):
			bad.append(c["id"])
		if g.index.get(Vector2i(int(c["q"]), int(c["r"])), -1) < 0:
			bad.append(str(c["id"]) + " off-grid")
		for y in I18n.YIELD_ORDER:
			if not c["yields"].has(y):
				bad.append(str(c["id"]) + " missing yield " + y)
	_check("cities: ids in regions, on the grid, 4 yields each", bad.is_empty(), bad)
	bad = []
	for w in feats.get("wonders", {}).get("items", []):
		if g.index.get(Vector2i(int(w["q"]), int(w["r"])), -1) < 0:
			bad.append(w["name"])
	_check("wonders are on the grid", bad.is_empty(), bad)
	bad = []
	for bc in feats.get("beacons", {}).get("items", []):
		if g.index.get(Vector2i(int(bc["q"]), int(bc["r"])), -1) < 0:
			bad.append(str(bc["name"]) + " off-grid")
		if bc.get("cma") != null and not cma.has(str(bc["cma"])):
			bad.append(str(bc["name"]) + " cma")
	_check("beacons: on the grid, cma exists", bad.is_empty(), bad)
	bad = []
	for s in feats.get("ai_compute", {}).get("items", []):
		if g.index.get(Vector2i(int(s["q"]), int(s["r"])), -1) < 0:
			bad.append(str(s["id"]) + " off-grid")
		if s.get("cma") != null and not cma.has(str(s["cma"])):
			bad.append(str(s["id"]) + " cma")
		if s.get("er") != null and not er.has(str(s["er"])):
			bad.append(str(s["id"]) + " er")
	_check("AI compute sites: on the grid, cma/er exist", bad.is_empty(), bad)
	for name in b["provenance"].get("insets", []):
		var v: Variant = _load(dir, name)
		_check("inset loads: " + name, v != null)
		if v == null:
			continue
		var ig := HexGrid.from_json(v)
		bad = []
		for i in ig.count:
			if ig.cma[i] != "" and not cma.has(ig.cma[i]):
				bad.append(ig.cma[i])
				break
		_check("inset " + name + ": cma ids exist", bad.is_empty(), bad)
	var sc: Dictionary = b["scores"]
	bad = []
	for s in sc.get("cma", {}).get("regions", []):
		if not cma.has(s["id"]):
			bad.append(s["id"])
	for s in sc.get("er", {}).get("regions", []):
		if not er.has(s["id"]):
			bad.append(s["id"])
	_check("scores refer to existing regions", bad.is_empty(), bad)


func _display_rules() -> void:
	for lang in ["en", "fr"]:
		_check("blocked -> Not available (%s)" % lang, I18n.format_metric("gdp_musd", {"status": "blocked", "value": 5.0}, lang) == I18n.t("notAvailable", lang))
		_check("na -> N/A (%s)" % lang, I18n.format_metric("gdp_musd", {"status": "na", "value": 5.0}, lang) == I18n.t("na", lang))
		_check("null value -> N/A (%s)" % lang, I18n.format_metric("gdp_musd", {"status": "ok", "value": null}, lang) == I18n.t("na", lang))
		_check("estimated -> ≈ prefix (%s)" % lang, I18n.format_metric("gdp_musd", {"status": "estimated", "value": 1234.0}, lang).begins_with("≈ "))
	_check("en grouping", I18n.num(1234567.0, "en") == "1,234,567")
	_check("fr grouping and decimal comma", I18n.num(1234.5, "fr", 1) == "1" + I18n.NBSP + "234,5")
	var layers := {"economy_gdp": {"display": true}, "science": {"display": false, "reason": "r"}, "business_density": {"display": true}, "venture_capital": {"display": true}}
	var y := I18n.yield_view("science", {"status": "ok", "value": 10.0, "metric": "science_works_2021_2025"}, layers, "en")
	_check("hidden layer -> yield pending, no number", y["state"] == "pending" and not y["short"].is_valid_float())
	y = I18n.yield_view("growth", {"status": "blocked", "value": 3.0}, layers, "en")
	_check("blocked yield -> no number", y["state"] == "blocked" and not y["short"].contains("3"))
	y = I18n.yield_view("gold", {"status": "estimated", "value": 1500.0, "metric": "gdp_musd"}, layers, "en")
	_check("estimated yield -> ≈", y["short"].begins_with("≈"))


func _gating(b: Dictionary) -> void:
	var layers: Dictionary = b["layers"]
	for l in I18n.LENSES:
		var id: String = l["id"]
		if id == "terrain":
			continue
		_check("lens %s has a layers.json entry" % id, layers.has(id))
		if layers.has(id) and not bool(layers[id].get("display", false)):
			_check("hidden layer %s has a reason (en) and a French reason" % id, str(layers[id].get("reason", "")) != "" and I18n.LAYER_REASON_FR.has(id), id)
	var hidden_fr := []
	for id in layers:
		if not bool(layers[id].get("display", false)) and not I18n.LAYER_REASON_FR.has(id):
			hidden_fr.append(id)
	_check("every hidden layer has a French reason", hidden_fr.is_empty(), hidden_fr)


func _provenance(b: Dictionary) -> void:
	var unresolved := {}
	for lvl in ["cma", "er", "pr"]:
		for r in b["regions"][lvl]:
			for k in r["metrics"]:
				var m: Dictionary = r["metrics"][k]
				if m.get("status") in ["ok", "estimated"] and m.get("source") != null and m.get("source") != "imputed":
					if Provenance.resolve(b, m["source"]).is_empty():
						unresolved[str(m["source"])] = true
	_check("every published figure's source resolves to a provenance input", unresolved.is_empty(), unresolved.keys())
	var bad := []
	for inp in Provenance.inputs(b):
		if str(inp.get("sha256", "")).length() != 64 or str(inp.get("source_url", "")) == "" or str(inp.get("fetched_at", "")) == "":
			bad.append(inp.get("path"))
	_check("every provenance input has sha256, source_url and fetched_at", bad.is_empty(), bad)


func _derived(b: Dictionary) -> void:
	for id in ["economy_gdp", "business_density", "science", "venture_capital"]:
		var L := Lens.build(b, id)
		_check("lens %s builds a data lens" % id, L.is_data_lens and L.metric != "")
		_check("lens %s legend has one row per class" % id, L.legend("en").size() >= L._breaks.size() + 1)
	_check("median odd", Peers.median([3.0, 1.0, 2.0]) == 2.0)
	_check("median even", Peers.median([4.0, 1.0, 2.0, 3.0]) == 2.5)
	var cmas: Array = b["regions"]["cma"]
	var compared := 0
	var bad := []
	for c in cmas:
		if c.get("cmatype") != "B":
			_check("peers skip CAs", Peers.compare(b, c, "gdp_per_capita", "en").is_empty())
			break
	for c in cmas:
		var r := Peers.compare(b, c, "gdp_per_capita", "en")
		if r.is_empty():
			continue
		compared += 1
		if int(r["n"]) < Peers.MIN_PEERS:
			bad.append(c["id"])
	_check("peers: every CMA with GDP gets a band of at least 3", compared > 0 and bad.is_empty(), [compared, bad])



func _comparisons(b: Dictionary) -> void:
	var mk := func(name: String, ms: Dictionary) -> Dictionary: return {"name": name, "cmatype": "B", "metrics": ms}
	var ok := func(v: float, y: String = "2022", src: String = "36-10-0468-01") -> Dictionary: return {"status": "ok", "value": v, "year": y, "source": src}
	var a: Dictionary = mk.call("A", {"gdp_per_capita": ok.call(1.0)})
	var c: Dictionary = mk.call("C", {"gdp_per_capita": ok.call(2.0)})
	_check("compare: same year and source -> ok", Compare.row(a, c, "gdp_per_capita")["state"] == "ok")
	var d: Dictionary = mk.call("D", {"gdp_per_capita": {"status": "estimated", "value": 2.0, "year": "2022", "source": "36-10-0468-01"}})
	_check("compare: an estimate -> care", Compare.row(a, d, "gdp_per_capita")["state"] == "care")
	var e: Dictionary = mk.call("E", {"gdp_per_capita": ok.call(2.0, "2021")})
	var re := Compare.row(a, e, "gdp_per_capita")
	_check("compare: different years -> care, with both years", re["state"] == "care" and re["reasons"][0] == ["reasonYears", "2022", "2021"], re["reasons"])
	var f: Dictionary = mk.call("F", {"gdp_per_capita": {"status": "na", "value": null}})
	_check("compare: N/A -> cannot (never compared with zero)", Compare.row(a, f, "gdp_per_capita")["state"] == "cannot")
	var g: Dictionary = mk.call("G", {"gdp_per_capita": {"status": "blocked", "value": 5.0}})
	_check("compare: blocked -> cannot", Compare.row(a, g, "gdp_per_capita")["state"] == "cannot")
	var h: Dictionary = mk.call("H", {"gdp_per_capita": ok.call(2.0), "gdp_boundary_flag": {"status": "ok", "value": true}})
	_check("compare: GDP boundary flag -> care", Compare.row(a, h, "gdp_per_capita")["state"] == "care")
	_check("verdict: all ok", Compare.verdict([{"state": "ok"}, {"state": "ok"}]) == "ok")
	_check("verdict: none comparable", Compare.verdict([{"state": "cannot"}]) == "cannot")
	_check("verdict: mixed", Compare.verdict([{"state": "ok"}, {"state": "cannot"}]) == "care")
	var by := {}
	for r in b["regions"]["cma"]:
		by[r["name"]] = r
	if by.has("Toronto") and by.has("Montréal"):
		var rs := Compare.rows(b, by["Toronto"], by["Montréal"])
		var shown := []
		for r in rs:
			shown.append(r["metric"])
		_check("compare rows follow layer gating", ("science_works_per_100k" in shown) == bool(b["layers"].get("science", {}).get("display", false)), shown)
		var bad := []
		for r in rs:
			for side in ["a", "b"]:
				var m: Variant = r[side]
				if r["state"] != "cannot" and (typeof(m) != TYPE_DICTIONARY or not I18n.is_number(m.get("value"))):
					bad.append(r["metric"])
		_check("compare rows: every compared value is a real number", bad.is_empty(), bad)


func _contrast() -> void:
	# WCAG 2.x: 7:1 for body text (AAA), 4.5:1 for other text (AA), on the panel surface and the ground.
	for bg in [["surface", Style.SURFACE], ["ground", Style.BG]]:
		_check("contrast text on %s >= 7" % bg[0], Style.contrast(Style.TEXT, bg[1]) >= 7.0, Style.contrast(Style.TEXT, bg[1]))
		_check("contrast muted on %s >= 7" % bg[0], Style.contrast(Style.MUTED, bg[1]) >= 7.0, Style.contrast(Style.MUTED, bg[1]))
		for c in [["gold", Style.GOLD], ["note", Style.NOTE], ["split-a", Style.SPLIT_A], ["split-b", Style.SPLIT_B]]:
			_check("contrast %s on %s >= 4.5" % [c[0], bg[0]], Style.contrast(c[1], bg[1]) >= 4.5, Style.contrast(c[1], bg[1]))
	_check("contrast ink on gold (pressed buttons) >= 4.5", Style.contrast(Style.INK, Style.GOLD) >= 4.5)
	var low := []
	for pr in AtlasOverlay.PROVINCE_BANNER:
		var cr := Style.contrast(AtlasOverlay.INK, AtlasOverlay.PROVINCE_BANNER[pr])
		if cr < 4.5:
			low.append("%s %.2f" % [pr, cr])
	_check("city banner text on every province colour >= 4.5", low.is_empty(), low)
