class_name AtlasOverlay
extends Control
## Screen-space layer over the hex map: city markers and banners with 4X yield icons,
## University Wonders, hover and selection outlines. Drawn in pixels so text and icons
## stay crisp at every zoom. Hit rectangles are kept for clicks and tooltips.

const PROVINCE_BANNER := {
	# Darkened so parchment city names reach WCAG AA (4.5:1) on every banner (checked in tests).
	"10": Color("#2a6380"), "11": Color("#2e6844"), "12": Color("#2b5c8a"), "13": Color("#8a3d3d"),
	"24": Color("#2a4f9a"), "35": Color("#7a2e4f"), "46": Color("#835322"), "47": Color("#4e6623"),
	"48": Color("#246868"), "59": Color("#355f9a"), "60": Color("#635490"), "61": Color("#505f6d"),
	"62": Color("#3b617b"),
}
const YIELD_COLORS := {
	"gold": Color("#f2c230"), "science": Color("#4aa3df"),
	"industry": Color("#e07b39"), "growth": Color("#5cb85c"),
}
const INK := Style.TEXT

var main: Node ## main.gd
var hover_row: int = -1
var hover_grid: HexGrid = null
var hover_city: String = ""
var sel_segments := PackedVector2Array()
var cmp_a_segments := PackedVector2Array()
var cmp_b_segments := PackedVector2Array()
var banner_hits: Array = [] ## [Rect2, cma_id]
var wonder_hits: Array = [] ## [Rect2, wonder dict]
var beacon_hits: Array = [] ## [Rect2, beacon dict]
var compute_hits: Array = [] ## [Rect2, compute site dict]
var blocked: Array[Control] = [] ## UI panels banners must not hide under


func block(c: Control) -> void:
	blocked.append(c)
	c.resized.connect(queue_redraw)
	c.visibility_changed.connect(queue_redraw)
var font: Font ## city names (Cinzel)
var figures: Font ## numbers (Crimson Text, lining figures)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	font = Style.display()
	figures = Style.reading(600)


func _process(_dt: float) -> void:
	if sel_segments.size() > 0 and not Style.reduced_motion:
		queue_redraw() # animated selection glow


func _ws(w: Vector2) -> Vector2:
	return main.cam.world_to_screen(w)


