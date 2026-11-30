shader_type canvas_item;
// Constant-screen-width border lines with a soft halo. Geometry from MeshBuild.line_mesh:
// UV = normal * side, COLOR.rg = tangent extension (0..1), COLOR.b = across-line 0..1.

uniform float zoom = 1.0;            // screen pixels per world unit
uniform float width_px = 2.0;        // core line width
uniform float halo_px = 0.0;         // extra halo on each side
uniform vec4 line_color : source_color = vec4(0.1, 0.1, 0.1, 1.0);
uniform vec4 halo_color : source_color = vec4(1.0, 1.0, 1.0, 0.0);
uniform float fade_below_px = 0.0;   // hide when a hex is smaller than this on screen
uniform float hex_px = 100.0;

varying float across;

// Halos shrink away when hexes are tiny on screen, so national-scale borders stay crisp.
float halo_eff() {
	return halo_px * smoothstep(4.0, 16.0, hex_px);
}

void vertex() {
	float half_w = (width_px * 0.5 + halo_eff() + 1.0) / zoom;
	vec2 tangent = COLOR.rg * 2.0 - 1.0;
	VERTEX += (UV + tangent) * half_w;
	across = COLOR.b;
}

void fragment() {
	float total = width_px * 0.5 + halo_eff() + 1.0;
	float d = abs(across * 2.0 - 1.0) * total; // pixels from the centre line
	float core = 1.0 - smoothstep(width_px * 0.5 - 0.5, width_px * 0.5 + 0.5, d);
	float halo = (1.0 - smoothstep(width_px * 0.5, total, d)) * halo_color.a;
	vec4 c = mix(vec4(halo_color.rgb, halo), line_color, core);
	c.a = max(core * line_color.a, halo);
	c.a *= smoothstep(fade_below_px * 0.6, fade_below_px, hex_px);
	COLOR = c;
}
