shader_type canvas_item;
// Civilization-style terrain tiles. The vertex colour is the lens colour (from lens.gd,
// identical to the 2D atlas); its alpha carries the biome index. The shader only adds
// shape (bevel, light, biome glyphs): it never changes which class a hex is in. In data
// lenses `detail` is 0, so the choropleth colour is read without glyphs over it.

uniform float zoom = 1.0;          // screen pixels per world unit
uniform float hex_radius = 11.547; // corner radius, world units
uniform float detail = 1.0;        // 1 = terrain glyphs, 0 = flat tiles
uniform float grid_lines = 1.0;
uniform float motion = 1.0;       // 0 under "less motion": water stops rippling

varying vec2 hex_center;

void vertex() {
	hex_center = VERTEX - UV * hex_radius;
}

float hash(vec2 p) {
	p = mod(p, 997.0);
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float hex_edge(vec2 p) {
	float m = max(abs(p.x), max(abs(dot(p, vec2(0.5, 0.8660254))), abs(dot(p, vec2(-0.5, 0.8660254)))));
	return 0.8660254 - m;
}

// Filled triangle, apex up (screen y grows downward). c = base centre.
float tri(vec2 p, vec2 c, float w, float h, float aa) {
	float t = (p.y - (c.y - h)) / h;
	float inside_y = smoothstep(-aa, aa, t) * smoothstep(-aa, aa, 1.0 - t);
	float half_w = w * clamp(t, 0.0, 1.0);
	return inside_y * smoothstep(aa, -aa, abs(p.x - c.x) - half_w);
}

float disc(vec2 p, vec2 c, float r, float aa) {
	return smoothstep(aa, -aa, length(p - c) - r);
}

float seg(vec2 p, vec2 a, vec2 b, float w, float aa) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return smoothstep(aa, -aa, length(pa - ba * h) - w);
}