func _draw() -> void:
	banner_hits.clear()
	wonder_hits.clear()
	beacon_hits.clear()
	compute_hits.clear()
	if main == null or main.grid == null:
		return
	var cam: MapCamera = main.cam
	var z: float = cam.zoom.x
	var grid: HexGrid = main.grid
	var hex_px: float = grid.d * HexGeo.KM * z
	var vs := get_viewport_rect().size

	# Hover outline
	if hover_row >= 0 and hover_grid != null:
		var c := hover_grid.center(hover_row)
		var corners := HexGeo.vertices(hover_grid.d)
		var pts := PackedVector2Array()
		for k in 7:
			pts.append(_ws(c + corners[k % 6]))
		draw_polyline(pts, Color(0, 0, 0, 0.8), 4.0, true)
		draw_polyline(pts, Color(1, 1, 1, 0.95), 2.0, true)

	# Selection outline with a pulsing glow
	if sel_segments.size() > 0:
		var pts := PackedVector2Array()
		pts.resize(sel_segments.size())
		for k in sel_segments.size():
			pts[k] = _ws(sel_segments[k])
		var pulse := 1.0 if Style.reduced_motion else 0.5 + 0.5 * sin(Time.get_ticks_msec() * 0.004)
		draw_multiline(pts, Color(1.0, 0.82, 0.3, 0.25 + 0.2 * pulse), 9.0)
		draw_multiline(pts, Color(0.05, 0.05, 0.05, 0.9), 4.5)
		draw_multiline(pts, Color(1.0, 0.86, 0.4).lerp(Color.WHITE, pulse), 2.2)

	# Comparison outlines: first place in SPLIT_A, second in SPLIT_B (no animation).
	for pair in [[cmp_a_segments, Style.SPLIT_A], [cmp_b_segments, Style.SPLIT_B]]:
		var segs: PackedVector2Array = pair[0]
		if segs.is_empty():
			continue
		var pts := PackedVector2Array()
		pts.resize(segs.size())
		for k in segs.size():
			pts[k] = _ws(segs[k])
		draw_multiline(pts, Color(0, 0, 0, 0.85), 5.0)
		draw_multiline(pts, pair[1], 2.6)

	var cities: Array = main.bundle["features"].get("cities", [])
	# City markers
	for c in cities:
		var is_cma: bool = c.get("cmatype") == "B"
		if not is_cma and hex_px < 14.0:
			continue
		var sp := _ws(HexGeo.center(int(c["q"]), int(c["r"]), grid.d))
		if sp.x < -30 or sp.y < -30 or sp.x > vs.x + 30 or sp.y > vs.y + 30:
			continue
		_city_marker(sp, is_cma, hex_px, c["id"] == hover_city)

	var off := maxf(6.0, hex_px * 0.28)
	# Banners: largest cities first, skipped when they would overlap one already placed
	# (same label rule as HexMap.tsx).
	var min_pop := 0.0 if hex_px > 30.0 else (300000.0 if hex_px > 12.0 else 900000.0)
	var show_yields := hex_px >= 9.0
	var labelled := []
	for c in cities:
		if c.get("cmatype") != "B":
			continue
		var cma: Variant = main.cma_by_id.get(c["id"])
		if cma == null:
			continue
		var pop: Variant = cma["metrics"].get("population", {}).get("value")
		if not I18n.is_number(pop) or float(pop) < min_pop:
			continue
		labelled.append([float(pop), c, cma])
	labelled.sort_custom(func(a, b): return a[0] > b[0])
	var placed: Array[Rect2] = []
	for b in blocked:
		if b.is_visible_in_tree():
			placed.append(b.get_global_rect())
	for item in labelled:
		var c: Dictionary = item[1]
		var cma: Dictionary = item[2]
		var sp := _ws(HexGeo.center(int(c["q"]), int(c["r"]), grid.d))
		if sp.x < 0 or sp.y < 0 or sp.x > vs.x or sp.y > vs.y:
			continue
		_banner(c, cma, sp, show_yields, placed)

	# Map markers are drawn after the banners so a banner never hides them.
	# University Wonders
	var wonders: Array = main.bundle["features"].get("wonders", {}).get("items", [])
	for w in wonders:
		var sp := _ws(HexGeo.center(int(w["q"]), int(w["r"]), grid.d)) + Vector2(off, -off)
		if sp.x < -20 or sp.y < -20 or sp.x > vs.x + 20 or sp.y > vs.y + 20:
			continue
		var r := clampf(hex_px * 0.18, 6.0, 13.0)
		_wonder_icon(sp, r, int(w["rank"]), hex_px >= 16.0)
		wonder_hits.append([Rect2(sp - Vector2(r, r), Vector2(2 * r, 2 * r)), w])

	# Global Innovation Cluster head offices: blue diamonds, lower-left of the city hex,
	# only while layers.json cluster_beacons.display is true (as HexMap.tsx).
	if bool(main.bundle["layers"].get("cluster_beacons", {}).get("display", false)):
		for b in main.bundle["features"].get("beacons", {}).get("items", []):
			var sp := _ws(HexGeo.center(int(b["q"]), int(b["r"]), grid.d)) + Vector2(-off, off)
			if sp.x < -20 or sp.y < -20 or sp.x > vs.x + 20 or sp.y > vs.y + 20:
				continue
			var r := clampf(hex_px * 0.2, 7.0, 13.0)
			AtlasOverlay.draw_beacon(self, sp, r)
			beacon_hits.append([Rect2(sp - Vector2(r, r), Vector2(2 * r, 2 * r)), b])

	# AI compute & infrastructure (BC only): orange squares at the upper-left of the hex; several
	# on one hex fan out in rows of three (as HexMap.tsx), only while layers.ai_compute.display.
	if bool(main.bundle["layers"].get("ai_compute", {}).get("display", false)):
		var per_hex := {}
		for site in main.bundle["features"].get("ai_compute", {}).get("items", []):
			var k := Vector2i(int(site["q"]), int(site["r"]))
			var n: int = per_hex.get(k, 0)
			per_hex[k] = n + 1
			var sz := clampf(hex_px * 0.16, 8.0, 11.0)
			var sp := _ws(HexGeo.center(k.x, k.y, grid.d)) + Vector2(-off + (n % 3) * (sz + 1.0), -off + int(n / 3) * (sz + 1.0))
			if sp.x < -20 or sp.y < -20 or sp.x > vs.x + 20 or sp.y > vs.y + 20:
				continue
			AtlasOverlay.draw_compute(self, sp, sz)
			compute_hits.append([Rect2(sp - Vector2(sz, sz) * 0.5, Vector2(sz, sz)), site])


func _city_marker(sp: Vector2, is_cma: bool, hex_px: float, hot: bool) -> void:
	var r := clampf(hex_px * (0.22 if is_cma else 0.15), 2.5 if is_cma else 2.0, 9.0 if is_cma else 6.0)
	# a small walled-city hexagon, Civ style
	var pts := PackedVector2Array()
	for k in 6:
		var a := deg_to_rad(30.0 + 60.0 * k)
		pts.append(sp + Vector2(cos(a), sin(a)) * r)
	draw_colored_polygon(pts, Color("#f3e6c4") if not hot else Color.WHITE)
	pts.append(pts[0])
	draw_polyline(pts, Color("#1b1b1b"), 1.6 if r > 4 else 1.1, true)
	if r > 5.0:
		draw_circle(sp, r * 0.38, Color("#8a2f2a"))


