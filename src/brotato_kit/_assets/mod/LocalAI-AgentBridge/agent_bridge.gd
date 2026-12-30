extends Node

const LOG_NAME := "LocalAI-AgentBridge:TCP"
const MOD_VERSION := "0.5.7"
const STEAM_DLCS := {"abyssal_terrors": 2868390, "primal_dread": 4498220}
const ZONE_DLCS := {"zone_2": "abyssal_terrors", "zone_3": "primal_dread"}
const PROTOCOL_VERSION := 1
const HOST := "127.0.0.1"
const DEFAULT_PORT := 18888
const MAX_CLIENTS := 4
const MAX_LINE_BYTES := 1048576
const AUTH_TIMEOUT_MS := 3000
const SEQ_CACHE_LIMIT := 64

var server := TCP_Server.new()
var listen_port := DEFAULT_PORT
var auth_token := ""
var clients := []
var _last_unpause_check_ms := 0
var _last_phase_check_ms := 0
var _bg_settings_applied := false
var _disable_focus_pause_enabled := true
var _mute_audio_requested := false
var _last_broadcast_phase := ""
var _game_version := "unknown"

# Lease & client_id-scoped idempotency state (Protocol v1)
var _lease := {} # {lease, client_id, expires_at_ms, peer}
var _seq_cache := {} # client_id -> {order: Array, responses: Dictionary, max_seq: int}

# 由快脑每 200ms 刷新一次的轻量战斗遥测
var combat_telemetry := {
	"hp": 0,
	"max_hp": 0,
	"hp_ratio": 1.0,
	"enemy_count": 0,
	"projectile_count": 0,
	"last_update_ms": 0
}

# 慢脑可实时动态调整的快脑策略参数（v0.5.5 支持 2D 威胁度热力场按角色微调）
var combat_policy := {
	"autopilot_enabled": true,
	"aggression": 0.45,
	"greed": 0.60,
	"tree_priority": 0.40,
	"kite_radius": 260.0,
	"prefer_stationary": false,
	"small_mob_ignore": 0.70,
	"mat_major_threat_limit": 4.5,
	"stationary_threat_limit": 3.2,
	"prefer_perimeter": false
}

const KEY_STATS := [
	"stat_max_hp", "stat_hp_regeneration", "stat_lifesteal",
	"stat_percent_damage", "stat_melee_damage", "stat_ranged_damage",
	"stat_elemental_damage", "stat_attack_speed", "stat_crit_chance",
	"stat_engineering", "stat_range", "stat_armor", "stat_dodge",
	"stat_speed", "stat_luck", "stat_harvesting"
]


func _detect_game_version() -> String:
	if ProjectSettings.has_setting("application/config/version"):
		var version := str(ProjectSettings.get_setting("application/config/version"))
		if version != "" and version != "unknown":
			return version
	# Steam 1.2.0.8 reports the version in the startup banner only.
	var log_file := File.new()
	if log_file.open("user://logs/godot.log", File.READ) == OK:
		for _i in range(16):
			if log_file.eof_reached():
				break
			var line := log_file.get_line()
			if line.begins_with("Brotato v"):
				log_file.close()
				return line.trim_prefix("Brotato v").strip_edges()
		log_file.close()
	return "unknown"


func _ready() -> void:
	pause_mode = Node.PAUSE_MODE_PROCESS
	_game_version = _detect_game_version()
	_load_mod_runtime_config()
	# Remove stale discovery file from previous sessions
	var d := Directory.new()
	if d.file_exists("user://agent_bridge.json"):
		d.remove("user://agent_bridge.json")
	var crypto := Crypto.new()
	auth_token = crypto.generate_random_bytes(32).hex_encode()
	var err := server.listen(listen_port, HOST)
	if err == OK:
		ModLoaderLog.info("AgentBridge v%s TCP server listening on %s:%d" % [MOD_VERSION, HOST, listen_port], LOG_NAME)
		_write_discovery_file("")
	else:
		ModLoaderLog.error("Failed to listen on port %d (err=%d)" % [listen_port, err], LOG_NAME)
		_write_discovery_file("listen_failed_err_%d" % err)
	_disable_focus_loss_pause()


func _load_mod_runtime_config() -> void:
	var cfg_path := "user://mod_configs/LocalAI-AgentBridge.json"
	var f := File.new()
	if not f.file_exists(cfg_path):
		return
	if f.open(cfg_path, File.READ) != OK:
		return
	var parsed := JSON.parse(f.get_as_text())
	f.close()
	if parsed.error == OK and typeof(parsed.result) == TYPE_DICTIONARY:
		var cfg: Dictionary = parsed.result
		if cfg.has("port"):
			listen_port = int(clamp(int(cfg["port"]), 1024, 65535))
		if cfg.has("mute_audio"):
			_mute_audio_requested = bool(cfg["mute_audio"])
		if cfg.has("disable_pause_on_focus_lost"):
			_disable_focus_pause_enabled = bool(cfg["disable_pause_on_focus_lost"])


func _write_discovery_file(error_msg: String) -> void:
	var info := {
		"port": listen_port,
		"token": auth_token,
		"protocol": PROTOCOL_VERSION,
		"mod_version": MOD_VERSION,
		"game_version": _game_version,
		"pid": OS.get_process_id(),
		"started_at": OS.get_unix_time()
	}
	if error_msg != "":
		info["error"] = error_msg
	var f := File.new()
	if f.open("user://agent_bridge.json", File.WRITE) == OK:
		f.store_string(JSON.print(info))
		f.close()


func _disable_focus_loss_pause() -> void:
	var pd = get_node_or_null("/root/ProgressData")
	if pd == null:
		return
	var settings = pd.get("settings")
	if typeof(settings) == TYPE_DICTIONARY:
		if _disable_focus_pause_enabled and (settings.get("pause_on_focus_lost", false) != false or int(settings.get("on_lost_focus", 0)) != 0):
			settings["pause_on_focus_lost"] = false
			settings["on_lost_focus"] = 0
			_bg_settings_applied = true
			ModLoaderLog.info("Disabled pause_on_focus_lost/on_lost_focus for background autopilot", LOG_NAME)
		if _mute_audio_requested and settings.has("volume") and typeof(settings["volume"]) == TYPE_DICTIONARY:
			settings["volume"]["master"] = 0
			settings["volume"]["music"] = 0
			settings["volume"]["sound"] = 0
			settings["volume"]["ambient"] = 0


func _auto_unpause_if_needed() -> void:
	if not bool(combat_policy.get("autopilot_enabled", false)):
		return
	var now_ms := OS.get_ticks_msec()
	if now_ms - _last_unpause_check_ms < 500:
		return
	_last_unpause_check_ms = now_ms
	if not _bg_settings_applied:
		_disable_focus_loss_pause()
	var scene := get_tree().current_scene
	if scene == null:
		return
	var ui := scene.get_node_or_null("UI")
	if ui == null:
		return
	var retry := ui.get_node_or_null("RetryWave")
	if retry != null and retry is CanvasItem and retry.visible:
		return
	var pm := ui.get_node_or_null("PauseMenu")
	if pm != null and pm is CanvasItem and pm.visible:
		if pm.has_method("unpause"):
			pm.call("unpause")
		else:
			pm.visible = false
			get_tree().paused = false
		ModLoaderLog.info("Auto-unpaused PauseMenu while autopilot is active", LOG_NAME)


func _notification(what: int) -> void:
	if what == NOTIFICATION_EXIT_TREE:
		for item in clients:
			item["peer"].disconnect_from_host()
		clients.clear()
		server.stop()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.scancode == KEY_F8:
		combat_policy["autopilot_enabled"] = not combat_policy["autopilot_enabled"]
		ModLoaderLog.info("Autopilot toggled via F8 -> " + str(combat_policy["autopilot_enabled"]), LOG_NAME)


func _broadcast_event(event_name: String, data: Dictionary) -> void:
	var payload := {"v": PROTOCOL_VERSION, "event": event_name, "data": data}
	for item in clients:
		if bool(item.get("authed", false)):
			_send_json(item["peer"], payload)


func _check_phase_events() -> void:
	var now_ms := OS.get_ticks_msec()
	if now_ms - _last_phase_check_ms < 200:
		return
	_last_phase_check_ms = now_ms
	var cur_phase := str(_detect_phase().get("phase", ""))
	if cur_phase == "" or cur_phase == _last_broadcast_phase:
		return
	_last_broadcast_phase = cur_phase
	if cur_phase == "combat":
		_broadcast_event("wave_start", {"phase": cur_phase})
	elif cur_phase == "shop":
		_broadcast_event("shop_enter", {"phase": cur_phase})
	elif cur_phase == "item_box":
		_broadcast_event("item_box", {"phase": cur_phase})
	elif cur_phase == "upgrade":
		_broadcast_event("upgrade", {"phase": cur_phase})
	elif cur_phase == "game_over":
		_broadcast_event("run_end", {"phase": cur_phase})


func _process(_delta: float) -> void:
	var now_ms := OS.get_ticks_msec()
	while server.is_connection_available():
		var peer := server.take_connection()
		if peer != null:
			peer.set_no_delay(true)
			if clients.size() >= MAX_CLIENTS:
				_send_json(peer, _v1_err("", "E_BUSY", "Max 4 concurrent connections reached", "Close unused clients"))
				peer.disconnect_from_host()
				continue
			clients.append({"peer": peer, "buf": "", "authed": false, "client_id": "", "connected_ms": now_ms})

	var alive := []
	for item in clients:
		var peer: StreamPeerTCP = item["peer"]
		var status := peer.get_status()
		if status == StreamPeerTCP.STATUS_ERROR or status == StreamPeerTCP.STATUS_NONE:
			_release_lease_for_peer(peer)
			continue
		if not bool(item["authed"]) and (now_ms - int(item["connected_ms"])) > AUTH_TIMEOUT_MS:
			peer.disconnect_from_host()
			continue

		if status == StreamPeerTCP.STATUS_CONNECTED:
			var avail := peer.get_available_bytes()
			if avail > 0:
				item["buf"] += peer.get_utf8_string(avail)
				if item["buf"].to_utf8().size() > MAX_LINE_BYTES and not ("\n" in item["buf"]):
					_send_json(peer, _v1_err("", "E_TOO_LARGE", "Frame exceeds 1 MB", "Reduce payload"))
					peer.disconnect_from_host()
					_release_lease_for_peer(peer)
					continue
				while "\n" in item["buf"]:
					var idx: int = item["buf"].find("\n")
					var line: String = item["buf"].substr(0, idx).strip_edges()
					item["buf"] = item["buf"].substr(idx + 1)
					if line.to_utf8().size() > MAX_LINE_BYTES:
						_send_json(peer, _v1_err("", "E_TOO_LARGE", "Frame exceeds 1 MB", "Reduce payload"))
						peer.disconnect_from_host()
						_release_lease_for_peer(peer)
						break
					if line != "":
						var resp := _handle_v1_or_legacy(item, line)
						_send_json(peer, resp)

		if peer.get_status() == StreamPeerTCP.STATUS_CONNECTED:
			alive.append(item)
		else:
			_release_lease_for_peer(peer)

	clients = alive
	_check_phase_events()
	_auto_unpause_if_needed()


