extends "res://entities/units/movement_behaviors/player_movement_behavior.gd"

# ============================================================
# LocalAI-AgentBridge v0.5.0
# 威胁分层 + 2D 空间威胁度热力场 (16x12 Influence Map, 20Hz) + 60Hz 微观反射闪避
# ============================================================

const GRID_W := 16
const GRID_H := 12
const GRID_SIZE := 192

var _smooth_dir := Vector2.ZERO
var _orbit_sign := 1.0
var _last_orbit_flip_ms := 0
var _last_telemetry_ms := 0
var _last_frame_ms := 0
var _last_grid_ms := 0
var _enemy_prev_pos := {}
var _enemy_vel_cache := {}

# 2D 空间威胁度热力场缓存（PoolRealArray 零 GC 开销）
var _grid_total := PoolRealArray()
var _grid_major := PoolRealArray()
var _grid_small := PoolRealArray()
var _grid_wall := PoolRealArray()
var _grid_zone_min := Vector2.ZERO
var _grid_zone_max := Vector2(2000.0, 1400.0)
var _grid_cell_w := 125.0
var _grid_cell_h := 116.667
var _wall_init := false

# 20Hz 宏观导航决策缓存
var _nav_target := Vector2.ZERO
var _nav_mode := "safe" # "safe" | "loot" | "heal" | "hold"
var _cur_cell_total := 0.0
var _cur_cell_major := 0.0

var _bridge = null
var _cached_scene = null
var _cached_spawner = null
var _cached_zone = null


func _init_grid_buffers() -> void:
	if _grid_total.size() != GRID_SIZE:
		_grid_total.resize(GRID_SIZE)
		_grid_major.resize(GRID_SIZE)
		_grid_small.resize(GRID_SIZE)
		_grid_wall.resize(GRID_SIZE)
		_wall_init = false
	if not _wall_init:
		for gy in range(GRID_H):
			for gx in range(GRID_W):
				var idx := gy * GRID_W + gx
				var edge_x: int = int(min(gx, GRID_W - 1 - gx))
				var edge_y: int = int(min(gy, GRID_H - 1 - gy))
				var pen := 0.0
				if edge_x == 0:
					pen += 2.8
				elif edge_x == 1:
					pen += 0.9
				if edge_y == 0:
					pen += 2.8
				elif edge_y == 1:
					pen += 0.9
				# 四个角落叠加额外惩罚，防止被逼死在墙角
				if edge_x == 0 and edge_y == 0:
					pen += 3.5
				_grid_wall[idx] = pen
		_wall_init = true


func _refresh_refs() -> void:
	if not is_inside_tree():
		return
	if _bridge == null or not is_instance_valid(_bridge):
		_bridge = get_tree().get_root().get_node_or_null("AgentBridge")
	if _cached_zone == null or not is_instance_valid(_cached_zone):
		_cached_zone = get_node_or_null("/root/ZoneService")

	var scene := get_tree().current_scene
	if scene != _cached_scene:
		_cached_scene = scene
		_cached_spawner = scene.get("_entity_spawner") if scene != null else null
		_smooth_dir = Vector2.ZERO
		_enemy_prev_pos.clear()
		_enemy_vel_cache.clear()
		_last_grid_ms = 0
		_nav_mode = "safe"


func _pos_to_gx(x: float) -> int:
	return int(clamp(floor((x - _grid_zone_min.x) / max(1.0, _grid_cell_w)), 0, GRID_W - 1))


func _pos_to_gy(y: float) -> int:
	return int(clamp(floor((y - _grid_zone_min.y) / max(1.0, _grid_cell_h)), 0, GRID_H - 1))


func _cell_center(gx: int, gy: int) -> Vector2:
	return Vector2(
		_grid_zone_min.x + (float(gx) + 0.5) * _grid_cell_w,
		_grid_zone_min.y + (float(gy) + 0.5) * _grid_cell_h
	)


