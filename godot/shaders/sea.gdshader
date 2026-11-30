shader_type canvas_item;
// Ocean behind the map: a deep-to-shallow gradient with slow world-anchored swells.

uniform vec2 cam_pos = vec2(0.0);
uniform float zoom = 1.0;
uniform vec2 view_size = vec2(1280.0, 720.0);
uniform float motion = 1.0; // 0 under "less motion": the swell stands still

void fragment() {
	vec2 sp = UV * view_size;
	vec2 w = (sp - view_size * 0.5) / zoom + cam_pos;
	vec3 deep = vec3(0.075, 0.17, 0.25);
	vec3 shallow = vec3(0.14, 0.30, 0.40);
	vec3 col = mix(shallow, deep, clamp(UV.y * 0.8 + 0.1, 0.0, 1.0));
	float tm = TIME * motion;
	float sw = sin(w.x * 0.035 + sin(w.y * 0.021) * 2.5 + tm * 0.5) * sin(w.y * 0.04 + tm * 0.33);
	col += vec3(0.025, 0.035, 0.04) * sw;
	float vign = smoothstep(1.2, 0.35, length(UV - 0.5));
	col *= mix(0.78, 1.0, vign);
	COLOR = vec4(col, 1.0);
}