func _send_json(peer: StreamPeerTCP, payload: Dictionary) -> void:
	if peer != null and peer.get_status() == StreamPeerTCP.STATUS_CONNECTED:
		peer.put_data((JSON.print(payload) + "\n").to_utf8())


func _v1_ok(req_id: String, data: Dictionary) -> Dictionary:
	return {"v": PROTOCOL_VERSION, "id": req_id, "ok": true, "data": data}


func _v1_err(req_id: String, code: String, message: String, hint: String = "", details = null) -> Dictionary:
	var err := {"code": code, "message": message, "hint": hint}
	if details != null:
		err["details"] = details
	return {"v": PROTOCOL_VERSION, "id": req_id, "ok": false, "error": err}


func _release_lease_for_peer(peer: StreamPeerTCP) -> void:
	if not _lease.empty() and _lease.get("peer") == peer:
		_lease.clear()


func _active_lease() -> Dictionary:
	if _lease.empty():
		return {}
	if OS.get_ticks_msec() >= int(_lease.get("expires_at_ms", 0)):
		_lease.clear()
		return {}
	return _lease


func _hash_id_list(arr) -> String:
	if typeof(arr) != TYPE_ARRAY:
		return ""
	var ids := []
	for entry in arr:
		if entry != null and _has_property(entry, "my_id"):
			ids.append(str(entry.get("my_id")))
	ids.sort()
	return PoolStringArray(ids).join("\n").sha256_text().left(16)


func _installed_dlcs() -> Array:
	# ZoneService lists the DLC maps even on a base-game-only account.
	var installed := []
	if Engine.has_singleton("Steam"):
		var api = Engine.get_singleton("Steam")
		if api.has_method("isDLCInstalled"):
			for key in STEAM_DLCS:
				if api.call("isDLCInstalled", STEAM_DLCS[key]):
					installed.append(key)
	return installed


func _collect_env_capabilities() -> Dictionary:
	var max_w := 6
	var rd = get_node_or_null("/root/RunData")
	if rd != null and _has_property(rd, "max_weapons"):
		max_w = int(rd.get("max_weapons"))
	var loaded_mods := []
	var loader = get_node_or_null("/root/ModLoader")
	var md = ModLoaderMod.get_mod_data_all()
	for k in md.keys():
		# The Steam loader keeps metadata for disabled mods. Only enabled mains become children.
		if not ModLoaderMod.is_mod_loaded(k) or (loader != null and not loader.has_node(str(k))):
			continue
		var mver := "unknown"
		var mobj = md[k]
		if mobj != null and _has_property(mobj, "manifest") and mobj.get("manifest") != null:
			var man = mobj.get("manifest")
			if _has_property(man, "version_number"):
				mver = str(man.get("version_number"))
		loaded_mods.append({"id": str(k), "version": mver})
	var items_h := ""
	var chars_h := ""
	var isrv = get_node_or_null("/root/ItemService")
	if isrv != null:
		if _has_property(isrv, "items"):
			items_h = _hash_id_list(isrv.get("items"))
		if _has_property(isrv, "characters"):
			chars_h = _hash_id_list(isrv.get("characters"))
	return {
		"max_weapons": max_w,
		"dlc_ids": _installed_dlcs(),
		"loaded_mods": loaded_mods,
		"items_hash": items_h,
		"characters_hash": chars_h
	}


func _handle_legacy_command(cmd: Dictionary) -> Dictionary:
	var action: String = str(cmd.get("action", ""))
	match action:
		"ping":
			return {"ok": true, "version": MOD_VERSION, "phase": _detect_phase()["phase"]}
		"unpause":
			_auto_unpause_if_needed()
			get_tree().paused = false
			return {"ok": true, "paused": get_tree().paused}
		"get_state":
			return _collect_game_state()
		"get_d5_progress":
			return _get_d5_progress(str(cmd.get("zone_id", "")), str(cmd.get("character_id", "")), bool(cmd.get("include_weapons", false)))
		"start_new_run":
			return _start_new_run(str(cmd.get("character_id", "")), str(cmd.get("weapon_id", "")), int(cmd.get("danger", 5)), str(cmd.get("zone_id", "")))
		"return_to_menu":
			return _return_to_menu()
		"inspect_scene":
			return _inspect_current_scene(int(cmd.get("max_depth", 4)))
		"inspect_singletons":
			return _inspect_singletons()
		"toggle_autopilot":
			combat_policy["autopilot_enabled"] = bool(cmd.get("enabled", true))
			return {"ok": true, "autopilot_enabled": combat_policy["autopilot_enabled"]}
		"set_combat_policy":
			var new_policy = cmd.get("policy", {})
			if typeof(new_policy) == TYPE_DICTIONARY:
				for k in new_policy.keys():
					if combat_policy.has(k):
						combat_policy[k] = new_policy[k]
			return {"ok": true, "policy": combat_policy.duplicate()}
		"shop_buy":
			return _act_shop_buy(int(cmd.get("slot", 0)))
		"shop_lock":
			return _act_shop_lock(int(cmd.get("slot", 0)))
		"shop_reroll":
			return _act_shop_reroll()
		"shop_combine_weapon":
			return _act_shop_weapon_op(int(cmd.get("weapon_index", 0)), "combine")
		"shop_recycle_weapon":
			return _act_shop_weapon_op(int(cmd.get("weapon_index", 0)), "recycle")
		"shop_next_wave":
			return _act_shop_next_wave()
		"choose_upgrade":
			return _act_choose_upgrade(int(cmd.get("index", 0)))
		"upgrade_reroll":
			return _act_upgrade_reroll()
		"item_box_take":
			return _act_item_box("take")
		"item_box_recycle":
			return _act_item_box("recycle")
		_:
			return {"ok": false, "error": "unknown_action", "action": action}


func _handle_v1_or_legacy(client_item: Dictionary, raw: String) -> Dictionary:
	var parsed := JSON.parse(raw)
	if parsed.error != OK or typeof(parsed.result) != TYPE_DICTIONARY:
		return _v1_err("", "E_BAD_REQUEST", "Invalid JSON", "Send UTF-8 NDJSON")
	var req: Dictionary = parsed.result
	var req_id := str(req.get("id", "")).left(64)
	var cmd := str(req.get("cmd", ""))
	var args = req.get("args", {})
	if typeof(args) != TYPE_DICTIONARY:
		args = {}

	# Auth MUST happen BEFORE both v1 and legacy commands (blocks unauthenticated bypass!)
	if not bool(client_item["authed"]):
		if cmd != "auth":
			return _v1_err(req_id, "E_AUTH", "First message must be auth", "Send auth with token from user://agent_bridge.json")
		if str(args.get("token", "")) != auth_token:
			return _v1_err(req_id, "E_AUTH", "Invalid auth token", "Read token from user://agent_bridge.json")
		var proto = args.get("protocol", {})
		var pmin := int(proto.get("min", 1)) if typeof(proto) == TYPE_DICTIONARY else 1
		var pmax := int(proto.get("max", 1)) if typeof(proto) == TYPE_DICTIONARY else 1
		if PROTOCOL_VERSION < pmin or PROTOCOL_VERSION > pmax:
			return _v1_err(req_id, "E_PROTOCOL_VERSION", "Incompatible protocol version", "Run brotato-kit deploy-mod")
		client_item["authed"] = true
		client_item["client_id"] = str(args.get("client_id", "unknown"))
		return _v1_ok(req_id, {
			"protocol": PROTOCOL_VERSION,
			"mod_version": MOD_VERSION,
			"game_version": _game_version,
			"env_capabilities": _collect_env_capabilities()
		})

	# Authenticated legacy path: read-only always allowed; mutating requires valid lease (never bypasses runner)
	if not req.has("v") and req.has("action"):
		var lact := str(req.get("action", ""))
		var legacy_readonly := ["ping", "get_state", "get_d5_progress", "inspect_scene", "inspect_singletons"]
		if not (lact in legacy_readonly):
			var cur_l := _active_lease()
			if cur_l.empty():
				return _v1_err(req_id, "E_LEASE_REQUIRED", "Control lease required for legacy write action", "Call acquire_control")
			if str(cur_l.get("client_id", "")) != str(client_item["client_id"]):
				var rem_l := int(max(0, int(cur_l["expires_at_ms"]) - OS.get_ticks_msec()))
				return _v1_err(req_id, "E_LEASE_HELD", "Control lease held by another client", "Retry later", {"holder": cur_l["client_id"], "expires_in_ms": rem_l})
		return _handle_legacy_command(req)

	var cid := str(client_item["client_id"])
	var peer: StreamPeerTCP = client_item["peer"]

	# Read-only commands
	if cmd == "ping":
		return _v1_ok(req_id, {
			"protocol": PROTOCOL_VERSION,
			"mod_version": MOD_VERSION,
			"phase": _detect_phase()["phase"],
			"env_capabilities": _collect_env_capabilities()
		})
	if cmd == "get_state":
		var st := _collect_game_state()
		st["env_capabilities"] = _collect_env_capabilities()
		return _v1_ok(req_id, st)
	if cmd == "get_d5_progress":
		return _v1_ok(req_id, _get_d5_progress(str(args.get("zone_id", "")), str(args.get("character_id", "")), bool(args.get("include_weapons", false))))
	if cmd == "inspect_game":
		var target := str(args.get("target", "scene"))
		if target == "singletons":
			return _v1_ok(req_id, _inspect_singletons())
		return _v1_ok(req_id, _inspect_current_scene(int(clamp(int(args.get("max_depth", 3)), 1, 6))))

	# Lease commands
	if cmd == "acquire_control":
		var ttl_ms := int(clamp(int(args.get("ttl_ms", 10000)), 1000, 30000))
		var cur := _active_lease()
		if not cur.empty() and str(cur.get("client_id", "")) != cid:
			var rem := int(max(0, int(cur["expires_at_ms"]) - OS.get_ticks_msec()))
			return _v1_err(req_id, "E_LEASE_HELD", "Control lease held by another client", "Retry later", {"holder": cur["client_id"], "expires_in_ms": rem})
		var lid := Crypto.new().generate_random_bytes(12).hex_encode()
		var expires_at_ms := OS.get_ticks_msec() + ttl_ms
		_lease = {"lease": lid, "client_id": cid, "expires_at_ms": expires_at_ms, "peer": peer}
		return _v1_ok(req_id, {"lease": lid, "expires_at_ms": expires_at_ms})
	if cmd == "renew_control":
		var cur := _active_lease()
		if cur.empty() or str(cur.get("lease", "")) != str(req.get("lease", "")):
			return _v1_err(req_id, "E_LEASE_REQUIRED", "Valid lease required", "Call acquire_control")
		var ttl_ms := int(clamp(int(args.get("ttl_ms", 10000)), 1000, 30000))
		cur["expires_at_ms"] = OS.get_ticks_msec() + ttl_ms
		return _v1_ok(req_id, {"lease": cur["lease"], "expires_at_ms": cur["expires_at_ms"]})
	if cmd == "release_control":
		var cur := _active_lease()
		if not cur.empty() and str(cur.get("lease", "")) == str(req.get("lease", "")):
			_lease.clear()
		return _v1_ok(req_id, {"released": true})

	# Mutating commands require active lease + client_id-scoped monotonic seq
	var active := _active_lease()
	if active.empty():
		return _v1_err(req_id, "E_LEASE_REQUIRED", "Control lease required for write command", "Call acquire_control")
	if str(active.get("lease", "")) != str(req.get("lease", "")):
		var rem := int(max(0, int(active["expires_at_ms"]) - OS.get_ticks_msec()))
		return _v1_err(req_id, "E_LEASE_HELD", "Control lease held by another client", "Retry later", {"holder": active["client_id"], "expires_in_ms": rem})
	active["expires_at_ms"] = OS.get_ticks_msec() + 10000

	if not req.has("seq"):
		return _v1_err(req_id, "E_BAD_REQUEST", "Write command requires integer seq", "Pass monotonic seq")
	var seq := int(req["seq"])
	if not _seq_cache.has(cid):
		_seq_cache[cid] = {"order": [], "responses": {}, "max_seq": 0}
	var ccache: Dictionary = _seq_cache[cid]
	if ccache["responses"].has(seq):
		var cached: Dictionary = ccache["responses"][seq].duplicate(true)
		cached["id"] = req_id
		return cached
	if seq <= int(ccache["max_seq"]):
		return _v1_err(req_id, "E_SEQ_STALE", "Sequence number older than cache window", "Increment seq monotonically")

	var wres := _dispatch_write_v1(req_id, cmd, args)
	ccache["max_seq"] = seq
	ccache["responses"][seq] = wres.duplicate(true)
	ccache["order"].append(seq)
	while ccache["order"].size() > SEQ_CACHE_LIMIT:
		var old_seq = ccache["order"].pop_front()
		ccache["responses"].erase(old_seq)
	return wres