func _stamp_threat(pos_w: Vector2, val: float, radius_cells: float, is_major: bool, is_small: bool) -> void:
	var fcx: float = (pos_w.x - _grid_zone_min.x) / max(1.0, _grid_cell_w) - 0.5
	var fcy: float = (pos_w.y - _grid_zone_min.y) / max(1.0, _grid_cell_h) - 0.5
	var r_int: int = int(ceil(radius_cells))
	var x0: int = int(max(0, int(floor(fcx)) - r_int))
	var x1: int = int(min(GRID_W - 1, int(ceil(fcx)) + r_int))
	var y0: int = int(max(0, int(floor(fcy)) - r_int))
	var y1: int = int(min(GRID_H - 1, int(ceil(fcy)) + r_int))
	var r_sq: float = max(0.25, radius_cells * radius_cells)

	for gy in range(y0, y1 + 1):
		var dy: float = float(gy) - fcy
		var dy2: float = dy * dy
		var row_off: int = gy * GRID_W
		for gx in range(x0, x1 + 1):
			var dx: float = float(gx) - fcx
			var d2: float = dx * dx + dy2
			if d2 >= r_sq:
				continue
			var falloff: float = 1.0 - sqrt(d2) / max(0.5, radius_cells)
			var add_v: float = val * falloff * falloff
			var idx: int = row_off + gx
			if is_small:
				_grid_small[idx] = _grid_small[idx] + add_v
			else:
				_grid_total[idx] = _grid_total[idx] + add_v
				if is_major:
					_grid_major[idx] = _grid_major[idx] + add_v


func _path_max_major(p_from: Vector2, p_to: Vector2) -> float:
	var worst := 0.0
	for i in range(1, 5):
		var frac: float = float(i) * 0.25
		var pt: Vector2 = p_from.linear_interpolate(p_to, frac)
		var idx: int = _pos_to_gy(pt.y) * GRID_W + _pos_to_gx(pt.x)
		var m: float = _grid_major[idx]
		if m > worst:
			worst = m
	return worst