func _wonder_icon(sp: Vector2, r: float, rank: int, show_rank: bool) -> void:
	var diamond := PackedVector2Array([sp + Vector2(0, -r), sp + Vector2(r, 0), sp + Vector2(0, r), sp + Vector2(-r, 0)])
	draw_colored_polygon(diamond, Lens.WONDER)
	diamond.append(diamond[0])
	draw_polyline(diamond, Style.GOLD, 1.6, true)
	if r >= 7.0:
		# a tiny temple: pediment + three columns
		var s := r * 0.42
		draw_colored_polygon(PackedVector2Array([sp + Vector2(-s, -s * 0.35), sp + Vector2(0, -s * 0.95), sp + Vector2(s, -s * 0.35)]), Color.WHITE)
		for k in 3:
			var x := -s * 0.7 + k * s * 0.7
			draw_rect(Rect2(sp + Vector2(x - s * 0.12, -s * 0.3), Vector2(s * 0.24, s * 0.9)), Color.WHITE)
		draw_rect(Rect2(sp + Vector2(-s, s * 0.6), Vector2(2 * s, s * 0.22)), Color.WHITE)
	if show_rank:
		var txt := "#%d" % rank
		draw_string_outline(font, sp + Vector2(r + 2, 4), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, 3, Color(0, 0, 0, 0.85))
		draw_string(font, sp + Vector2(r + 2, 4), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color("#e9d5ff"))