vec4 glyph(int biome, vec2 p, vec2 s, vec3 base, float aa) {
	vec3 col = base;
	float a = 0.0;
	vec2 j = (s - 0.5) * 0.18;
	if (biome == 0) { // boreal forest: conifers
		vec2 c1 = vec2(-0.34, 0.34) + j;
		vec2 c2 = vec2(0.32, 0.38) - j;
		vec2 c3 = vec2(0.0, -0.02) + j.yx;
		float t = max(tri(p, c1, 0.17, 0.46, aa), max(tri(p, c2, 0.15, 0.40, aa), tri(p, c3, 0.19, 0.52, aa)));
		float trunk = max(seg(p, c1, c1 + vec2(0.0, 0.08), 0.025, aa), max(seg(p, c2, c2 + vec2(0.0, 0.08), 0.025, aa), seg(p, c3, c3 + vec2(0.0, 0.08), 0.025, aa)));
		col = mix(base * 0.48, base * 0.62, step(0.0, p.x - (c3.x - 0.02)));
		a = max(t, trunk);
	} else if (biome == 1) { // temperate forest: round canopies
		vec2 c1 = vec2(-0.30, 0.18) + j;
		vec2 c2 = vec2(0.30, 0.22) - j;
		vec2 c3 = vec2(0.0, -0.22) + j.yx;
		float d1 = disc(p, c1, 0.21, aa);
		float d2 = disc(p, c2, 0.19, aa);
		float d3 = disc(p, c3, 0.22, aa);
		a = max(d1, max(d2, d3));
		float lit = max(disc(p, c1 + vec2(-0.06, -0.06), 0.09, aa), max(disc(p, c2 + vec2(-0.06, -0.06), 0.08, aa), disc(p, c3 + vec2(-0.06, -0.06), 0.09, aa)));
		col = mix(base * 0.66, base * 1.12, lit);
	} else if (biome == 2) { // prairie & cropland: field strips
		float ang = s.x * 3.14159;
		vec2 dir = vec2(cos(ang), sin(ang));
		float f = fract(dot(p, dir) * 3.2 + s.y);
		float band = smoothstep(0.46, 0.5, f) * smoothstep(0.98, 0.94, f);
		col = mix(base * 0.86, vec3(0.93, 0.84, 0.52), step(0.5, s.y));
		a = band * 0.55;
	} else if (biome == 3) { // tundra: frost and stones
		vec2 g = floor(p * 4.0 + s * 7.0);
		vec2 f = fract(p * 4.0 + s * 7.0) - 0.5;
		float h = hash(g + s * 13.0);
		float dot_m = smoothstep(aa * 4.0, -aa * 4.0, length(f) - 0.16) * step(0.62, h);
		col = mix(vec3(0.95, 0.96, 0.97), base * 0.62, step(0.88, h));
		a = dot_m * 0.85;
	} else if (biome == 4) { // wetland: open water and reeds
		float w1 = seg(p, vec2(-0.42, 0.20) + j, vec2(-0.08, 0.20) + j, 0.035, aa);
		float w2 = seg(p, vec2(0.05, -0.12) - j, vec2(0.40, -0.12) - j, 0.035, aa);
		float w3 = seg(p, vec2(-0.18, -0.34), vec2(0.10, -0.34), 0.03, aa);
		float reeds = max(seg(p, vec2(0.18, 0.42), vec2(0.15, 0.14), 0.02, aa), max(seg(p, vec2(0.26, 0.42), vec2(0.30, 0.18), 0.02, aa), seg(p, vec2(-0.30, -0.02), vec2(-0.28, -0.26), 0.02, aa)));
		float water = max(w1, max(w2, w3));
		col = mix(base * 0.5, vec3(0.42, 0.62, 0.78), water);
		a = max(water, reeds);
	} else if (biome == 5) { // alpine & barren: peaks with snowcaps
		vec2 c1 = vec2(-0.08, 0.40) + j * 0.5;
		vec2 c2 = vec2(0.34, 0.42);
		float m1 = tri(p, c1, 0.42, 0.78, aa);
		float m2 = tri(p, c2, 0.24, 0.46, aa);
		float snow = max(tri(p, c1 - vec2(0.0, 0.50), 0.42 * 0.36, 0.28, aa), tri(p, c2 - vec2(0.0, 0.30), 0.24 * 0.36, 0.16, aa));
		float shade = step(c1.x, p.x);
		col = mix(mix(base * 0.72, base * 0.55, shade), vec3(0.97, 0.98, 1.0), snow);
		a = max(m1, m2);
	} else if (biome == 6) { // urban: city blocks with lit windows
		vec2 g = floor((p + 0.6) * 3.4);
		vec2 f = fract((p + 0.6) * 3.4);
		float h = hash(g + s * 31.0);
		float block = smoothstep(0.12, 0.12 + aa * 3.0, f.x) * smoothstep(0.88, 0.88 - aa * 3.0, f.x)
			* smoothstep(0.12, 0.12 + aa * 3.0, f.y) * smoothstep(0.88, 0.88 - aa * 3.0, f.y);
		col = mix(base * 0.62, vec3(0.98, 0.86, 0.55), step(0.78, h));
		a = block * step(0.25, h) * 0.9;
	} else if (biome == 7) { // water: ripples
		float tm = TIME * motion;
		float wv = sin((p.x + s.x) * 9.0 + sin(p.y * 6.0 + tm * 0.8) * 1.4 + tm * 0.6);
		float ripple = smoothstep(0.82, 0.97, wv) * smoothstep(0.75, 0.2, length(p));
		col = vec3(0.88, 0.94, 0.98);
		a = ripple * 0.55;
	}
	return vec4(col, a);
}

void fragment() {
	vec2 p = UV;
	int biome = int(round(COLOR.a * 16.0)) - 2;
	vec3 base = COLOR.rgb;
	float px = zoom * hex_radius;
	float aa = 1.2 / max(px, 1.0);
	float e = hex_edge(p);
	float bevel = smoothstep(0.0, 0.17, e);
	vec3 col = base * mix(0.78, 1.0, bevel);
	col += vec3(0.07) * clamp(-(p.x + p.y) * 0.6, -1.0, 1.0) * bevel;
	float lod = smoothstep(6.0, 13.0, px) * detail;
	if (lod > 0.001) {
		vec2 s = vec2(hash(hex_center), hash(hex_center + 17.31));
		vec4 g = glyph(biome, p, s, base, aa);
		col = mix(col, g.rgb, clamp(g.a, 0.0, 1.0) * lod);
	}
	float edge_line = (1.0 - smoothstep(0.0, aa * 1.6, e)) * smoothstep(9.0, 22.0, px) * 0.45 * grid_lines;
	col = mix(col, col * 0.5, edge_line);
	COLOR = vec4(col, 1.0);
}