func _rebuild_threat_grid_and_nav(pos: Vector2, hp_ratio: float, policy: Dictionary, enemies_arr: Array, proj_nodes: Array) -> void:
	_init_grid_buffers()

	# 读取竞技场尺寸
	if is_instance_valid(_cached_zone):
		var zmin = _cached_zone.get("current_zone_min_position")
		var zmax = _cached_zone.get("current_zone_max_position")
		if zmin is Vector2 and zmax is Vector2 and (zmax.x - zmin.x) > 200.0:
			_grid_zone_min = zmin
			_grid_zone_max = zmax
	_grid_cell_w = (_grid_zone_max.x - _grid_zone_min.x) / float(GRID_W)
	_grid_cell_h = (_grid_zone_max.y - _grid_zone_min.y) / float(GRID_H)

	var small_mob_ignore: float = clamp(float(policy.get("small_mob_ignore", 0.70)), 0.0, 1.0)
	var mat_major_limit: float = max(0.8, float(policy.get("mat_major_threat_limit", 4.5)))
	var stat_threat_limit: float = max(0.8, float(policy.get("stationary_threat_limit", 3.2)))
	var prefer_stationary: bool = bool(policy.get("prefer_stationary", false))
	var prefer_perimeter: bool = bool(policy.get("prefer_perimeter", false))
	var greed: float = clamp(float(policy.get("greed", 0.5)), 0.0, 1.0)
	var aggression: float = clamp(float(policy.get("aggression", 0.45)), 0.0, 1.0)

	# 1. 初始化网格（静态墙角惩罚）
	for i in range(GRID_SIZE):
		_grid_total[i] = _grid_wall[i]
		_grid_major[i] = 0.0
		_grid_small[i] = 0.0

	# 2. 按四级威胁分层写入敌怪威胁度（绝不用随波次膨胀的血量区分大小怪，严格按 Boss/精英/抗击退/移速分层！）
	# 弹幕(32) >= T0 Boss/精英/冲锋(24~28) > T1 重型大怪(13) >> T2 中怪(1.8 封顶) >> T3 杂兵小怪(0.4 极低封顶，几乎忽略!)
	var small_scale: float = max(0.08, 1.0 - small_mob_ignore * 0.88)
	var small_cell_cap: float = 12.0 if prefer_perimeter else max(0.25, 1.2 * small_scale)

	for e in enemies_arr:
		if not is_instance_valid(e):
			continue
		var epos: Vector2 = e.global_position
		var eid: int = e.get_instance_id()
		var e_vel: Vector2 = _enemy_vel_cache[eid] if _enemy_vel_cache.has(eid) else Vector2.ZERO
		var e_spd: float = e_vel.length()

		var is_boss_or_elite: bool = (e.get("is_boss") == true or e.get("is_elite") == true)
		var kb_res := 0.0
		var estats = e.get("stats")
		if estats != null:
			var kbr = estats.get("knockback_resistance")
			if kbr != null:
				kb_res = clamp(float(kbr), 0.0, 1.0)

		if is_boss_or_elite:
			# T0: Boss / 精英怪
			_stamp_threat(epos, 28.0, 2.9, true, false)
			if e_spd > 80.0:
				_stamp_threat(epos + e_vel * 0.22, 22.0, 2.3, true, false)
				_stamp_threat(epos + e_vel * 0.42, 16.0, 1.9, true, false)
		elif e_spd > 210.0 and kb_res >= 0.65:
			# T0: 高速高抗击退冲锋怪 (Slasher / Charger / Horned Charger)
			_stamp_threat(epos, 20.0, 2.3, true, false)
			_stamp_threat(epos + e_vel * 0.18, 18.0, 1.9, true, false)
			_stamp_threat(epos + e_vel * 0.36, 14.0, 1.6, true, false)
		elif kb_res >= 0.70:
			# T1: 重型高抗击退大怪 (Bruiser / Horned Bruiser / Spitter / Buffer 等)
			_stamp_threat(epos, 13.5, 2.1, true, false)
			if e_spd > 60.0:
				_stamp_threat(epos + e_vel * 0.25, 9.5, 1.6, true, false)
		elif kb_res >= 0.45:
			# T2: 普通中怪（和平主义者无法杀怪需真实避让，常规角色忽略）
			_stamp_threat(epos, 5.0 if prefer_perimeter else (1.8 * small_scale), 1.35 if prefer_perimeter else 1.05, false, true)
		else:
			# T3: 小型杂兵（和平主义者无法杀怪绝不可穿怪群，常规/炮台角色极低权重几乎忽略！）
			_stamp_threat(epos, 3.5 if prefer_perimeter else (0.45 * small_scale), 1.30 if prefer_perimeter else 0.85, false, true)

	# 3. 写入敌方弹幕（全图绝对最高优先级！三点射线投影：当前 + 0.18s + 0.38s，彻底封红弹道走廊）
	for p in proj_nodes:
		if not is_instance_valid(p):
			continue
		var ppos: Vector2 = p.global_position
		var pvel: Vector2 = p.get("velocity") if p.get("velocity") is Vector2 else Vector2.ZERO
		_stamp_threat(ppos, 26.0, 1.65, true, false)
		if pvel.length_squared() > 16.0:
			_stamp_threat(ppos + pvel * 0.18, 32.0, 1.75, true, false)
			_stamp_threat(ppos + pvel * 0.38, 24.0, 1.55, true, false)

	# 4. 写入即将刷新的红叉刷怪点（T0 预警）
	if is_instance_valid(_cached_spawner):
		var spawning = _cached_spawner.get("queue_to_spawn_enemies")
		if spawning is Array:
			for s in spawning:
				if typeof(s) == TYPE_ARRAY and s.size() >= 2 and s[1] is Vector2:
					_stamp_threat(s[1], 11.0, 1.4, true, false)

	# 5. 将封顶后的 T3 杂兵威胁合入 _grid_total
	for i in range(GRID_SIZE):
		var sm: float = min(_grid_small[i], small_cell_cap)
		_grid_total[i] = _grid_total[i] + sm

	var cur_gx: int = _pos_to_gx(pos.x)
	var cur_gy: int = _pos_to_gy(pos.y)
	var cur_idx: int = cur_gy * GRID_W + cur_gx
	_cur_cell_total = _grid_total[cur_idx]
	_cur_cell_major = _grid_major[cur_idx]

	# ================= 宏观决策：救命回血 > 安全区捡材料 > 安全站桩 > 走向最低威胁安全区 =================

	# A. 残血救命：寻找 T_major 足够低的回血果/宝箱
	if hp_ratio < 0.48 and is_instance_valid(_cached_scene):
		var consumables = _cached_scene.get("_consumables")
		if consumables is Array and not consumables.empty():
			var best_heal_pos := Vector2.ZERO
			var best_heal_score := -99999.0
			for c in consumables:
				if not is_instance_valid(c):
					continue
				var cpos: Vector2 = c.global_position
				var cdist: float = pos.distance_to(cpos)
				if cdist > 820.0:
					continue
				var cidx: int = _pos_to_gy(cpos.y) * GRID_W + _pos_to_gx(cpos.x)
				var cmaj: float = _grid_major[cidx]
				var pmaj: float = _path_max_major(pos, cpos)
				if cmaj < mat_major_limit * 1.45 and pmaj < mat_major_limit * 1.8:
					var hscore: float = 20.0 - cdist * 0.018 - cmaj * 2.2 - pmaj * 1.5
					if hscore > best_heal_score:
						best_heal_score = hscore
						best_heal_pos = cpos
			if best_heal_score > -90000.0:
				_nav_target = best_heal_pos
				_nav_mode = "heal"
				return

	# B. 安全捡材料与宝箱：只要材料附近无大怪/弹幕威胁（T_major < mat_major_limit）且路径安全，放心去捡！
	var player_safe_enough: bool = (_cur_cell_major < mat_major_limit * 1.15) and (hp_ratio >= 0.40)
	if player_safe_enough and is_instance_valid(_cached_scene):
		# 站桩印钞期（如主播 W5-14，greed <= 0.18）：只顺手捡较近的安全材料/宝箱，不长途奔袭丢印钞时间
		var max_loot_dist: float = 270.0 if (prefer_stationary and greed <= 0.18) else (240.0 if prefer_perimeter else 680.0)
		var best_loot_pos := Vector2.ZERO
		var best_loot_score := -99999.0

		# 宝箱/满血果子优先
		var cons = _cached_scene.get("_consumables")
		if cons is Array:
			for c in cons:
				if not is_instance_valid(c):
					continue
				var cpos: Vector2 = c.global_position
				var cdist: float = pos.distance_to(cpos)
				if cdist > max_loot_dist + 120.0:
					continue
				var cidx: int = _pos_to_gy(cpos.y) * GRID_W + _pos_to_gx(cpos.x)
				var cmaj: float = _grid_major[cidx]
				var pmaj: float = _path_max_major(pos, cpos)
				if cmaj < mat_major_limit and pmaj < mat_major_limit * 1.25:
					var lscore: float = 14.0 - cdist * 0.015 - cmaj * 2.0 - pmaj * 1.2
					if lscore > best_loot_score:
						best_loot_score = lscore
						best_loot_pos = cpos

		# 绿色材料（只看 T_major 大怪威胁，无视小怪！）
		if best_loot_score < -90000.0 and greed >= 0.05:
			var items_container = _cached_scene.get("_materials_container")
			if items_container == null:
				items_container = _cached_scene.get("_items_container")
			if items_container is Node:
				for m in items_container.get_children():
					if not is_instance_valid(m):
						continue
					var mpos: Vector2 = m.global_position
					var mdist: float = pos.distance_to(mpos)
					if mdist > max_loot_dist:
						continue
					var midx: int = _pos_to_gy(mpos.y) * GRID_W + _pos_to_gx(mpos.x)
					var mmaj: float = _grid_major[midx]
					if mmaj >= mat_major_limit:
						continue
					var pmaj: float = _path_max_major(pos, mpos)
					if pmaj >= mat_major_limit * 1.25:
						continue
					var lscore: float = 10.0 * max(0.35, greed) - mdist * 0.016 - mmaj * 1.8 - pmaj * 1.1
					if lscore > best_loot_score:
						best_loot_score = lscore
						best_loot_pos = mpos

		if best_loot_score > -90000.0:
			_nav_target = best_loot_pos
			_nav_mode = "loot"
			return

	# C. 站桩角色（主播 / 士兵 / 变色龙）：当前格威胁度低 -> 稳稳站桩印钞/输出！
	if prefer_stationary and _cur_cell_total < stat_threat_limit and _cur_cell_major < 1.8:
		_nav_target = pos
		_nav_mode = "hold"
		return

	# D. 走向威胁度最低的安全区域（全图网格打分 + 路径防穿 Boss）
	var arena_center: Vector2 = (_grid_zone_min + _grid_zone_max) * 0.5
	var half_size: Vector2 = (_grid_zone_max - _grid_zone_min) * 0.5
	var rx: float = max(220.0, half_size.x - 240.0)
	var ry: float = max(180.0, half_size.y - 220.0)
	var cur_rel: Vector2 = pos - arena_center
	var cur_norm: Vector2 = Vector2(cur_rel.x / rx, cur_rel.y / ry)
	var cur_orbit_dir: Vector2 = Vector2(-cur_norm.y, cur_norm.x)
	if cur_orbit_dir.length_squared() < 0.01:
		cur_orbit_dir = Vector2(1.0, 0.0)
	else:
		cur_orbit_dir = cur_orbit_dir.normalized()

	var best_cell_pos := arena_center
	var best_cell_score := -999999.0

	for gy in range(GRID_H):
		for gx in range(GRID_W):
			var idx: int = gy * GRID_W + gx
			var cpos: Vector2 = _cell_center(gx, gy)
			var dist: float = pos.distance_to(cpos)
			if dist < 40.0:
				continue
			if dist > 920.0 and not prefer_perimeter:
				continue
			var t_tot: float = _grid_total[idx]
			var t_maj: float = _grid_major[idx]
			var p_maj: float = _path_max_major(pos, cpos)

			# 核心得分：威胁度越低分越高，严禁穿越高大怪威胁区
			var sc: float = -t_tot * 2.5 - t_maj * 2.6 - p_maj * 2.2 - dist * 0.0085

			if prefer_perimeter:
				# 和平主义者：沿外围安全椭圆单向推进，绝不折返钻进身后怪潮
				var crel: Vector2 = cpos - arena_center
				var cnorm: Vector2 = Vector2(crel.x / rx, crel.y / ry)
				var clen: float = cnorm.length()
				var ring_err: float = abs(clen - 0.90)
				sc -= ring_err * 8.0
				var step_dir: Vector2 = (cpos - pos).normalized()
				var fwd: float = step_dir.dot(cur_orbit_dir)
				sc += fwd * 7.5
				if dist < 180.0 or dist > 620.0:
					sc -= 3.5
			else:
				# 炮台/常规流：适度偏好中场（距离场地中心不过远），便于炮台 360° 覆盖且不易被压死边角
				var center_dist: float = cpos.distance_to(arena_center)
				sc -= center_dist * 0.0035
				if aggression > 0.30 and dist > 560.0:
					sc -= 2.0

			if sc > best_cell_score:
				best_cell_score = sc
				best_cell_pos = cpos

	_nav_target = best_cell_pos
	_nav_mode = "safe"


