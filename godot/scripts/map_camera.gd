class_name MapCamera
extends Camera2D
## Smooth pan/zoom: wheel/pinch zooms toward the cursor, drag pans with inertia,
## arrows/WASD pan, +/- zoom. A click (press + release without dragging) emits `clicked`.

signal view_changed
signal clicked(screen_pos: Vector2)
signal hovered(screen_pos: Vector2)

var target_pos := Vector2.ZERO
var target_zoom := 1.0
var min_zoom := 0.02
var max_zoom := 30.0

var _dragging := false
var _moved := false
var _press_pos := Vector2.ZERO
var _velocity := Vector2.ZERO
var _anchor_active := false
var _anchor_world := Vector2.ZERO
var _anchor_screen := Vector2.ZERO
var _last := Transform2D()


func _ready() -> void:
	position_smoothing_enabled = false
	anchor_mode = Camera2D.ANCHOR_MODE_DRAG_CENTER
	target_pos = position
	target_zoom = zoom.x


func view_size() -> Vector2:
	return get_viewport_rect().size


func screen_to_world(sp: Vector2) -> Vector2:
	return position + (sp - view_size() * 0.5) / zoom.x


func world_to_screen(wp: Vector2) -> Vector2:
	return (wp - position) * zoom.x + view_size() * 0.5


## Fit world rect `r` into the screen rect `free` (the part of the view not covered by
## panels); the whole view when `free` is empty.
func fit_rect(r: Rect2, instant: bool = false, margin: float = 0.92, free: Rect2 = Rect2()) -> void:
	if r.size.x <= 0.0 or r.size.y <= 0.0:
		return
	var vs := view_size()
	if free.size.x <= 0.0 or free.size.y <= 0.0:
		free = Rect2(Vector2.ZERO, vs)
	var z := clampf(minf(free.size.x / r.size.x, free.size.y / r.size.y) * margin, min_zoom, max_zoom)
	_anchor_active = false
	_velocity = Vector2.ZERO
	target_zoom = z
	target_pos = r.get_center() - (free.get_center() - vs * 0.5) / z
	if instant:
		zoom = Vector2(z, z)
		position = target_pos
		_emit_if_changed()


func zoom_by(f: float, at_screen: Variant = null) -> void:
	var sp: Vector2 = at_screen if at_screen != null else view_size() * 0.5
	_anchor_screen = sp
	_anchor_world = screen_to_world(sp)
	_anchor_active = true
	_velocity = Vector2.ZERO
	target_zoom = clampf(target_zoom * f, min_zoom, max_zoom)


func pan_by_pixels(d: Vector2) -> void:
	_anchor_active = false
	target_pos += d / zoom.x


func _process(delta: float) -> void:
	if not _dragging and _velocity.length_squared() > 1.0:
		target_pos += _velocity * delta / zoom.x
		_velocity *= pow(0.004, delta)
	var t := 1.0 if Style.reduced_motion else 1.0 - exp(-delta * 12.0)
	if Style.reduced_motion:
		_velocity = Vector2.ZERO
	var z := exp(lerpf(log(zoom.x), log(target_zoom), t))
	if absf(z - target_zoom) / target_zoom < 0.002:
		z = target_zoom
	zoom = Vector2(z, z)
	if _anchor_active:
		position = _anchor_world - (_anchor_screen - view_size() * 0.5) / z
		target_pos = position
		if z == target_zoom:
			_anchor_active = false
	elif _dragging:
		position = target_pos
	else:
		position = position.lerp(target_pos, t)
		if position.distance_squared_to(target_pos) * z * z < 0.01:
			position = target_pos
	_emit_if_changed()


func _emit_if_changed() -> void:
	var cur := Transform2D(0.0, zoom, 0.0, position)
	if cur != _last:
		_last = cur
		view_changed.emit()


func _unhandled_input(event: InputEvent) -> void:
	# A wheel or pinch over a panel (for example a scrolled-to-the-end inspector) must not zoom the map.
	if (event is InputEventMouseButton and (event as InputEventMouseButton).button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]) 			or event is InputEventMagnifyGesture or event is InputEventPanGesture:
		if get_viewport().gui_get_hovered_control() != null:
			return
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			zoom_by(1.0 + 0.2 * maxf(mb.factor, 1.0) if mb.factor > 0.0 else 1.2, mb.position)
			get_viewport().set_input_as_handled()
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			zoom_by(1.0 / (1.0 + 0.2 * maxf(mb.factor, 1.0)) if mb.factor > 0.0 else 1.0 / 1.2, mb.position)
			get_viewport().set_input_as_handled()
		elif mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				# Clicking the map takes keyboard focus away from UI buttons so arrows/WASD pan.
				get_viewport().gui_release_focus()
				_dragging = true
				_moved = false
				_press_pos = mb.position
				_velocity = Vector2.ZERO
				_anchor_active = false
				target_pos = position
			else:
				_dragging = false
				if not _moved:
					clicked.emit(mb.position)
			get_viewport().set_input_as_handled()
	elif event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if _dragging:
			if not _moved and mm.position.distance_to(_press_pos) > 4.0:
				_moved = true
			if _moved:
				target_pos -= mm.relative / zoom.x
				position = target_pos
				_velocity = _velocity.lerp(-mm.velocity, 0.5)
		else:
			hovered.emit(mm.position)
	elif event is InputEventMagnifyGesture:
		var g := event as InputEventMagnifyGesture
		zoom_by(g.factor, g.position)
	elif event is InputEventPanGesture:
		var pg := event as InputEventPanGesture
		pan_by_pixels(pg.delta * 12.0)
	elif event is InputEventKey and event.pressed:
		var k := event as InputEventKey
		var step := 90.0
		match k.keycode:
			KEY_LEFT, KEY_A:
				pan_by_pixels(Vector2(-step, 0))
			KEY_RIGHT, KEY_D:
				pan_by_pixels(Vector2(step, 0))
			KEY_UP, KEY_W:
				pan_by_pixels(Vector2(0, -step))
			KEY_DOWN, KEY_S:
				pan_by_pixels(Vector2(0, step))
			KEY_EQUAL, KEY_PLUS, KEY_KP_ADD:
				zoom_by(1.25)
			KEY_MINUS, KEY_KP_SUBTRACT:
				zoom_by(0.8)