func _dispatch_write_v1(req_id: String, cmd: String, args: Dictionary) -> Dictionary:
	match cmd:
		"set_threat_config":
			for k in args.keys():
				if combat_policy.has(k):
					combat_policy[k] = args[k]
			return _v1_ok(req_id, {"policy": combat_policy.duplicate()})
		"run_control":
			var act := str(args.get("action", ""))
			if act == "start":
				return _v1_ok(req_id, _start_new_run(str(args.get("character_id", "")), str(args.get("weapon_id", "")), int(args.get("danger", 5)), str(args.get("zone_id", ""))))
			if act == "menu":
				return _v1_ok(req_id, _return_to_menu())
			if act == "autopilot_on":
				combat_policy["autopilot_enabled"] = true
				return _v1_ok(req_id, {"autopilot_enabled": true})
			if act == "autopilot_off":
				combat_policy["autopilot_enabled"] = false
				return _v1_ok(req_id, {"autopilot_enabled": false})
			return _v1_err(req_id, "E_BAD_REQUEST", "Invalid run_control action: " + act, "Use start|menu|autopilot_on|autopilot_off")
		"shop_action":
			var act := str(args.get("action", ""))
			var out := {}
			if act == "buy":
				out = _act_shop_buy(int(args.get("slot", 0)))
			elif act == "lock" or act == "unlock":
				out = _act_shop_lock(int(args.get("slot", 0)))
			elif act == "reroll":
				out = _act_shop_reroll()
			elif act == "combine":
				out = _act_shop_weapon_op(int(args.get("weapon_index", 0)), "combine")
			elif act == "recycle":
				out = _act_shop_weapon_op(int(args.get("weapon_index", 0)), "recycle")
			elif act == "next_wave":
				out = _act_shop_next_wave()
			else:
				return _v1_err(req_id, "E_BAD_REQUEST", "Invalid shop_action: " + act, "Use buy|lock|unlock|reroll|combine|recycle|next_wave")
			if not bool(out.get("ok", false)):
				return _v1_err(req_id, "E_INVALID_STATE", str(out.get("reason", out.get("error", "shop_action_failed"))), "Verify phase=shop and slot/gold")
			return _v1_ok(req_id, out)
		"decide_wave_reward":
			var act := str(args.get("action", ""))
			var out := {}
			if act == "take" or act == "recycle":
				out = _act_item_box(act)
			elif act == "choose":
				out = _act_choose_upgrade(int(args.get("index", 0)))
			elif act == "reroll":
				out = _act_upgrade_reroll()
			else:
				return _v1_err(req_id, "E_BAD_REQUEST", "Invalid decide_wave_reward action: " + act, "Use take|recycle|choose|reroll")
			if not bool(out.get("ok", false)):
				return _v1_err(req_id, "E_INVALID_STATE", str(out.get("reason", out.get("error", "reward_action_failed"))), "Verify current phase")
			return _v1_ok(req_id, out)
		_:
			return _v1_err(req_id, "E_UNKNOWN_CMD", "Unknown command: " + cmd, "Check Protocol v1 commands")


# ================= 通用反射调用工具（兼容 1.0 & 1.1+ 方法签名差异） =================

func _get_method_info(obj: Object, method_name: String) -> Dictionary:
	if obj == null or not is_instance_valid(obj):
		return {"exists": false}
	for m in obj.get_method_list():
		if m["name"] == method_name:
			var total_args: int = m["args"].size()
			var def_args: int = m["default_args"].size() if m.has("default_args") else 0
			var first_type: int = m["args"][0]["type"] if total_args > 0 else TYPE_NIL
			return {
				"exists": true,
				"min_args": max(0, total_args - def_args),
				"max_args": total_args,
				"first_type": first_type
			}
	return {"exists": false}


func _call_adaptive(obj: Object, method_name: String, preferred_args: Array):
	var info := _get_method_info(obj, method_name)
	if not info["exists"]:
		return {"called": false, "value": null}
	var max_a: int = info["max_args"]
	var min_a: int = info["min_args"]
	var use_count: int = int(min(preferred_args.size(), max_a))
	if use_count < min_a:
		return {"called": false, "value": null}
	var args := []
	for i in range(use_count):
		args.append(preferred_args[i])
	return {"called": true, "value": obj.callv(method_name, args)}


func _has_property(obj: Object, prop_name: String) -> bool:
	if obj == null or not is_instance_valid(obj):
		return false
	for p in obj.get_property_list():
		if p["name"] == prop_name:
			return true
	return false


# ================= 全角色 Danger 5 进度读取（v0.4.1 兼容 v1.0~v1.2） =================

func _get_raw_zones(item_service) -> Array:
	var zone_service = get_node_or_null("/root/ZoneService")
	if zone_service != null:
		var zs = zone_service.get("zones")
		if zs is Array and not zs.empty():
			return zs
	if item_service != null:
		var iz = item_service.get("zones")
		if iz is Array and not iz.empty():
			return iz
	return []


func _zone_int_to_str(z_int: int) -> String:
	return "zone_%d" % (z_int + 1)


func _get_zones_list(item_service) -> Array:
	var out := []
	var zones := _get_raw_zones(item_service)
	if not zones.empty():
		for i in range(zones.size()):
			var z = zones[i]
			if z == null:
				continue
			var raw_id = z.get("my_id")
			var z_int: int = int(raw_id) if (typeof(raw_id) == TYPE_INT or typeof(raw_id) == TYPE_REAL) else i
			var z_str: String = _zone_int_to_str(z_int) if (typeof(raw_id) == TYPE_INT or typeof(raw_id) == TYPE_REAL) else str(raw_id)
			out.append({
				"id": z_str,
				"zone_int": z_int,
				"name": tr(str(z.get("name")))
			})
	else:
		out.append({"id": "zone_1", "zone_int": 0, "name": "Crash Zone"})
	return out


func _resolve_zone_info(item_service, zone_query: String) -> Dictionary:
	var zones := _get_raw_zones(item_service)
	if zones.empty():
		return {"obj": null, "int_id": 0, "str_id": zone_query if zone_query != "" else "zone_1"}

	var q := zone_query.strip_edges().to_lower()
	var target_idx := 0
	if q != "":
		var wanted_int := -1
		if q == "zone_1" or q == "0":
			wanted_int = 0
		elif q == "zone_2" or q == "1":
			wanted_int = 1
		elif q == "zone_3" or q == "2":
			wanted_int = 2
		elif q.begins_with("zone_") and q.substr(5).is_valid_integer():
			wanted_int = int(q.substr(5)) - 1
		elif q.is_valid_integer():
			wanted_int = int(q)

		for i in range(zones.size()):
			var z = zones[i]
			if z == null:
				continue
			var raw_id = z.get("my_id")
			var z_int: int = int(raw_id) if (typeof(raw_id) == TYPE_INT or typeof(raw_id) == TYPE_REAL) else i
			var z_name := tr(str(z.get("name"))).to_lower()
			if (wanted_int != -1 and z_int == wanted_int) or str(raw_id).to_lower() == q or z_name == q:
				target_idx = i
				break

	var chosen = zones[target_idx]
	var chosen_raw = chosen.get("my_id")
	var chosen_int: int = int(chosen_raw) if (typeof(chosen_raw) == TYPE_INT or typeof(chosen_raw) == TYPE_REAL) else target_idx
	var chosen_str: String = _zone_int_to_str(chosen_int) if (typeof(chosen_raw) == TYPE_INT or typeof(chosen_raw) == TYPE_REAL) else str(chosen_raw)
	return {"obj": chosen, "int_id": chosen_int, "str_id": chosen_str}


