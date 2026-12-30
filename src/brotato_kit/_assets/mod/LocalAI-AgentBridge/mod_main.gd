extends Node

const MOD_DIR := "LocalAI-AgentBridge"
const LOG_NAME := "LocalAI-AgentBridge:Main"

var mod_dir_path := ""
var extensions_dir_path := ""


func _init() -> void:
	mod_dir_path = ModLoaderMod.get_unpacked_dir().plus_file(MOD_DIR)
	extensions_dir_path = mod_dir_path.plus_file("extensions")

	# 仅需静态挂载 60Hz 移动快脑；所有 UI（商店/升级/宝箱/结算）均由 AgentBridge 动态探测
	var vanilla_move := "res://entities/units/movement_behaviors/player_movement_behavior.gd"
	var ext_move := extensions_dir_path.plus_file("entities/units/movement_behaviors/player_movement_behavior.gd")

	if ResourceLoader.exists(vanilla_move):
		var f := File.new()
		if f.file_exists(ext_move):
			ModLoaderMod.install_script_extension(ext_move)
			ModLoaderLog.info("Installed movement autopilot extension.", LOG_NAME)
		else:
			ModLoaderLog.error("Missing movement extension file: " + ext_move, LOG_NAME)
	else:
		ModLoaderLog.warning("Vanilla movement script not found at: " + vanilla_move, LOG_NAME)


func _ready() -> void:
	var root := get_tree().get_root()
	if root.get_node_or_null("AgentBridge") != null:
		return

	var bridge_path := mod_dir_path.plus_file("agent_bridge.gd")
	var bridge_script = load(bridge_path)
	if bridge_script == null or not bridge_script.can_instance():
		ModLoaderLog.error("Failed to load agent_bridge.gd: " + bridge_path, LOG_NAME)
		return

	var bridge := Node.new()
	bridge.set_script(bridge_script)
	bridge.name = "AgentBridge"
	bridge.pause_mode = Node.PAUSE_MODE_PROCESS
	root.call_deferred("add_child", bridge)
	ModLoaderLog.info("AgentBridge v0.5.7 scheduled on root.", LOG_NAME)