func _banner(c: Dictionary, cma: Dictionary, sp: Vector2, show_yields: bool, placed: Array[Rect2]) -> void:
	var lang: String = main.lang
	var name: String = c["name"]
	var fs := 13
	var pop_txt := I18n.compact_population(cma["metrics"].get("population"), lang)
	var name_w := font.get_string_size(name, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var pop_w := figures.get_string_size(pop_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x if pop_txt != "" else 0.0
	var h := 20.0
	var badge_w := pop_w + 10.0 if pop_txt != "" else 0.0
	var w := name_w + 14.0 + badge_w

	var yields: Array = []
	var yw := 0.0
	if show_yields:
		for kind in I18n.YIELD_ORDER:
			var yv := I18n.yield_view(kind, c["yields"].get(kind), main.bundle["layers"], lang)
			var tw := figures.get_string_size(yv["short"], HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x
			yields.append([kind, yv, tw])
			yw += 14.0 + tw + 6.0
		yw += 6.0
	var total_w := maxf(w, yw)
	var total_h := h + (17.0 if show_yields else 0.0)
	# Prefer above the city (Civ style), else below.
	var above := Rect2(Vector2(sp.x - total_w * 0.5, sp.y - 10.0 - total_h), Vector2(total_w, total_h))
	var below := Rect2(Vector2(sp.x - total_w * 0.5, sp.y + 10.0), Vector2(total_w, total_h))
	var box := Rect2()
	var ok := false
	for cand: Rect2 in [above, below]:
		if cand.position.x < 0 or cand.end.x > get_viewport_rect().size.x or cand.position.y < 0 or cand.end.y > get_viewport_rect().size.y:
			continue
		var hit := false
		for p in placed:
			if p.grow(2.0).intersects(cand):
				hit = true
				break
		if not hit:
			box = cand
			ok = true
			break
	if not ok:
		return
	placed.append(box)
	banner_hits.append([box, str(c["id"])])

	var pr: String = cma.get("pruids", [""])[0]
	var col: Color = PROVINCE_BANNER.get(pr, Color("#3a4a5a"))
	var selected: bool = main.selection.get("id", "") == c["id"]
	var hot: bool = c["id"] == hover_city
	var bx := Rect2(Vector2(sp.x - w * 0.5, box.position.y), Vector2(w, h))
	var sb := StyleBoxFlat.new()
	sb.bg_color = col.lightened(0.12) if hot else col
	sb.set_corner_radius_all(4)
	sb.set_border_width_all(2 if selected else 1)
	sb.border_color = Style.GOLD if selected else Style.LINE
	sb.shadow_color = Color(0, 0, 0, 0.45)
	sb.shadow_size = 3
	draw_style_box(sb, bx)
	if pop_txt != "":
		var badge := Rect2(bx.position + Vector2(2, 2), Vector2(badge_w, h - 4))
		var sb2 := StyleBoxFlat.new()
		sb2.bg_color = col.darkened(0.45)
		sb2.set_corner_radius_all(3)
		draw_style_box(sb2, badge)
		draw_string(figures, badge.position + Vector2(5, 13), pop_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Style.TEXT)
	draw_string(font, bx.position + Vector2(badge_w + 7, 14.5), name, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, INK)
	# stem from banner to city
	var stem_from := Vector2(sp.x, bx.end.y if box.position.y < sp.y else bx.position.y)
	draw_line(stem_from, sp, Color(0, 0, 0, 0.5), 1.0, true)

	if show_yields:
		var yr := Rect2(Vector2(sp.x - yw * 0.5, bx.end.y + 1.0), Vector2(yw, 15.0))
		var sb3 := StyleBoxFlat.new()
		sb3.bg_color = Color(Style.BG, 0.88)
		sb3.set_corner_radius_all(7)
		draw_style_box(sb3, yr)
		var x := yr.position.x + 6.0
		var cy := yr.position.y + 7.5
		for y in yields:
			var kind: String = y[0]
			var yv: Dictionary = y[1]
			var dim: bool = yv["state"] in ["na", "blocked", "pending"]
			AtlasOverlay.draw_yield_icon(self, kind, Vector2(x + 6.0, cy), 5.5, dim)
			var tc := Style.MUTED if dim else Style.TEXT
			draw_string(figures, Vector2(x + 14.0, cy + 4.0), yv["short"], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, tc)
			x += 14.0 + float(y[2]) + 6.0


## Procedural yield glyphs: gold coin, science atom, industry gear, growth sprout.
static func draw_yield_icon(ci: CanvasItem, kind: String, p: Vector2, r: float, dim: bool) -> void:
	var col: Color = YIELD_COLORS[kind]
	if dim:
		col = Color(0.45, 0.47, 0.5)
	match kind:
		"gold":
			ci.draw_circle(p, r, col.darkened(0.25))
			ci.draw_circle(p, r * 0.78, col)
			ci.draw_arc(p, r * 0.45, 0, TAU, 12, col.darkened(0.3), 1.0, true)
		"science":
			ci.draw_circle(p, r * 0.32, col.lightened(0.3))
			for k in 3:
				ci.draw_set_transform(p, k * PI / 3.0, Vector2(1.0, 0.38))
				ci.draw_arc(Vector2.ZERO, r, 0, TAU, 18, col, 1.3, true)
			ci.draw_set_transform_matrix(Transform2D.IDENTITY)
		"industry":
			for k in 6:
				var a := k * TAU / 6.0
				ci.draw_set_transform(p, a, Vector2.ONE)
				ci.draw_rect(Rect2(Vector2(r * 0.55, -r * 0.22), Vector2(r * 0.45, r * 0.44)), col)
			ci.draw_set_transform_matrix(Transform2D.IDENTITY)
			ci.draw_circle(p, r * 0.68, col)
			ci.draw_circle(p, r * 0.28, Color(0.06, 0.08, 0.1))
		"growth":
			ci.draw_line(p + Vector2(0, r), p + Vector2(0, -r * 0.2), col, 1.6, true)
			ci.draw_set_transform(p + Vector2(-r * 0.35, -r * 0.3), -0.6, Vector2(1.0, 0.55))
			ci.draw_circle(Vector2.ZERO, r * 0.5, col)
			ci.draw_set_transform(p + Vector2(r * 0.35, -r * 0.45), 0.6, Vector2(1.0, 0.55))
			ci.draw_circle(Vector2.ZERO, r * 0.55, col.lightened(0.1))
			ci.draw_set_transform_matrix(Transform2D.IDENTITY)


## Cluster beacon: blue diamond with a small three-node network glyph.
static func draw_beacon(ci: CanvasItem, p: Vector2, r: float) -> void:
	var pts := PackedVector2Array([p + Vector2(0, -r), p + Vector2(r, 0), p + Vector2(0, r), p + Vector2(-r, 0)])
	ci.draw_colored_polygon(pts, Lens.BEACON)
	pts.append(pts[0])
	ci.draw_polyline(pts, Color.WHITE, 1.5, true)
	if r >= 7.0:
		var s := r * 0.38
		var a := p + Vector2(0, -s)
		var b := p + Vector2(-s, s * 0.7)
		var c := p + Vector2(s, s * 0.7)
		ci.draw_polyline(PackedVector2Array([a, b, c, a]), Color(1, 1, 1, 0.9), 1.0, true)
		for q in [a, b, c]:
			ci.draw_circle(q, maxf(1.2, r * 0.12), Color.WHITE)


## AI compute site: orange square with a white rim and a small inner chip outline.
static func draw_compute(ci: CanvasItem, p: Vector2, sz: float) -> void:
	var r := Rect2(p - Vector2(sz, sz) * 0.5, Vector2(sz, sz))
	ci.draw_rect(r, Lens.COMPUTE)
	ci.draw_rect(r, Color.WHITE, false, 1.0)
	if sz >= 9.0:
		ci.draw_rect(r.grow(-sz * 0.28), Color(1, 1, 1, 0.85), false, 1.0)