func _array_has_obj(arr, oid: String, oid_hash, wid_hash) -> bool:
	if not (arr is Array):
		return false
	if oid_hash != null and arr.has(oid_hash):
		return true
	if wid_hash != null and arr.has(wid_hash):
		return true
	if oid != "" and arr.has(oid):
		return true
	return false


func _is_unlocked(progress_data, obj) -> bool:
	if obj == null:
		return false
	if obj.get("unlocked_by_default") == true:
		return true
	var oid := str(obj.get("my_id"))
	if progress_data == null:
		return false

	var oid_hash = obj.get("my_id_hash")
	if oid_hash == null and oid != "":
		oid_hash = oid.hash()
	var wid_hash = obj.get("weapon_id_hash")
	if wid_hash == null and obj.get("weapon_id") != null:
		wid_hash = str(obj.get("weapon_id")).hash()

	# 1. Brotato v1.1+/v1.2 直接读取 ProgressData 上的解锁哈希数组
	var found_direct_pool := false
	for prop_key in ["characters_unlocked", "weapons_unlocked", "items_unlocked", "upgrades_unlocked"]:
		var arr = progress_data.get(prop_key)
		if arr is Array:
			found_direct_pool = true
			if _array_has_obj(arr, oid, oid_hash, wid_hash):
				return true

	# 2. 兼容 1.0：尝试原生解锁检查函数（注意仅当参数类型为 String 或与哈希匹配时调用）
	if not found_direct_pool:
		for mname in ["is_item_unlocked", "is_character_unlocked", "is_unlocked"]:
			var info := _get_method_info(progress_data, mname)
			if info["exists"]:
				var arg_val = oid_hash if info["first_type"] == TYPE_INT else oid
				var res: Dictionary = _call_adaptive(progress_data, mname, [arg_val])
				if res["called"]:
					return bool(res["value"])

	# 3. 兜底检查 ProgressData.data 中的解锁列表
	var pdata = progress_data.get("data")
	if typeof(pdata) == TYPE_DICTIONARY:
		for key in ["characters_unlocked", "items_unlocked", "weapons_unlocked", "unlocked_items"]:
			if _array_has_obj(pdata.get(key), oid, oid_hash, wid_hash):
				return true
	return false


func _extract_danger_int(val) -> int:
	if val == null:
		return -1
	var t := typeof(val)
	if t == TYPE_INT or t == TYPE_REAL:
		return int(val)
	if t == TYPE_DICTIONARY:
		if val.has("max_difficulty_beaten") and val["max_difficulty_beaten"] != null:
			var nested := _extract_danger_int(val["max_difficulty_beaten"])
			if nested >= -1:
				return nested
		for k in ["difficulty_value", "difficulty_beaten", "max_difficulty", "difficulty", "danger"]:
			if val.has(k) and val[k] != null:
				return int(val[k])
		return -1
	if t == TYPE_OBJECT:
		var mdb = val.get("max_difficulty_beaten")
		if mdb != null:
			return _extract_danger_int(mdb)
		for prop in ["difficulty_value", "difficulty_beaten", "max_difficulty", "difficulty", "danger"]:
			var v = val.get(prop)
			if v != null:
				return int(v)
	return -1


func _get_char_max_danger(progress_data, char_data, zone_int: int, zone_str: String) -> int:
	if progress_data == null or char_data == null:
		return -1

	var char_id := str(char_data.get("my_id"))
	var char_hash = char_data.get("my_id_hash")
	if char_hash == null:
		char_hash = char_id.hash()

	# 1. 优先调用 Brotato v1.2 原生 get_character_difficulty_info(character_id_hash: int, zone_id: int)
	var ginfo := _get_method_info(progress_data, "get_character_difficulty_info")
	if ginfo["exists"]:
		var res: Dictionary
		if ginfo["first_type"] == TYPE_INT:
			res = _call_adaptive(progress_data, "get_character_difficulty_info", [int(char_hash), int(zone_int)])
		elif ginfo["max_args"] >= 2:
			res = _call_adaptive(progress_data, "get_character_difficulty_info", [char_id, zone_str])
		else:
			res = _call_adaptive(progress_data, "get_character_difficulty_info", [char_id])
		if res["called"] and res["value"] != null:
			return _extract_danger_int(res["value"])

	# 2. 直接扫描 ProgressData.difficulties_unlocked (v1.2 Array[CharacterDifficultyInfo])
	var du = progress_data.get("difficulties_unlocked")
	if du is Array:
		for entry in du:
			if entry == null:
				continue
			var eh = entry.get("character_id_hash") if typeof(entry) == TYPE_OBJECT else entry.get("character_id_hash", null)
			var eid = entry.get("character_id") if typeof(entry) == TYPE_OBJECT else entry.get("character_id", "")
			if (eh != null and int(eh) == int(char_hash)) or str(eid) == char_id:
				var zlist = entry.get("zones_difficulty_info") if typeof(entry) == TYPE_OBJECT else entry.get("zones_difficulty_info", null)
				if zlist is Array:
					for zdi in zlist:
						if zdi == null:
							continue
						var zid = zdi.get("zone_id") if typeof(zdi) == TYPE_OBJECT else zdi.get("zone_id", -1)
						if int(zid) == int(zone_int):
							return _extract_danger_int(zdi)
				return _extract_danger_int(entry)

	# 3. 兼容旧版其他官方方法
	for mname in [
		"get_max_difficulty_beaten",
		"get_character_max_difficulty_beaten",
		"get_difficulty_beaten"
	]:
		var info := _get_method_info(progress_data, mname)
		if info["exists"]:
			var arg0 = int(char_hash) if info["first_type"] == TYPE_INT else char_id
			var res: Dictionary = _call_adaptive(progress_data, mname, [arg0, zone_str])
			if res["called"] and res["value"] != null:
				return _extract_danger_int(res["value"])

	# 4. 兜底扫描 ProgressData.data 旧版结构
	var pdata = progress_data.get("data")
	if typeof(pdata) != TYPE_DICTIONARY:
		return -1

	for z_container_key in ["zones", "zones_data", "zone_progress", "zone_data"]:
		var z_map = pdata.get(z_container_key)
		if typeof(z_map) == TYPE_DICTIONARY and z_map.has(zone_str):
			var z_entry = z_map[zone_str]
			if typeof(z_entry) == TYPE_DICTIONARY:
				for c_key in ["characters_data", "character_progress", "characters", "difficulties_beaten"]:
					var c_map = z_entry.get(c_key)
					if typeof(c_map) == TYPE_DICTIONARY and c_map.has(char_id):
						return _extract_danger_int(c_map[char_id])
				if z_entry.has(char_id):
					return _extract_danger_int(z_entry[char_id])

	for g_key in ["characters_data", "character_progress", "difficulties_beaten", "character_difficulty_beaten"]:
		var g_map = pdata.get(g_key)
		if typeof(g_map) == TYPE_DICTIONARY and g_map.has(char_id):
			return _extract_danger_int(g_map[char_id])

	return -1


func _export_starting_weapons(progress_data, char_data) -> Array:
	var out := []
	var sw = char_data.get("starting_weapons")
	if not (sw is Array):
		return out
	for w in sw:
		if w == null:
			continue
		out.append({
			"id": str(w.get("my_id")),
			"weapon_id": str(w.get("weapon_id")) if w.get("weapon_id") != null else str(w.get("my_id")),
			"name": tr(str(w.get("name"))),
			"unlocked": _is_unlocked(progress_data, w)
		})
	return out


func _get_d5_progress(zone_id: String, filter_char: String, include_weapons: bool) -> Dictionary:
	var item_service = get_node_or_null("/root/ItemService")
	var progress_data = get_node_or_null("/root/ProgressData")
	if item_service == null:
		return {"ok": false, "error": "item_service_not_found"}

	var zones := _get_zones_list(item_service)
	var zinfo := _resolve_zone_info(item_service, zone_id)
	var target_zone_str: String = zinfo["str_id"]
	var target_zone_int: int = zinfo["int_id"]

	var chars = item_service.get("characters")
	if not (chars is Array):
		return {"ok": false, "error": "characters_list_unavailable"}

	# 若指定了单个角色，返回其详细进度与全部初始武器
	if filter_char != "":
		var target_c = _find_character(item_service, filter_char)
		if target_c == null:
			return {"ok": false, "error": "character_not_found", "query": filter_char}
		var cid := str(target_c.get("my_id"))
		var md := _get_char_max_danger(progress_data, target_c, target_zone_int, target_zone_str)
		return {
			"ok": true,
			"zone_id": target_zone_str,
			"zone_int": target_zone_int,
			"character": {
				"id": cid,
				"name": tr(str(target_c.get("name"))),
				"unlocked": _is_unlocked(progress_data, target_c),
				"max_danger": md,
				"cleared_d5": md >= 5,
				"starting_weapons": _export_starting_weapons(progress_data, target_c)
			}
		}

	var pending_d5 := []
	var cleared_d5 := []
	var locked := []

	for c in chars:
		if c == null:
			continue
		var cid := str(c.get("my_id"))
		var cname := tr(str(c.get("name")))
		var unlocked := _is_unlocked(progress_data, c)
		var md := _get_char_max_danger(progress_data, c, target_zone_int, target_zone_str)

		if not unlocked:
			locked.append({"id": cid, "name": cname})
			continue

		if md >= 5:
			cleared_d5.append({"id": cid, "name": cname, "max_danger": md})
		else:
			var entry := {
				"id": cid,
				"name": cname,
				"max_danger": md
			}
			if include_weapons:
				entry["starting_weapons"] = _export_starting_weapons(progress_data, c)
			else:
				var sw = c.get("starting_weapons")
				entry["starting_weapons_count"] = sw.size() if sw is Array else 0
			pending_d5.append(entry)

	return {
		"ok": true,
		"zone_id": target_zone_str,
		"zone_int": target_zone_int,
		"zones": zones,
		"summary": {
			"total_characters": chars.size(),
			"unlocked_characters": pending_d5.size() + cleared_d5.size(),
			"cleared_d5_count": cleared_d5.size(),
			"remaining_unlocked_d5_count": pending_d5.size(),
			"locked_count": locked.size()
		},
		"pending_d5": pending_d5,
		"cleared_d5": cleared_d5,
		"locked_characters": locked
	}


