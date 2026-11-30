class_name HexGeo
extends RefCounted
## Pointy-top axial hex geometry, ported from web/src/hex.ts (which matches
## pipeline/builders/hexgrid.py).
##
## Canada Albers metres:  x = d (q + r/2),  y = 1.5 s r,  s = d / sqrt(3).
## World units here are kilometres with y pointing down (Godot screen convention),
## so world = (x, -y) / 1000. Keeping the world in km keeps float32 vertices precise
## and camera zoom in a comfortable range.

const SQRT3 := 1.7320508075688772
const KM := 0.001

const NEIGHBOURS: Array[Vector2i] = [
	Vector2i(1, 0), Vector2i(1, -1), Vector2i(0, -1),
	Vector2i(-1, 0), Vector2i(-1, 1), Vector2i(0, 1),
]


static func side(d: float) -> float:
	return d / SQRT3


## Hex centre in world units (km, y down).
static func center(q: int, r: int, d: float) -> Vector2:
	return Vector2(d * (q + r * 0.5), -1.5 * side(d) * r) * KM


## Corner offsets (world units) from a hex centre, at 30 + 60k degrees.
static func vertices(d: float) -> PackedVector2Array:
	var s := side(d) * KM
	var out := PackedVector2Array()
	for k in 6:
		var a := deg_to_rad(30.0 + 60.0 * k)
		out.append(Vector2(s * cos(a), -s * sin(a)))
	return out


## For each neighbour direction, the two corner offsets of the shared edge.
static func edge_offsets(d: float) -> Array:
	var s := side(d) * KM
	var out := []
	for n in NEIGHBOURS:
		var c := center(n.x, n.y, d)
		var a := atan2(c.y, c.x)
		out.append([
			Vector2(s * cos(a - PI / 6.0), s * sin(a - PI / 6.0)),
			Vector2(s * cos(a + PI / 6.0), s * sin(a + PI / 6.0)),
		])
	return out


## World point -> containing hex (cube rounding), as in hex.ts pointToHex.
static func point_to_hex(p: Vector2, d: float) -> Vector2i:
	var x := p.x / KM
	var y := -p.y / KM
	var r := y / (1.5 * side(d))
	var q := x / d - r / 2.0
	var cx := q
	var cz := r
	var cy := -cx - cz
	var rx := roundf(cx)
	var ry := roundf(cy)
	var rz := roundf(cz)
	var dx := absf(rx - cx)
	var dy := absf(ry - cy)
	var dz := absf(rz - cz)
	if dx > dy and dx > dz:
		rx = -ry - rz
	elif dy > dz:
		ry = -rx - rz
	else:
		rz = -rx - ry
	return Vector2i(int(rx), int(rz))