func get_movement() -> Vector2:
	# 1. 优先响应人类手动操作（随时按 WASD / 手柄瞬间接管）
	var manual_dir: Vector2 = .get_movement()
	if manual_dir.length_squared() > 0.01:
		_smooth_dir = manual_dir
		return manual_dir

	_refresh_refs()
	if _bridge == null or not _bridge.combat_policy.get("autopilot_enabled", false):
		return Vector2.ZERO

	var player = _parent
	if player == null or not is_instance_valid(player):
		return Vector2.ZERO

	var now_ms := OS.get_ticks_msec()
	var frame_dt: float = clamp(float(now_ms - _last_frame_ms) / 1000.0, 0.008, 0.05) if _last_frame_ms > 0 else 0.016
	_last_frame_ms = now_ms
	if now_ms - _last_orbit_flip_ms > 4500:
		_last_orbit_flip_ms = now_ms
		_orbit_sign = -_orbit_sign

	var policy: Dictionary = _bridge.combat_policy
	var small_mob_ignore: float = clamp(float(policy.get("small_mob_ignore", 0.70)), 0.0, 1.0)
	var prefer_stationary: bool = bool(policy.get("prefer_stationary", false))
	var prefer_perimeter: bool = bool(policy.get("prefer_perimeter", false))

	var pos: Vector2 = player.global_position
	var hp_info := _get_hp_info(player)
	var hp_ratio: float = hp_info["ratio"]

	# 2. 收集本帧敌人列表并更新瞬时速度缓存（O(N)）
	var enemies_arr := []
	if is_instance_valid(_cached_spawner):
		var raw_e = _cached_spawner.get("enemies")
		if raw_e is Array:
			enemies_arr = raw_e

	var next_prev := {}
	var next_vel := {}
	for e in enemies_arr:
		if not is_instance_valid(e):
			continue
		var epos: Vector2 = e.global_position
		var eid: int = e.get_instance_id()
		var vel := Vector2.ZERO
		if _enemy_prev_pos.has(eid):
			var prev_p: Vector2 = _enemy_prev_pos[eid]
			vel = (epos - prev_p) / frame_dt
		next_prev[eid] = epos
		next_vel[eid] = vel
	_enemy_prev_pos = next_prev
	_enemy_vel_cache = next_vel

	var proj_nodes := _get_enemy_projectiles()

	# 3. 每 50ms (20Hz) 重建 2D 空间威胁度热力场并完成宏观安全区/安全材料决策
	if now_ms - _last_grid_ms >= 50 or _last_grid_ms == 0:
		_last_grid_ms = now_ms
		_rebuild_threat_grid_and_nav(pos, hp_ratio, policy, enemies_arr, proj_nodes)

	# 4. 每 200ms 刷新战斗遥测（包含当前格威胁度，供死亡反馈分析）
	if now_ms - _last_telemetry_ms >= 200:
		_last_telemetry_ms = now_ms
		_bridge.combat_telemetry = {
			"hp": hp_info["hp"],
			"max_hp": hp_info["max_hp"],
			"hp_ratio": stepify(hp_ratio, 0.01),
			"enemy_count": enemies_arr.size(),
			"projectile_count": proj_nodes.size(),
			"cur_threat_total": stepify(_cur_cell_total, 0.1),
			"cur_threat_major": stepify(_cur_cell_major, 0.1),
			"nav_mode": _nav_mode,
			"last_update_ms": now_ms
		}

	# 5. 60Hz 微观反射闪避层：
	#    面对弹幕雨（如 Colossus 50发环形弹幕）或贴身大怪时，启用「12 方向间隙射线寻路 (Gap-Finder)」
	#    彻底消除多颗反向弹幕向量相加相互抵消导致原地发呆吃满弹幕的致命缺陷！
	var arena_center: Vector2 = (_grid_zone_min + _grid_zone_max) * 0.5
	var near_projs := []
	var near_majors := []
	var near_pacifist_mobs := []
	var near_small_force := Vector2.ZERO

	for p in proj_nodes:
		if not is_instance_valid(p):
			continue
		var ppos: Vector2 = p.global_position
		var pvel: Vector2 = p.get("velocity") if p.get("velocity") is Vector2 else Vector2.ZERO
		if pos.distance_squared_to(ppos) < 340.0 * 340.0 or pos.distance_squared_to(ppos + pvel * 0.24) < 280.0 * 280.0:
			near_projs.append([ppos, pvel])

	for e in enemies_arr:
		if not is_instance_valid(e):
			continue
		var epos: Vector2 = e.global_position
		var diff: Vector2 = pos - epos
		var dist_sq: float = diff.length_squared()
		if dist_sq > 300.0 * 300.0:
			continue
		var is_boss_or_elite: bool = (e.get("is_boss") == true or e.get("is_elite") == true)
		var kb_res := 0.0
		var estats = e.get("stats")
		if estats != null:
			var kbr = estats.get("knockback_resistance")
			if kbr != null:
				kb_res = clamp(float(kbr), 0.0, 1.0)
		var eid: int = e.get_instance_id()
		var e_vel: Vector2 = _enemy_vel_cache[eid] if _enemy_vel_cache.has(eid) else Vector2.ZERO
		var e_spd: float = e_vel.length()

		if is_boss_or_elite or kb_res >= 0.70 or e_spd > 210.0:
			var trig: float = 270.0 if (is_boss_or_elite or e_spd > 210.0) else 205.0
			if dist_sq < trig * trig:
				near_majors.append([epos, e_vel, 1.35 if is_boss_or_elite else 1.0])
		elif prefer_perimeter:
			# 和平主义者无法杀怪：200px 内的所有小怪均为实体障碍，纳入 12 方向间隙寻路防撞怪群！
			if dist_sq < 200.0 * 200.0:
				near_pacifist_mobs.append([epos, e_vel])
		elif near_projs.empty():
			var col_r: float = 68.0 if small_mob_ignore < 0.5 else 52.0
			if dist_sq < col_r * col_r:
				var dist: float = max(14.0, sqrt(dist_sq))
				var t: float = (col_r - dist) / col_r
				near_small_force += (diff / dist) * (1.8 * (1.0 - small_mob_ignore * 0.65) * t * t)

	var micro_urgent: bool = (not near_projs.empty()) or (not near_majors.empty()) or (prefer_perimeter and not near_pacifist_mobs.empty())

	# 站桩保持（仅当无任何近身弹幕/大怪且当前热力格安全时）
	if prefer_stationary and _nav_mode == "hold" and not micro_urgent:
		_smooth_dir = Vector2.ZERO
		return Vector2.ZERO

	# 5A. 弹幕雨 / 近身大怪激活「12 方向安全间隙寻路 (Gap-Finder)」
	if micro_urgent:
		var nav_dir := Vector2.ZERO
		var to_nav_g: Vector2 = _nav_target - pos
		if to_nav_g.length_squared() > 324.0 and _nav_mode != "hold":
			nav_dir = to_nav_g.normalized()
		var best_dir := Vector2.ZERO
		var best_score := -999999.0
		var step1 := 55.0
		var step2 := 115.0

		for k in range(12):
			var ang: float = float(k) * 0.52359878 # 30 deg
			var dvec := Vector2(cos(ang), sin(ang))
			var c1: Vector2 = pos + dvec * step1
			var c2: Vector2 = pos + dvec * step2

			# 边界安全分（严禁钻进地图墙外或死角）
			var wall_pen := 0.0
			var m_x: float = min(c2.x - _grid_zone_min.x, _grid_zone_max.x - c2.x)
			var m_y: float = min(c2.y - _grid_zone_min.y, _grid_zone_max.y - c2.y)
			if m_x < 75.0:
				wall_pen += (75.0 - m_x) * 4.5
			if m_y < 75.0:
				wall_pen += (75.0 - m_y) * 4.5

			# 计算该方向对所有近身弹幕的最小安全净空（测试 t=0.08s, 0.20s, 0.32s）
			var min_proj_clr := 999.0
			var proj_danger := 0.0
			for pr in near_projs:
				var pp: Vector2 = pr[0]
				var pv: Vector2 = pr[1]
				var p1: Vector2 = pp + pv * 0.12
				var p2: Vector2 = pp + pv * 0.26
				var clr: float = min(c1.distance_to(p1), c2.distance_to(p2))
				var clr0: float = c1.distance_to(pp)
				if clr0 < clr:
					clr = clr0
				if clr < min_proj_clr:
					min_proj_clr = clr
				if clr < 95.0:
					var pen: float = (95.0 - clr) / 95.0
					proj_danger += 180.0 * pen * pen

			# 计算该方向对近身 T0/T1 大怪的最小安全净空
			var min_maj_clr := 999.0
			var maj_danger := 0.0
			for mj in near_majors:
				var ep: Vector2 = mj[0]
				var ev: Vector2 = mj[1]
				var mult: float = mj[2]
				var e1: Vector2 = ep + ev * 0.14
				var e2: Vector2 = ep + ev * 0.30
				var clr: float = min(c1.distance_to(e1), c2.distance_to(e2))
				if clr < min_maj_clr:
					min_maj_clr = clr
				if clr < 165.0:
					var pen: float = (165.0 - clr) / 165.0
					maj_danger += 110.0 * mult * pen * pen

			# 和平主义者专属：计算该方向对 200px 内小怪群的真实防撞净空（绝不穿怪墙！）
			var mob_danger := 0.0
			var min_mob_clr := 999.0
			if prefer_perimeter and not near_pacifist_mobs.empty():
				for sm in near_pacifist_mobs:
					var sp: Vector2 = sm[0]
					var sv: Vector2 = sm[1]
					var s1: Vector2 = sp + sv * 0.14
					var s2: Vector2 = sp + sv * 0.28
					var sclr: float = min(c1.distance_to(s1), c2.distance_to(s2))
					var sclr0: float = c1.distance_to(sp)
					if sclr0 < sclr:
						sclr = sclr0
					if sclr < min_mob_clr:
						min_mob_clr = sclr
					if sclr < 115.0:
						var pen: float = (115.0 - sclr) / 115.0
						mob_danger += 62.0 * pen * pen

			# 结合落点热力场威胁 + 宏观安全区引导 + 方向连贯性防抖动
			# 注意：仅和平主义者(prefer_perimeter)无法杀怪，需兼顾 _grid_total 与小怪实体净空，避免躲冲锋怪一头扎进 50 只小怪墙！
			var cidx: int = _pos_to_gy(c2.y) * GRID_W + _pos_to_gx(c2.x)
			var grid_maj: float = _grid_major[cidx]
			var grid_pen: float = (grid_maj * 2.2 + _grid_total[cidx] * 2.4) if prefer_perimeter else (grid_maj * 2.2)
			var mob_clr_bonus: float = (min(min_mob_clr, 180.0) * 0.65) if prefer_perimeter else 0.0
			var score: float = min(min_proj_clr, 220.0) * 1.45 + min(min_maj_clr, 220.0) * 0.85 + mob_clr_bonus - proj_danger - maj_danger - mob_danger - grid_pen - wall_pen
			if nav_dir.length_squared() > 0.1:
				score += dvec.dot(nav_dir) * (24.0 if prefer_perimeter else (14.0 if near_projs.empty() else 7.0))
			if _smooth_dir.length_squared() > 0.1:
				score += dvec.dot(_smooth_dir.normalized()) * 16.0
			score += dvec.dot((arena_center - pos).normalized()) * 5.0

			if score > best_score:
				best_score = score
				best_dir = dvec

		_smooth_dir = _smooth_dir.linear_interpolate(best_dir, 0.42)
		return _smooth_dir.normalized() if _smooth_dir.length() > 0.12 else best_dir

	# 6. 无近身弹幕/大怪威胁：纯宏观热力场安全导航 / 安全捡材料 + 轻微防贴墙
	var force := near_small_force
	var to_nav: Vector2 = _nav_target - pos
	var nav_dist: float = to_nav.length()
	if nav_dist > 18.0 and _nav_mode != "hold":
		var nav_w := 5.2 if _nav_mode == "heal" else (4.4 if _nav_mode == "loot" else 4.2)
		force += to_nav.normalized() * nav_w

	# 贴墙保护（防止微观反射把角色挤出地图边界）
	var wall_m := 120.0
	var dx_l := pos.x - _grid_zone_min.x
	var dx_r := _grid_zone_max.x - pos.x
	var dy_t := pos.y - _grid_zone_min.y
	var dy_b := _grid_zone_max.y - pos.y
	if dx_l < wall_m:
		var t := (wall_m - max(0.0, dx_l)) / wall_m
		force.x += 12.0 * t * t
	if dx_r < wall_m:
		var t := (wall_m - max(0.0, dx_r)) / wall_m
		force.x -= 12.0 * t * t
	if dy_t < wall_m:
		var t := (wall_m - max(0.0, dy_t)) / wall_m
		force.y += 12.0 * t * t
	if dy_b < wall_m:
		var t := (wall_m - max(0.0, dy_b)) / wall_m
		force.y -= 12.0 * t * t

	var target_dir := force.normalized() if force.length_squared() > 0.04 else Vector2.ZERO
	_smooth_dir = _smooth_dir.linear_interpolate(target_dir, 0.30)
	return _smooth_dir.normalized() if _smooth_dir.length() > 0.12 else Vector2.ZERO