# ================= 全自动开局与回主菜单（v0.4.0 新增） =================

func _find_character(item_service, query: String):
	var chars = item_service.get("characters")
	if not (chars is Array):
		return null
	var q := query.strip_edges().to_lower()
	for c in chars:
		if c == null:
			continue
		if str(c.get("my_id")).to_lower() == q or tr(str(c.get("name"))).to_lower() == q:
			return c
	# 宽松包含匹配（例如传 "well_rounded" 匹配 "character_well_rounded"）
	for c in chars:
		if c == null:
			continue
		if str(c.get("my_id")).to_lower().find(q) != -1 or tr(str(c.get("name"))).to_lower().find(q) != -1:
			return c
	return null


func _find_starting_weapon(item_service, progress_data, char_data, weapon_query: String):
	var sw = char_data.get("starting_weapons")
	var has_sw: bool = (sw is Array and not sw.empty())

	# 若未指定武器：默认取该角色第一把已解锁的初始武器（公牛等无武器角色返回 null）
	if weapon_query.strip_edges() == "":
		if not has_sw:
			return null
		for w in sw:
			if w != null and _is_unlocked(progress_data, w):
				return w
		return sw[0]

	var q := weapon_query.strip_edges().to_lower()

	# 1. 优先在角色可选初始武器列表内精确/包含匹配
	if has_sw:
		for w in sw:
			if w == null:
				continue
			if str(w.get("my_id")).to_lower() == q or str(w.get("weapon_id")).to_lower() == q or tr(str(w.get("name"))).to_lower() == q:
				return w
		for w in sw:
			if w == null:
				continue
			if str(w.get("my_id")).to_lower().find(q) != -1 or tr(str(w.get("name"))).to_lower().find(q) != -1:
				return w

	# 2. 兜底在全局 ItemService.weapons 中找 1 阶（tier == 0）武器
	var all_weapons = item_service.get("weapons")
	if all_weapons is Array:
		for w in all_weapons:
			if w == null or int(w.get("tier")) != 0:
				continue
			if str(w.get("my_id")).to_lower() == q or str(w.get("weapon_id")).to_lower() == q or tr(str(w.get("name"))).to_lower() == q:
				return w
	return null


func _apply_danger_level(run_data, item_service, progress_data, char_data, zone_int: int, danger: int) -> Dictionary:
	var applied_steps := []

	# 记录该角色在当前地图所选难度（对照 difficulty_selection.gd 原版流程）
	if progress_data != null and char_data != null:
		var ginfo := _get_method_info(progress_data, "get_character_difficulty_info")
		if ginfo["exists"] and ginfo["first_type"] == TYPE_INT:
			var chash = char_data.get("my_id_hash")
			if chash == null:
				chash = str(char_data.get("my_id")).hash()
			var cdiff = progress_data.call("get_character_difficulty_info", int(chash), int(zone_int))
			if cdiff != null and _has_property(cdiff, "difficulty_selected_value"):
				cdiff.set("difficulty_selected_value", danger)
				applied_steps.append("difficulty_selected_value=%d" % danger)

	if _has_property(run_data, "current_difficulty"):
		run_data.set("current_difficulty", danger)
	if _has_property(run_data, "selected_difficulty"):
		run_data.set("selected_difficulty", danger)

	# 重置并初始化精英怪、怪潮与噩梦事件（v1.2 原版顺序）
	for fn_name in ["reset_elites_spawn", "init_elites_spawn", "init_events_nightmare"]:
		if _call_adaptive(run_data, fn_name, [])["called"]:
			applied_steps.append(fn_name)

	# 同步 DLC / 更新数据并初始化解锁池
	if progress_data != null:
		var dlcs = progress_data.get("available_dlc_ids")
		if dlcs is Array and _has_property(run_data, "enabled_dlcs"):
			run_data.set("enabled_dlcs", dlcs.duplicate())
		var upd = progress_data.get("active_update_data")
		if upd is Array and _has_property(run_data, "active_update_data_ids"):
			run_data.set("active_update_data_ids", upd.duplicate())
	if _call_adaptive(item_service, "init_unlocked_pool", [])["called"]:
		applied_steps.append("init_unlocked_pool")

	# 应用目标难度对应的单个 DifficultyData（Brotato v1.1+/v1.2 每个 DifficultyData 已包含完整累加词条）
	var difficulties = item_service.get("difficulties")
	var add_diff_info := _get_method_info(run_data, "add_difficulty")
	if add_diff_info["exists"] and add_diff_info["first_type"] == TYPE_INT:
		_call_adaptive(run_data, "add_difficulty", [danger])
		applied_steps.append("add_difficulty(int:%d)" % danger)
	elif difficulties is Array and not difficulties.empty():
		var diff_obj = null
		for d in difficulties:
			if d != null and int(d.get("value")) == danger:
				diff_obj = d
				break
		if diff_obj == null and danger >= 0 and danger < difficulties.size():
			diff_obj = difficulties[danger]
		if diff_obj != null:
			if add_diff_info["exists"]:
				_call_adaptive(run_data, "add_difficulty", [diff_obj, 0])
				applied_steps.append("add_difficulty(obj:%d)" % danger)
			else:
				var effects = diff_obj.get("effects")
				if effects is Array:
					for ef in effects:
						if ef != null:
							_call_adaptive(ef, "apply", [0])
					applied_steps.append("effects.apply(val:%d,n=%d)" % [danger, effects.size()])

	# Ban 令牌与 Boss 排班
	var pdata = run_data.get("players_data")
	if pdata is Array and not pdata.empty() and pdata[0] != null:
		if _has_property(pdata[0], "uses_ban") and _has_property(run_data, "is_ban_mode_active"):
			pdata[0].set("uses_ban", run_data.get("is_ban_mode_active"))
		if _has_property(pdata[0], "remaining_ban_token") and run_data.get("BAN_MAX_TOKEN") != null:
			pdata[0].set("remaining_ban_token", run_data.get("BAN_MAX_TOKEN"))

	for fn_name in ["init_bosses_spawn", "init_appearances"]:
		if _call_adaptive(run_data, fn_name, [])["called"]:
			applied_steps.append(fn_name)

	# 同步辅助难度设置与开局统计
	if progress_data != null:
		var psettings = progress_data.get("settings")
		if psettings != null and psettings.get("enemy_scaling") is Dictionary and _has_property(run_data, "current_run_accessibility_settings"):
			run_data.set("current_run_accessibility_settings", psettings.get("enemy_scaling").duplicate())
		_call_adaptive(progress_data, "increment_stat", ["run_started"])
		var pd = progress_data.get("data")
		if typeof(pd) == TYPE_DICTIONARY:
			pd["chal_hourglass_quit_wave"] = false

	return {"danger": danger, "steps": applied_steps}


func _start_new_run(character_id: String, weapon_id: String, danger: int, zone_id: String) -> Dictionary:
	var item_service = get_node_or_null("/root/ItemService")
	var run_data = get_node_or_null("/root/RunData")
	var progress_data = get_node_or_null("/root/ProgressData")
	if item_service == null or run_data == null:
		return {"ok": false, "error": "singletons_unavailable"}

	if character_id.strip_edges() == "":
		return {"ok": false, "error": "character_id_required"}

	var char_data = _find_character(item_service, character_id)
	if char_data == null:
		return {"ok": false, "error": "character_not_found", "character_id": character_id}

	var target_danger: int = int(clamp(danger, 0, 5))
	var zinfo := _resolve_zone_info(item_service, zone_id)
	var zone_obj = zinfo["obj"]
	var resolved_zone_int: int = zinfo["int_id"]
	var resolved_zone_str: String = zinfo["str_id"]
	if ZONE_DLCS.has(resolved_zone_str) and not (ZONE_DLCS[resolved_zone_str] in _installed_dlcs()):
		return {"ok": false, "error": "dlc_not_installed", "zone_id": resolved_zone_str}

	var sw = char_data.get("starting_weapons")
	var weapon_data = _find_starting_weapon(item_service, progress_data, char_data, weapon_id)
	if weapon_id.strip_edges() != "" and weapon_data == null and (sw is Array and not sw.empty()):
		return {
			"ok": false,
			"error": "weapon_not_found",
			"weapon_id": weapon_id,
			"available_starting_weapons": _export_starting_weapons(progress_data, char_data)
		}

	# 1. 解除暂停并以全新对局模式（restart=false）重置 RunData
	# 注意：v1.2 中 reset(true) 会尝试重装旧 players_data 的 current_character，在主菜单为 null 会直接崩溃！
	get_tree().paused = false
	if not _call_adaptive(run_data, "reset", [false])["called"]:
		_call_adaptive(run_data, "reset", [])

	# 确保 players_data 至少包含玩家 0
	var pdata = run_data.get("players_data")
	if pdata is Array and pdata.empty():
		if not _call_adaptive(run_data, "set_player_count", [1, true])["called"]:
			if not _call_adaptive(run_data, "add_player", [])["called"]:
				_call_adaptive(run_data, "init_players", [1])

	# 2. 设置地图区域（v1.2 中 RunData.current_zone 为 int，ZoneService.set_current_zone 接收 ZoneData）
	if _has_property(run_data, "current_zone"):
		var cur_z = run_data.get("current_zone")
		if typeof(cur_z) == TYPE_INT or typeof(cur_z) == TYPE_REAL:
			run_data.set("current_zone", resolved_zone_int)
		elif typeof(cur_z) == TYPE_OBJECT and zone_obj != null:
			run_data.set("current_zone", zone_obj)
		else:
			run_data.set("current_zone", resolved_zone_str)

	var zone_service = get_node_or_null("/root/ZoneService")
	if zone_service != null and zone_obj != null:
		var zinfo_m := _get_method_info(zone_service, "set_current_zone")
		if zinfo_m["exists"]:
			if zinfo_m["first_type"] == TYPE_STRING:
				_call_adaptive(zone_service, "set_current_zone", [resolved_zone_str])
			else:
				_call_adaptive(zone_service, "set_current_zone", [zone_obj])

	# 3. 写入角色
	var char_res: Dictionary = _call_adaptive(run_data, "add_character", [char_data, 0])
	if not char_res["called"]:
		if _has_property(run_data, "current_character"):
			run_data.set("current_character", char_data)

	# 4. 写入初始武器（RunData.add_weapon 内部会自动 duplicate，并记录 selected_weapon）
	var weapon_summary = null
	if weapon_data != null:
		_call_adaptive(run_data, "add_weapon", [weapon_data, 0, true])
		weapon_summary = {
			"id": str(weapon_data.get("my_id")),
			"name": tr(str(weapon_data.get("name")))
		}

	# 4.5 发放角色自带的固定初始道具与武器（如工程师、疯子、斗士等）
	_call_adaptive(run_data, "add_starting_items_and_weapons", [])

	# 5. 应用 Danger 难度词条、精英/怪潮与双 Boss 排班
	var diff_info := _apply_danger_level(run_data, item_service, progress_data, char_data, resolved_zone_int, target_danger)

	# 6. 开启自动驾驶并重置遥测
	combat_policy["autopilot_enabled"] = true
	combat_telemetry = {
		"hp": 0, "max_hp": 0, "hp_ratio": 1.0,
		"enemy_count": 0, "projectile_count": 0, "last_update_ms": 0
	}

	# 7. 延迟切换到主战斗场景（保证本次 JSON 响应完整发出后再卸载当前场景）
	var game_scene := "res://main.tscn"
	var menu_data = get_node_or_null("/root/MenuData")
	if menu_data != null and menu_data.get("game_scene") != null and str(menu_data.get("game_scene")) != "":
		game_scene = str(menu_data.get("game_scene"))

	get_tree().call_deferred("change_scene", game_scene)
	ModLoaderLog.info(
		"Auto-started run: char=%s, weapon=%s, danger=%d, zone=%s(%d)" % [
			str(char_data.get("my_id")),
			weapon_summary["id"] if weapon_summary != null else "none",
			target_danger,
			resolved_zone_str,
			resolved_zone_int
		],
		LOG_NAME
	)

	return {
		"ok": true,
		"started": true,
		"scene": game_scene,
		"zone_id": resolved_zone_str,
		"zone_int": resolved_zone_int,
		"danger": target_danger,
		"character": {
			"id": str(char_data.get("my_id")),
			"name": tr(str(char_data.get("name")))
		},
		"weapon": weapon_summary,
		"difficulty_setup": diff_info["steps"]
	}


