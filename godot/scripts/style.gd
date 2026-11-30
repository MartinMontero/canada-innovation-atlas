class_name Style
extends RefCounted
## Colours, fonts and motion for the 4X view's interface (the map's lens colours stay in lens.gd).
## Palette and type follow the design tokens of "Archive Argues With Itself" (MIT; fonts under the
## SIL Open Font License 1.1, see fonts/OFL-*.txt): near-black ground, parchment text, dark gold,
## Cinzel for headings and labels, Crimson Text with lining tabular figures for reading and numbers.
## Contrast ratios are checked in tests/run_checks.gd (WCAG 2.x formula below).

const BG := Color("#0e0c09")
const SURFACE := Color("#1a1710")
const SURFACE_2 := Color("#242016")
const HAIR := Color("#3a3320")
const LINE := Color("#8a7f5f")
const TEXT := Color("#e8dfc0")
const MUTED := Color("#c2b791")
const GOLD := Color("#d4a017")
const ACCENT := Color("#b8860b")
const SPLIT_A := Color("#7ec8a0") ## first place of a comparison
const SPLIT_B := Color("#d4936a") ## second place of a comparison
const NOTE := Color("#e9cf8a") ## caveats and pending notes
const INK := Color("#0e0c09") ## text on gold or parchment fills

const FONT_FILES := {
	"display_600": "res://fonts/cinzel-latin-600-normal.woff2",
	"display_700": "res://fonts/cinzel-latin-700-normal.woff2",
	"reading_400": "res://fonts/crimson-text-latin-400-normal.woff2",
	"reading_600": "res://fonts/crimson-text-latin-600-normal.woff2",
	"reading_italic": "res://fonts/crimson-text-latin-400-italic.woff2",
}

## Reduced motion: water and sea stop moving, the selection stops pulsing, the camera jumps.
static var reduced_motion := false
static var _cache := {}


static func _font(key: String, figures: bool) -> Font:
	var ck := key + ("_fig" if figures else "")
	if _cache.has(ck):
		return _cache[ck]
	var base: Font = load(FONT_FILES[key]) if ResourceLoader.exists(FONT_FILES[key]) else null
	if base == null:
		_cache[ck] = ThemeDB.fallback_font
		return _cache[ck]
	var v := FontVariation.new()
	v.base_font = base
	# The Latin subsets lack symbols such as ≈ and −: fall back to the engine font for those.
	v.fallbacks = [ThemeDB.fallback_font]
	if figures:
		var ts := TextServerManager.get_primary_interface()
		v.opentype_features = {ts.name_to_tag("lnum"): 1, ts.name_to_tag("tnum"): 1}
	_cache[ck] = v
	return v


## Cinzel: headings, labels, buttons, city names.
static func display(weight: int = 600) -> Font:
	return _font("display_700" if weight >= 700 else "display_600", false)


## Crimson Text with lining tabular figures: reading text and every number.
static func reading(weight: int = 400) -> Font:
	return _font("reading_600" if weight >= 600 else "reading_400", true)


static func italic() -> Font:
	return _font("reading_italic", false)


static func _lin(c: float) -> float:
	return c / 12.92 if c <= 0.04045 else pow((c + 0.055) / 1.055, 2.4)


## WCAG 2.x relative luminance and contrast ratio (1..21).
static func luminance(c: Color) -> float:
	return 0.2126 * _lin(c.r) + 0.7152 * _lin(c.g) + 0.0722 * _lin(c.b)


static func contrast(a: Color, b: Color) -> float:
	var la := luminance(a)
	var lb := luminance(b)
	return (maxf(la, lb) + 0.05) / (minf(la, lb) + 0.05)