func _get_hp_info(player) -> Dictionary:
	var cur_stats = player.get("current_stats")
	var max_stats = player.get("max_stats")
	var cur_hp = null
	var max_hp = null
	if cur_stats != null:
		cur_hp = cur_stats.get("health")
	if cur_hp == null:
		cur_hp = player.get("current_health")
	if cur_hp == null:
		cur_hp = player.get("current_hp")
	if max_stats != null:
		max_hp = max_stats.get("health")
	if max_hp == null or float(max_hp) <= 0.0:
		var run_data = get_node_or_null("/root/RunData")
		if run_data != null and run_data.has_method("get_player_max_health"):
			max_hp = run_data.get_player_max_health(0)
	if cur_hp == null:
		return {"hp": 0, "max_hp": 0, "ratio": 1.0}
	if max_hp == null or float(max_hp) <= 0.0:
		max_hp = max(1, int(cur_hp))
	return {
		"hp": int(cur_hp),
		"max_hp": int(max_hp),
		"ratio": clamp(float(cur_hp) / float(max_hp), 0.0, 1.0)
	}


func _get_enemy_projectiles() -> Array:
	var node = null
	if is_instance_valid(_cached_scene):
		node = _cached_scene.get("_enemy_projectiles")
	if node == null and is_instance_valid(_cached_spawner):
		node = _cached_spawner.get("enemy_projectiles")
	if node == null:
		return []
	if node is Node:
		return node.get_children()
	if node is Array:
		return node
	return []