func _return_to_menu() -> Dictionary:
	get_tree().paused = false
	var title_scene := "res://ui/menus/title_screen/title_screen.tscn"
	var menu_data = get_node_or_null("/root/MenuData")
	if menu_data != null and menu_data.get("title_screen_scene") != null and str(menu_data.get("title_screen_scene")) != "":
		title_scene = str(menu_data.get("title_screen_scene"))
	get_tree().call_deferred("change_scene", title_scene)
	return {"ok": true, "scene": title_scene}


# ================= 动态场景与 UI 探测 =================

func _get_script_path(node: Node) -> String:
	if node == null or not is_instance_valid(node):
		return ""
	var s = node.get_script()
	if s != null and s.get("resource_path") != null:
		return str(s.resource_path).to_lower()
	return ""


func _find_visible_node(root: Node, script_hints: Array, name_hints: Array, max_depth: int = 8) -> Node:
	if root == null or not is_instance_valid(root):
		return null
	var queue := [[root, 0]]
	while not queue.empty():
		var pair = queue.pop_front()
		var n: Node = pair[0]
		var depth: int = pair[1]
		if not is_instance_valid(n):
			continue
		if n is CanvasItem and not n.visible:
			continue

		var sp := _get_script_path(n)
		var nm := n.name.to_lower()
		for h in script_hints:
			if sp != "" and sp.find(h) != -1:
				return n
		for h in name_hints:
			if nm.find(h) != -1:
				return n

		if depth < max_depth:
			for c in n.get_children():
				queue.append([c, depth + 1])
	return null


func _detect_phase() -> Dictionary:
	var scene := get_tree().current_scene
	if scene == null:
		return {"phase": "transition", "node": null}

	var sp := _get_script_path(scene)
	var sn := scene.name.to_lower()

	if sp.find("end_run") != -1 or sn.find("endrun") != -1:
		return {"phase": "game_over", "node": scene}
	var end_ui := _find_visible_node(scene, ["end_run.gd"], ["endrun"], 5)
	if end_ui != null:
		return {"phase": "game_over", "node": end_ui}

	# Brotato v1.2 阵亡后会先在主战斗场景内弹出 UI/RetryWave（含 KilledByContainer 与 OkButton）
	var retry_ui := _find_visible_node(scene, ["retry_wave.gd"], ["retrywave"], 6)
	if retry_ui != null:
		return {"phase": "game_over", "node": retry_ui}

	if sp.find("shop.gd") != -1 or sn.find("shop") != -1:
		return {"phase": "shop", "node": scene}

	var box_ui := _find_visible_node(scene, ["item_box_ui", "item_box_panel"], ["itemboxui"], 6)
	if box_ui != null:
		return {"phase": "item_box", "node": box_ui}

	# Brotato v1.1+/v1.2 将波次宝箱与属性升级统一放在 UpgradesUI -> UpgradesUIPlayerContainer 中
	var upg_ui := _find_visible_node(scene, ["upgrades_ui_player_container", "upgrades_ui"], ["upgradesui"], 7)
	if upg_ui != null:
		var p_container: Node = upg_ui
		var pc1 = upg_ui.get("_player_container1")
		if pc1 is Node and is_instance_valid(pc1) and pc1.visible:
			p_container = pc1
		var items_c = p_container.get("_items_container")
		if items_c is CanvasItem and items_c.visible and (p_container.get("_item_data") != null or p_container.get("item_data") != null):
			return {"phase": "item_box", "node": p_container}
		var upgs_c = p_container.get("_upgrades_container")
		if upgs_c == null or (upgs_c is CanvasItem and upgs_c.visible):
			return {"phase": "upgrade", "node": p_container}
		return {"phase": "upgrade", "node": p_container}

	if sp.find("main.gd") != -1 or scene.get("_entity_spawner") != null:
		return {"phase": "combat", "node": scene}

	return {"phase": "menu", "node": scene}


func _find_button(root: Node, prop_names: Array, globs: Array) -> BaseButton:
	if root == null or not is_instance_valid(root):
		return null
	for p in prop_names:
		var v = root.get(p)
		if v is BaseButton:
			return v
	for g in globs:
		var found = root.find_node(g, true, false)
		if found is BaseButton:
			return found
	return null


func _is_weapon_data(data) -> bool:
	if data == null:
		return false
	if _get_script_path(data).find("weapon") != -1:
		return true
	return data.get("weapon_id") != null


func _extract_desc(data) -> String:
	if data == null:
		return ""
	if data.has_method("get_effects_text"):
		var effects_text = data.get_effects_text()
		if typeof(effects_text) == TYPE_STRING and effects_text != "":
			return effects_text
	if typeof(data.get("description")) == TYPE_STRING:
		return tr(str(data.get("description")))
	return ""


# ================= 状态汇总 =================

func _collect_game_state() -> Dictionary:
	var det := _detect_phase()
	var phase: String = det["phase"]
	var node: Node = det["node"]

	var state := {
		"ok": true,
		"phase": phase,
		"policy": combat_policy.duplicate(),
		"player": _export_player_overview()
	}

	if phase == "combat":
		state["combat"] = combat_telemetry.duplicate()
	elif phase == "shop" and node != null:
		state["shop"] = _export_shop_state(node)
	elif phase == "upgrade" and node != null:
		state["upgrades"] = _export_upgrades_state(node)
	elif phase == "item_box" and node != null:
		state["item_box"] = _export_item_box_state(node)
	elif phase == "game_over":
		state["run_result"] = _export_run_result(node)

	return state


func _extract_killed_by(node: Node, run_data) -> Dictionary:
	var killed_by := ""
	var is_bullet_hell := false
	if node != null and is_instance_valid(node):
		var kb_node := _find_visible_node(node, ["killed_by_container.gd"], ["killedbycontainer"], 5)
		if kb_node != null:
			var lbl = kb_node.get("label")
			if lbl == null:
				lbl = kb_node.get_node_or_null("enemy_label")
			if lbl != null and lbl.get("text") != null:
				killed_by = str(lbl.get("text")).strip_edges()
	if run_data != null:
		var die_args = run_data.get("_players_die_args")
		if die_args is Array and die_args.size() > 0 and die_args[0] != null:
			var da = die_args[0]
			is_bullet_hell = bool(da.get("is_bullet_hell"))
			if killed_by == "":
				if is_bullet_hell:
					killed_by = tr("BULLETHELL")
				else:
					var from_obj = da.get("from")
					if from_obj != null and is_instance_valid(from_obj):
						if from_obj.get("name") != null:
							killed_by = str(from_obj.get("name"))
	return {
		"killed_by": killed_by if killed_by != "" else "unknown",
		"is_bullet_hell": is_bullet_hell
	}


func _export_run_result(node: Node = null) -> Dictionary:
	var run_data = get_node_or_null("/root/RunData")
	if run_data == null:
		return {}
	var is_retry_screen := (node != null and _get_script_path(node).find("retry_wave") != -1)
	var won = false if is_retry_screen else run_data.get("run_won")
	var wave = run_data.get("current_wave")
	var diff = run_data.get("current_difficulty")
	var zone = run_data.get("current_zone")
	var res := {
		"run_won": bool(won) if won != null else false,
		"wave_reached": int(wave) if wave != null else 0,
		"danger": int(diff) if diff != null else 0,
		"zone_id": str(zone) if zone != null else "",
		"is_retry_wave_screen": is_retry_screen
	}
	if not res["run_won"]:
		var kb := _extract_killed_by(node, run_data)
		res["death_feedback"] = {
			"killed_by": kb["killed_by"],
			"is_bullet_hell": kb["is_bullet_hell"],
			"combat_snapshot": combat_telemetry.duplicate(),
			"policy_at_death": combat_policy.duplicate()
		}
	return res


func _export_player_overview() -> Dictionary:
	var run_data = get_node_or_null("/root/RunData")
	if run_data == null:
		return {}

	var diff = run_data.get("current_difficulty")
	return {
		"wave": int(run_data.get("current_wave")) if run_data.get("current_wave") != null else 0,
		"danger": int(diff) if diff != null else 0,
		"gold": _get_p0_gold(run_data),
		"max_weapons": _get_p0_capacity(run_data),
		"character": _get_p0_character(run_data),
		"stats": _get_p0_stats(run_data),
		"weapons": _get_p0_weapons(run_data),
		"items": _get_p0_items(run_data)
	}


func _get_p0_capacity(run_data):
	# The handshake describes the global default, before a character is selected.
	if run_data.has_method("get_player_max_weapons"):
		var limit = run_data.get_player_max_weapons(0)
		if limit != null:
			return int(limit)
	var effects = run_data.get_player_effects(0) if run_data.has_method("get_player_effects") else null
	if effects is Dictionary:
		var slots = effects.get("weapon_slot", effects.get("weapon_slot".hash(), null))
		if slots != null and int(slots) >= 0:
			return int(slots)
	return null


func _get_p0_gold(run_data) -> int:
	if run_data.has_method("get_player_gold"):
		return int(run_data.get_player_gold(0))
	var g = run_data.get("gold")
	return int(g) if g != null else 0


func _get_p0_character(run_data) -> Dictionary:
	var ch = run_data.get_player_character(0) if run_data.has_method("get_player_character") else run_data.get("current_character")
	if ch == null:
		return {}
	return {
		"id": str(ch.get("my_id")),
		"name": tr(str(ch.get("name")))
	}


func _get_p0_stats(run_data) -> Dictionary:
	var effects = run_data.get_player_effects(0) if run_data.has_method("get_player_effects") else run_data.get("effects")
	if typeof(effects) != TYPE_DICTIONARY:
		return {}
	var out := {}
	for k in KEY_STATS:
		if effects.has(k):
			out[k] = effects[k]
		else:
			var kh: int = k.hash()
			if effects.has(kh):
				out[k] = effects[kh]
	return out


func _get_p0_weapons(run_data) -> Array:
	var raw = run_data.get_player_weapons(0) if run_data.has_method("get_player_weapons") else run_data.get("weapons")
	var out := []
	if raw is Array:
		for i in range(raw.size()):
			var w = raw[i]
			if w == null:
				continue
			out.append({
				"weapon_index": i,
				"id": str(w.get("my_id")),
				"name": tr(str(w.get("name"))),
				"tier": int(w.get("tier")) + 1
			})
	return out


func _get_p0_items(run_data) -> Array:
	var raw = run_data.get_player_items(0) if run_data.has_method("get_player_items") else run_data.get("items")
	var counts := {}
	if raw is Array:
		for it in raw:
			if it == null:
				continue
			var item_id := str(it.get("my_id"))
			if item_id.begins_with("character_"):
				continue
			if not counts.has(item_id):
				counts[item_id] = {"id": item_id, "name": tr(str(it.get("name"))), "count": 0}
			counts[item_id]["count"] += 1
	return counts.values()


# ================= 商店读取与操作 =================

func _get_p0_shop_root(shop: Node) -> Node:
	var containers = shop.get("_shop_items_containers")
	if containers is Array and containers.size() > 0 and is_instance_valid(containers[0]):
		return containers[0].get_parent()
	return shop


func _get_shop_item_nodes(shop: Node) -> Array:
	var container = null
	if shop.has_method("_get_shop_items_container"):
		container = shop.call("_get_shop_items_container", 0)
	if container == null:
		container = shop.get("_shop_items_container")
	if container == null:
		var containers = shop.get("_shop_items_containers")
		if containers is Array and containers.size() > 0:
			container = containers[0]
	if container == null:
		container = shop.find_node("*ShopItemsContainer*", true, false)

	var nodes := []
	if container != null:
		for child in container.get_children():
			if child.has_method("set_shop_item") or child.get("item_data") != null or child.has_method("change_lock_status"):
				nodes.append(child)
	return nodes


func _export_shop_state(shop: Node) -> Dictionary:
	var run_data = get_node_or_null("/root/RunData")
	var gold := _get_p0_gold(run_data) if run_data != null else 0
	var slots := []
	var item_nodes := _get_shop_item_nodes(shop)

	for i in range(item_nodes.size()):
		var node = item_nodes[i]
		var data = node.get("item_data")
		if data == null or not node.visible:
			slots.append({"slot": i, "empty": true})
			continue

		var raw_price = node.call("get_value") if node.has_method("get_value") else node.get("value")
		if raw_price == null:
			raw_price = node.get("_value")
		var price := int(raw_price) if raw_price != null else int(data.get("value"))
		var buy_btn := _find_button(node, ["_button", "_buy_button"], ["*BuyButton*", "*Button*"])
		var can_buy: bool = (gold >= price) and (buy_btn == null or not buy_btn.disabled)
		var is_locked := bool(node.get("locked")) if node.get("locked") != null else bool(node.get("_is_locked"))

		slots.append({
			"slot": i,
			"empty": false,
			"id": str(data.get("my_id")),
			"name": tr(str(data.get("name"))),
			"type": "weapon" if _is_weapon_data(data) else "item",
			"tier": int(data.get("tier")) + 1,
			"price": price,
			"can_afford": gold >= price,
			"can_buy": can_buy,
			"locked": is_locked,
			"desc": _extract_desc(data)
		})

	var reroll_val = shop.get("_reroll_price")
	if reroll_val == null:
		var prices = shop.get("_reroll_prices")
		if prices is Array and prices.size() > 0:
			reroll_val = prices[0]
	if reroll_val is Array and reroll_val.size() > 0:
		reroll_val = reroll_val[0]

	return {
		"gold": gold,
		"reroll_price": int(reroll_val) if reroll_val != null else null,
		"slots": slots
	}


func _act_shop_buy(slot: int) -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "shop":
		return {"ok": false, "reason": "not_in_shop", "current_phase": det["phase"]}

	var nodes := _get_shop_item_nodes(det["node"])
	if slot < 0 or slot >= nodes.size():
		return {"ok": false, "reason": "invalid_slot", "slot": slot, "total_slots": nodes.size()}

	var target = nodes[slot]
	var data = target.get("item_data")
	if not target.visible or data == null:
		return {"ok": false, "reason": "slot_empty", "slot": slot}

	var buy_btn := _find_button(target, ["_button", "_buy_button"], ["*BuyButton*", "*Button*"])
	if buy_btn == null:
		return {"ok": false, "reason": "buy_button_not_found"}
	if buy_btn.disabled:
		return {"ok": false, "reason": "buy_disabled_insufficient_gold_or_weapons_full"}

	var item_name := tr(str(data.get("name")))
	buy_btn.emit_signal("pressed")
	return {"ok": true, "slot": slot, "bought": item_name}


func _act_shop_lock(slot: int) -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "shop":
		return {"ok": false, "reason": "not_in_shop", "current_phase": det["phase"]}

	var nodes := _get_shop_item_nodes(det["node"])
	if slot < 0 or slot >= nodes.size():
		return {"ok": false, "reason": "invalid_slot", "slot": slot}

	var target = nodes[slot]
	if not target.visible or target.get("item_data") == null:
		return {"ok": false, "reason": "slot_empty", "slot": slot}

	var lock_btn := _find_button(target, ["_lock_button"], ["*LockButton*", "*Lock*"])
	if target.has_method("change_lock_status"):
		var cur_locked := bool(target.get("locked")) if target.get("locked") != null else bool(target.get("_is_locked"))
		var new_locked := not cur_locked
		if lock_btn != null and lock_btn.toggle_mode:
			lock_btn.pressed = new_locked
		else:
			target.call("change_lock_status", new_locked)
		var final_locked := bool(target.get("locked")) if target.get("locked") != null else new_locked
		return {"ok": true, "slot": slot, "locked": final_locked}

	if lock_btn == null:
		return {"ok": false, "reason": "lock_button_not_found"}

	lock_btn.emit_signal("pressed")
	return {"ok": true, "slot": slot, "locked": bool(target.get("_is_locked"))}


func _act_shop_reroll() -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "shop":
		return {"ok": false, "reason": "not_in_shop", "current_phase": det["phase"]}

	var shop: Node = det["node"]
	var btn: BaseButton = null
	if shop.has_method("_get_reroll_button"):
		var rb = shop.call("_get_reroll_button", 0)
		if rb is BaseButton:
			btn = rb
	if btn == null:
		var p0_root := _get_p0_shop_root(shop)
		btn = _find_button(p0_root, ["_reroll_button"], ["*RerollButton*", "*Reroll*"])
	if btn == null:
		btn = _find_button(shop, ["_reroll_button"], ["*RerollButton*", "*Reroll*"])
	if btn == null:
		return {"ok": false, "reason": "reroll_button_not_found"}
	if btn.disabled:
		return {"ok": false, "reason": "reroll_disabled_insufficient_gold"}

	btn.emit_signal("pressed")
	return {"ok": true}


func _act_shop_weapon_op(weapon_index: int, op: String) -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "shop":
		return {"ok": false, "reason": "not_in_shop", "current_phase": det["phase"]}

	var shop: Node = det["node"]
	var run_data = get_node_or_null("/root/RunData")

	# Brotato v1.1+/v1.2 直接走 shop 原生回调（完全兼容无限合成 Mod，无需长按弹窗按钮）
	if run_data != null:
		var weapons = run_data.get_player_weapons(0) if run_data.has_method("get_player_weapons") else run_data.get("weapons")
		if weapons is Array and weapon_index >= 0 and weapon_index < weapons.size():
			var w = weapons[weapon_index]
			if w != null:
				if op == "combine" and shop.has_method("_on_item_combine_button_pressed"):
					if run_data.has_method("can_combine") and not run_data.can_combine(w, 0):
						return {"ok": false, "reason": "weapon_not_combinable", "weapon_index": weapon_index}
					shop.call("_on_item_combine_button_pressed", w, 0)
					return {"ok": true, "op": op, "weapon_index": weapon_index}
				elif op == "recycle" and shop.has_method("_on_item_discard_button_pressed"):
					shop.call("_on_item_discard_button_pressed", w, 0)
					return {"ok": true, "op": op, "weapon_index": weapon_index}

	# 兜底：旧版 UI 点击路径
	var p0_root := _get_p0_shop_root(shop)
	var w_container = p0_root.get("_weapons_container")
	if w_container == null:
		w_container = shop.get("_weapons_container")
	if w_container == null:
		var w_containers = shop.get("_weapons_containers")
		if w_containers is Array and w_containers.size() > 0:
			w_container = w_containers[0]
	if w_container == null:
		w_container = p0_root.find_node("*WeaponsContainer*", true, false)
	if w_container == null:
		return {"ok": false, "reason": "weapons_container_not_found"}

	var slot_btns := []
	for child in w_container.get_children():
		if child.visible and (child is BaseButton or child.get("item") != null or child.get("weapon") != null):
			slot_btns.append(child)

	if weapon_index < 0 or weapon_index >= slot_btns.size():
		return {"ok": false, "reason": "invalid_weapon_index", "weapon_index": weapon_index, "count": slot_btns.size()}

	var target = slot_btns[weapon_index]
	var click_btn: BaseButton = target if target is BaseButton else _find_button(target, ["_button"], ["*Button*"])
	if click_btn == null:
		return {"ok": false, "reason": "weapon_slot_button_not_found"}

	click_btn.emit_signal("pressed")

	var action_btn: BaseButton = null
	if op == "combine":
		action_btn = _find_button(shop, ["_combine_button"], ["*CombineButton*", "*Combine*"])
	else:
		action_btn = _find_button(shop, ["_discard_button", "_recycle_button"], ["*DiscardButton*", "*RecycleButton*", "*Recycle*"])

	if action_btn == null or not action_btn.is_visible_in_tree():
		return {"ok": false, "reason": op + "_button_not_visible_or_not_combinable"}
	if action_btn.disabled:
		return {"ok": false, "reason": op + "_button_disabled"}

	action_btn.emit_signal("pressed")
	return {"ok": true, "op": op, "weapon_index": weapon_index}


func _act_shop_next_wave() -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "shop":
		return {"ok": false, "reason": "not_in_shop", "current_phase": det["phase"]}

	var shop: Node = det["node"]
	var btn: BaseButton = null
	if shop.has_method("_get_go_button"):
		var gb = shop.call("_get_go_button", 0)
		if gb is BaseButton:
			btn = gb
	if btn == null:
		var p0_root := _get_p0_shop_root(shop)
		btn = _find_button(p0_root, ["_go_button"], ["*GoButton*", "*NextWave*"])
	if btn == null:
		btn = _find_button(shop, ["_go_button"], ["*GoButton*", "*NextWave*"])
	if btn == null:
		return {"ok": false, "reason": "go_button_not_found"}
	if btn.disabled:
		return {"ok": false, "reason": "go_button_disabled"}

	btn.emit_signal("pressed")
	return {"ok": true}


# ================= 升级强化与波次宝箱 =================

func _get_upgrade_cards(upg_ui: Node) -> Array:
	if upg_ui.has_method("_get_upgrade_uis"):
		var raw_uis = upg_ui.call("_get_upgrade_uis")
		if raw_uis is Array and not raw_uis.empty():
			var out := []
			for c in raw_uis:
				if is_instance_valid(c) and c.visible and c.get("upgrade_data") != null:
					out.append(c)
			if not out.empty():
				return out
	var container = upg_ui.get("_upgrades_container")
	if container == null:
		container = upg_ui.find_node("*UpgradesContainer*", true, false)
	if container == null:
		return []
	var cards := []
	for c in container.get_children():
		if c.visible and c.get("upgrade_data") != null:
			cards.append(c)
	return cards


func _export_upgrades_state(upg_ui: Node) -> Dictionary:
	var options := []
	var cards := _get_upgrade_cards(upg_ui)
	for i in range(cards.size()):
		var c = cards[i]
		var data = c.get("upgrade_data")
		options.append({
			"index": i,
			"id": str(data.get("my_id")),
			"name": tr(str(data.get("name"))),
			"tier": int(data.get("tier")) + 1,
			"desc": _extract_desc(data)
		})
	var reroll_price = upg_ui.get("_reroll_price")
	return {
		"reroll_price": int(reroll_price) if reroll_price != null else 0,
		"options": options
	}


func _act_choose_upgrade(index: int) -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "upgrade":
		return {"ok": false, "reason": "not_in_upgrade", "current_phase": det["phase"]}

	var cards := _get_upgrade_cards(det["node"])
	if index < 0 or index >= cards.size():
		return {"ok": false, "reason": "invalid_upgrade_index", "index": index, "count": cards.size()}

	var target = cards[index]
	var btn := _find_button(target, ["_button"], ["*Button*"])
	if btn == null or btn.disabled:
		return {"ok": false, "reason": "upgrade_button_unavailable"}

	var data = target.get("upgrade_data")
	var chosen_name := tr(str(data.get("name"))) if data != null else ""
	btn.emit_signal("pressed")
	return {"ok": true, "index": index, "chosen": chosen_name}


func _act_upgrade_reroll() -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "upgrade":
		return {"ok": false, "reason": "not_in_upgrade", "current_phase": det["phase"]}

	var btn := _find_button(det["node"], ["_reroll_button"], ["*RerollButton*", "*Reroll*"])
	if btn == null or btn.disabled:
		return {"ok": false, "reason": "upgrade_reroll_unavailable"}

	btn.emit_signal("pressed")
	return {"ok": true}


func _export_item_box_state(box_ui: Node) -> Dictionary:
	var data = box_ui.get("_item_data")
	if data == null:
		data = box_ui.get("item_data")
	if data == null:
		return {"empty": true}
	var rv = box_ui.get("_recycle_value")
	if rv == null:
		var item_service = get_node_or_null("/root/ItemService")
		var run_data = get_node_or_null("/root/RunData")
		if item_service != null and run_data != null and item_service.has_method("get_item_box_recycling_value"):
			var wave: int = int(run_data.get("current_wave")) if run_data.get("current_wave") != null else 1
			rv = _call_adaptive(item_service, "get_item_box_recycling_value", [wave, int(data.get("value")), 0, _is_weapon_data(data)])["value"]
	return {
		"empty": false,
		"id": str(data.get("my_id")),
		"name": tr(str(data.get("name"))),
		"tier": int(data.get("tier")) + 1,
		"recycle_value": int(rv) if rv != null else 0,
		"desc": _extract_desc(data)
	}


func _act_item_box(mode: String) -> Dictionary:
	var det := _detect_phase()
	if det["phase"] != "item_box":
		return {"ok": false, "reason": "not_in_item_box", "current_phase": det["phase"]}

	var box_node: Node = det["node"]
	var btn: BaseButton = null
	if mode == "take":
		# 兼容 DLC2 机械模块化道具：若需先二选一模组效果，自动选中第一项
		var data = box_node.get("_item_data")
		if data != null and data.get("is_meca") == true and int(box_node.get("_meca_effect_choice_selected")) == -1:
			var mbtn := _find_button(box_node, ["_meca_effect_button_0"], ["*MecaEffectButton0*"])
			if mbtn != null and mbtn.visible and not mbtn.disabled:
				mbtn.emit_signal("pressed")
		btn = _find_button(box_node, ["_take_button"], ["*TakeButton*", "*Take*"])
	else:
		btn = _find_button(box_node, ["_discard_button", "_recycle_button"], ["*DiscardButton*", "*RecycleButton*", "*Recycle*"])

	if btn == null or btn.disabled:
		return {"ok": false, "reason": "item_box_" + mode + "_button_unavailable"}

	btn.emit_signal("pressed")
	return {"ok": true, "action": mode}


# ================= 自诊断工具（场景树 + 单例方法透视） =================

func _inspect_current_scene(max_depth: int) -> Dictionary:
	var scene := get_tree().current_scene
	if scene == null:
		return {"ok": false, "error": "no_current_scene"}
	var depth_cap: int = int(clamp(max_depth, 1, 6))
	return {
		"ok": true,
		"detected_phase": _detect_phase()["phase"],
		"tree": _dump_node_tree(scene, 0, depth_cap)
	}


func _dump_node_tree(node: Node, depth: int, max_depth: int) -> Dictionary:
	var info := {
		"name": node.name,
		"class": node.get_class(),
		"script": _get_script_path(node)
	}
	if node is CanvasItem:
		info["visible"] = node.visible
	if node is BaseButton:
		info["disabled"] = node.disabled
		if node.get("text") != null:
			info["text"] = str(node.get("text"))

	if depth < max_depth:
		var children := []
		var limit := 25
		for c in node.get_children():
			if c is CanvasItem and not c.visible:
				continue
			children.append(_dump_node_tree(c, depth + 1, max_depth))
			limit -= 1
			if limit <= 0:
				break
		if not children.empty():
			info["children"] = children
	return info


func _filter_script_methods(obj: Object, keywords: Array) -> Array:
	var out := []
	if obj == null:
		return out
	for m in obj.get_method_list():
		var mn: String = m["name"]
		for kw in keywords:
			if mn.find(kw) != -1:
				var arg_sig := []
				for a in m["args"]:
					arg_sig.append("%s:%d" % [str(a.get("name", "")), int(a.get("type", 0))])
				out.append("%s(%s)" % [mn, PoolStringArray(arg_sig).join(", ")])
				break
	return out


func _inspect_singletons() -> Dictionary:
	var run_data = get_node_or_null("/root/RunData")
	var progress_data = get_node_or_null("/root/ProgressData")
	var item_service = get_node_or_null("/root/ItemService")

	var p_keys := []
	if progress_data != null and typeof(progress_data.get("data")) == TYPE_DICTIONARY:
		p_keys = progress_data.get("data").keys()

	return {
		"ok": true,
		"run_data_methods": _filter_script_methods(run_data, ["reset", "player", "char", "weapon", "diff", "zone", "elite", "item", "effect"]),
		"progress_data_methods": _filter_script_methods(progress_data, ["char", "diff", "unlock", "zone", "beat", "progress"]),
		"progress_data_keys": p_keys,
		"zones_count": item_service.get("zones").size() if (item_service != null and item_service.get("zones") is Array) else 0,
		"difficulties_count": item_service.get("difficulties").size() if (item_service != null and item_service.get("difficulties") is Array) else 0
	}
