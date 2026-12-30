"""Generate trait-accurate, wave-phased strategy JSONs for all 50 Brotato characters."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from brotato_kit.runner.strategy import StrategyStore, validate_strategy_schema

BASE_DIR = ROOT / "src" / "brotato_kit" / "_assets" / "strategies" / "base"
PROFILES_PATH = ROOT / "src" / "brotato_kit" / "_assets" / "strategies" / "_profiles.json"

COMMON_BAN = [
    "item_weird_ghost", "item_hourglass", "item_broken_hourglass", "item_sad_tomato",
    "item_torture", "item_peacock", "item_shackles", "item_handcuffs", "item_glass_cannon",
]

PICKUP_A = ["item_sifds_relic", "item_baby_gecko", "item_alien_tongue", "item_cute_monkey", "item_baby_elephant", "item_metal_detector", "item_starfish"]
DEFENSE_S = ["item_tardigrade", "item_leather_vest", "item_duct_tape", "item_cake", "item_potato", "item_exoskeleton", "item_cloak", "item_cape", "item_chameleon", "item_adrenaline", "item_jellyshield"]
SUSTAIN_REGEN = ["item_medikit", "item_fairy", "item_plant", "item_mushroom", "item_lemonade", "item_garden", "item_alien_worm"]
SUSTAIN_LIFESTEAL = ["item_vampire_tooth", "item_tentacle", "item_bat", "item_leech", "item_blood_leech"]
SPEED_CONDS = [
    {"id": "item_terrified_onion", "cond": "speed < 18", "tier": 3},
    {"id": "item_running_shoes", "cond": "speed < 20", "tier": 3},
    {"id": "item_wings", "cond": "speed < 24", "tier": 3},
]
ARMOR_CONDS = [
    {"id": "item_metal_plate", "cond": "speed >= 12", "tier": 3},
    {"id": "item_warrior_helmet", "cond": "speed >= 15", "tier": 3},
    {"id": "item_ghost_outfit", "cond": "armor >= 6", "tier": 2},
]


def _make_strategy(spec: Dict[str, Any]) -> Dict[str, Any]:
    cid = spec["id"]
    arch = spec["archetype"]
    start_w = spec["start_weapon"]
    wpns = spec["weapons"]
    max_w = spec.get("max_weapons", 6)
    no_heal = spec.get("no_heal", False)
    no_regen = spec.get("no_regen", False)
    no_ls = spec.get("no_lifesteal", False)
    no_armor = spec.get("no_armor", False)
    no_speed = spec.get("no_speed", False)
    no_hp = spec.get("no_hp", False)
    prefer_stat = spec.get("prefer_stationary", False)
    tree_p = spec.get("tree_priority", 0.30)
    reserves = spec.get("reserves", {"W1-4": 0, "W5-10": 0, "W11-15": 0, "W16-20": 0})
    reroll_cap = spec.get("reroll_cap", 4)

    bans = list(COMMON_BAN) + list(spec.get("extra_ban", []))
    if no_heal:
        bans += SUSTAIN_REGEN + SUSTAIN_LIFESTEAL + ["item_cute_monkey", "item_fresh_meat", "item_fruit_basket", "item_weird_food"]
    elif no_regen:
        bans += ["item_medikit", "item_fairy", "item_plant", "item_mushroom", "item_alien_worm", "item_fresh_meat"]
    if no_ls:
        bans += SUSTAIN_LIFESTEAL
    if no_armor:
        bans += ["item_metal_plate", "item_warrior_helmet", "item_leather_vest", "item_exoskeleton", "item_stone_skin", "item_barricade"]
    if no_speed:
        bans += ["item_wings", "item_running_shoes", "item_terrified_onion", "item_jetpack", "item_jet_pack", "item_beanie"]
    if no_hp:
        bans += ["item_cake", "item_potato", "item_extra_stomach", "item_padding", "item_leather_vest", "item_metal_plate", "item_warrior_helmet"] + SUSTAIN_REGEN + SUSTAIN_LIFESTEAL
    if not spec.get("allow_self_dmg", False):
        bans += ["item_blood_donation", "item_bloody_hand", "item_magma_boots"]
    if not spec.get("allow_bait", False):
        bans += ["item_bait"]
    bans = list(dict.fromkeys(bans))
    ban_set = set(bans)

    def _f(items: List[str]) -> List[str]:
        return [x for x in dict.fromkeys(items) if x not in ban_set]

    s_core = list(spec.get("s_items", []))
    a_core = list(spec.get("a_items", [])) + PICKUP_A
    sustain = [] if no_heal else (SUSTAIN_LIFESTEAL if no_regen else (SUSTAIN_REGEN if no_ls else SUSTAIN_REGEN[:4] + SUSTAIN_LIFESTEAL[:2]))
    def_items = [x for x in DEFENSE_S if x not in ban_set]

    cond_list = []
    if not no_speed:
        cond_list.extend(SPEED_CONDS)
    if not no_armor and not no_hp:
        cond_list.extend(ARMOR_CONDS)
    cond_list.extend(spec.get("extra_conds", []))
    cond_list = [c for c in cond_list if c["id"] not in ban_set]

    w_bands = {}
    for band, tgt, comb in [("W1-4", min(6, max_w), min(6, max_w)), ("W5-10", max_w, max_w), ("W11-15", max_w, max_w), ("W16-20", max_w, max_w)]:
        prio = []
        if wpns:
            prio.append({"tier": "S", "weapons": wpns[:3], "max_count": max_w, "reason": spec["weapon_reason"]})
            if len(wpns) > 3:
                prio.append({"tier": "A", "weapons": wpns[3:], "max_count": max_w, "reason": "同流派高阶/替补武器"})
        w_bands[band] = {
            "priority": prio,
            "target_total_weapons": tgt,
            "combine_threshold": comb,
            "min_gold_for_weapon_upgrade": 80 if band == "W1-4" else 140,
            "shop_order": "weapons_first_until_6" if band == "W1-4" else "items_first_after_6_weapons",
        }

    # Combat policy by archetype
    if prefer_stat:
        cp = {
            "W1-4": {"aggression": 0.35, "kite_radius": 240, "greed": 0.40, "tree_priority": 0.15, "prefer_stationary": True, "small_mob_ignore": 0.75, "mat_major_threat_limit": 4.5, "stationary_threat_limit": 3.0, "prefer_perimeter": False},
            "W5-10": {"aggression": 0.30, "kite_radius": 265, "greed": 0.35, "tree_priority": 0.12, "prefer_stationary": True, "small_mob_ignore": 0.72, "mat_major_threat_limit": 4.0, "stationary_threat_limit": 2.8, "prefer_perimeter": False},
            "W11-15": {"aggression": 0.25, "kite_radius": 295, "greed": 0.25, "tree_priority": 0.10, "prefer_stationary": True, "small_mob_ignore": 0.65, "mat_major_threat_limit": 3.2, "stationary_threat_limit": 2.4, "prefer_perimeter": False},
            "W16-20": {"aggression": 0.20, "kite_radius": 320, "greed": 0.20, "tree_priority": 0.08, "prefer_stationary": True, "small_mob_ignore": 0.60, "mat_major_threat_limit": 2.8, "stationary_threat_limit": 2.2, "prefer_perimeter": False},
            "high_pressure_override": {"waves": [15, 20], "prefer_stationary": False, "kite_radius": 330, "greed": 0.20},
        }
    elif arch == "bull":
        cp = {
            "W1-4": {"aggression": 0.80, "kite_radius": 130, "greed": 0.60, "tree_priority": 0.25, "prefer_stationary": False, "small_mob_ignore": 0.85, "mat_major_threat_limit": 7.0, "stationary_threat_limit": 3.5, "prefer_perimeter": False},
            "W5-10": {"aggression": 0.75, "kite_radius": 150, "greed": 0.50, "tree_priority": 0.20, "prefer_stationary": False, "small_mob_ignore": 0.80, "mat_major_threat_limit": 6.0, "stationary_threat_limit": 3.0, "prefer_perimeter": False},
            "W11-15": {"aggression": 0.65, "kite_radius": 185, "greed": 0.35, "tree_priority": 0.10, "prefer_stationary": False, "small_mob_ignore": 0.70, "mat_major_threat_limit": 4.5, "stationary_threat_limit": 2.5, "prefer_perimeter": False},
            "W16-20": {"aggression": 0.55, "kite_radius": 210, "greed": 0.25, "tree_priority": 0.08, "prefer_stationary": False, "small_mob_ignore": 0.65, "mat_major_threat_limit": 3.5, "stationary_threat_limit": 2.2, "prefer_perimeter": False},
            "high_pressure_override": {"waves": [15, 20], "kite_radius": 230, "greed": 0.20},
        }
    elif no_hp:
        cp = {
            "W1-4": {"aggression": 0.25, "kite_radius": 330, "greed": 0.35, "tree_priority": 0.15, "prefer_stationary": False, "small_mob_ignore": 0.25, "mat_major_threat_limit": 2.0, "stationary_threat_limit": 1.5, "prefer_perimeter": True},
            "W5-10": {"aggression": 0.20, "kite_radius": 350, "greed": 0.30, "tree_priority": 0.10, "prefer_stationary": False, "small_mob_ignore": 0.20, "mat_major_threat_limit": 1.8, "stationary_threat_limit": 1.2, "prefer_perimeter": True},
            "W11-15": {"aggression": 0.15, "kite_radius": 370, "greed": 0.20, "tree_priority": 0.05, "prefer_stationary": False, "small_mob_ignore": 0.15, "mat_major_threat_limit": 1.5, "stationary_threat_limit": 1.0, "prefer_perimeter": True},
            "W16-20": {"aggression": 0.10, "kite_radius": 390, "greed": 0.15, "tree_priority": 0.05, "prefer_stationary": False, "small_mob_ignore": 0.10, "mat_major_threat_limit": 1.2, "stationary_threat_limit": 1.0, "prefer_perimeter": True},
            "high_pressure_override": {"waves": [9, 11, 12, 14, 15, 17, 18, 20], "kite_radius": 400, "greed": 0.15},
        }
    elif arch == "melee":
        cp = {
            "W1-4": {"aggression": 0.70, "kite_radius": 185, "greed": 0.65, "tree_priority": tree_p, "prefer_stationary": False, "small_mob_ignore": 0.80, "mat_major_threat_limit": 5.5, "stationary_threat_limit": 3.0, "prefer_perimeter": False},
            "W5-10": {"aggression": 0.65, "kite_radius": 205, "greed": 0.55, "tree_priority": min(tree_p, 0.25), "prefer_stationary": False, "small_mob_ignore": 0.75, "mat_major_threat_limit": 4.8, "stationary_threat_limit": 2.6, "prefer_perimeter": False},
            "W11-15": {"aggression": 0.50, "kite_radius": 250, "greed": 0.40, "tree_priority": min(tree_p, 0.12), "prefer_stationary": False, "small_mob_ignore": 0.65, "mat_major_threat_limit": 3.8, "stationary_threat_limit": 2.2, "prefer_perimeter": False},
            "W16-20": {"aggression": 0.40, "kite_radius": 285, "greed": 0.30, "tree_priority": min(tree_p, 0.08), "prefer_stationary": False, "small_mob_ignore": 0.60, "mat_major_threat_limit": 3.0, "stationary_threat_limit": 2.0, "prefer_perimeter": False},
            "high_pressure_override": {"waves": [9, 11, 12, 14, 15, 17, 18, 20], "kite_radius": 300, "greed": 0.25},
        }
    else:
        cp = {
            "W1-4": {"aggression": 0.45, "kite_radius": 270, "greed": 0.65, "tree_priority": tree_p, "prefer_stationary": False, "small_mob_ignore": 0.78, "mat_major_threat_limit": 5.5, "stationary_threat_limit": 3.0, "prefer_perimeter": False},
            "W5-10": {"aggression": 0.40, "kite_radius": 295, "greed": 0.55, "tree_priority": min(tree_p, 0.25), "prefer_stationary": False, "small_mob_ignore": 0.75, "mat_major_threat_limit": 4.8, "stationary_threat_limit": 2.6, "prefer_perimeter": False},
            "W11-15": {"aggression": 0.30, "kite_radius": 330, "greed": 0.40, "tree_priority": min(tree_p, 0.12), "prefer_stationary": False, "small_mob_ignore": 0.68, "mat_major_threat_limit": 3.8, "stationary_threat_limit": 2.2, "prefer_perimeter": False},
            "W16-20": {"aggression": 0.25, "kite_radius": 355, "greed": 0.25, "tree_priority": min(tree_p, 0.08), "prefer_stationary": False, "small_mob_ignore": 0.62, "mat_major_threat_limit": 3.0, "stationary_threat_limit": 2.0, "prefer_perimeter": False},
            "high_pressure_override": {"waves": [9, 11, 12, 14, 15, 17, 18, 20], "kite_radius": 360, "greed": 0.25},
        }

    up_early = spec["up_early"]
    up_mid = spec["up_mid"]
    up_late = spec["up_late"]

    return {
        "character_id": cid,
        "name": spec["name"],
        "traits": {
            "positives": spec["positives"],
            "negatives": spec["negatives"],
            "core_plan": spec["core_plan"],
        },
        "economy_rule": {
            "mode": spec.get("economy_mode", "balanced_spend"),
            "target_gold_reserve_by_wave": reserves,
            "free_reroll_cap_by_wave": {"W1-4": reroll_cap, "W5-10": reroll_cap, "W11-15": reroll_cap, "W16-20": reroll_cap},
        },
        "weapon_priority_by_wave": {
            "starting_weapon": start_w,
            **w_bands,
        },
        "item_priority_by_wave": {
            "global_ban": bans,
            "W1-4": {"S_must_buy": _f(s_core + def_items[:5]), "A_strong": _f(a_core + sustain[:3]), "B_conditional": cond_list},
            "W5-10": {"S_must_buy": _f(s_core + def_items[:8] + sustain[:4]), "A_strong": _f(a_core), "B_conditional": cond_list},
            "W11-15": {"S_must_buy": _f(s_core + def_items + sustain), "A_strong": _f(a_core), "B_conditional": cond_list},
            "W16-20": {"S_must_buy": _f(s_core + def_items + sustain), "A_strong": _f(a_core), "B_conditional": cond_list},
        },
        "upgrade_stat_priority_by_wave": {
            "W1-4": {"order": up_early, "targets": spec.get("targets_early", {"stat_max_hp": 32, "stat_armor": 5, "stat_speed": 10})},
            "W5-10": {"order": up_mid, "targets": spec.get("targets_mid", {"stat_max_hp": 60, "stat_armor": 12, "stat_dodge": 35, "stat_speed": 16})},
            "W11-15": {"order": up_late, "targets": spec.get("targets_late", {"stat_max_hp": 85, "stat_armor": 18, "stat_dodge": 50, "stat_speed": 20})},
            "W16-20": {"order": up_late, "targets": spec.get("targets_final", {"stat_max_hp": 105, "stat_armor": 22, "stat_dodge": 60, "stat_speed": 22})},
        },
        "combat_policy_by_wave": cp,
    }


CHARACTER_SPECS: List[Dict[str, Any]] = [
    {
        "id": "character_well_rounded", "name": "Well Rounded (全能者)", "archetype": "ranged",
        "positives": ["最大生命值 +5", "速度 +5%", "收获 +8"], "negatives": ["无明显负面词条"],
        "core_plan": "全能均衡模板，以冲锋枪/弹弓稳定发育，W5 前凑满 6 把同流派武器，W10 前补足血量/护甲/吸血/闪避稳步通杀。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_double_barrel_shotgun", "weapon_slingshot", "weapon_revolver", "weapon_minigun"],
        "weapon_reason": "冲锋枪与霰弹枪高射速清怪、完美吃吸血与远程伤害",
        "s_items": ["item_bandana", "item_ricochet", "item_coffee", "item_lens", "item_vigilante_ring"],
        "a_items": ["item_tree", "item_bag", "item_coupon", "item_sunglasses"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_harvesting", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_lifesteal", "stat_attack_speed", "stat_dodge"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_brawler", "name": "Brawler (斗士)", "archetype": "melee",
        "positives": ["徒手武器攻速 +50%", "初始 1 把拳头", "闪避 +15%"], "negatives": ["范围 -50", "远程伤害 -50"],
        "core_plan": "纯徒手近战（拳头/利爪/动力拳），利用 +50% 徒手攻速和 +15% 闪避快速成型，堆近战伤害、最大生命、护甲与满 60% 闪避。",
        "start_weapon": "weapon_fist_1", "weapons": ["weapon_fist", "weapon_claw", "weapon_power_fist", "weapon_flaming_brass_knuckles"],
        "weapon_reason": "吃满 +50% 徒手攻速与徒手羁绊闪避加成",
        "s_items": ["item_boxing_glove", "item_power_generator", "item_retromation_hoodie", "item_warrior_helmet"],
        "a_items": ["item_coffee", "item_adrenaline", "item_heavy_bullets"],
        "up_early": ["stat_melee_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_attack_speed"],
        "up_mid": ["stat_melee_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_speed"],
        "up_late": ["stat_dodge", "stat_max_hp", "stat_armor", "stat_melee_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_crazy", "name": "Crazy (狂人)", "archetype": "melee",
        "positives": ["精准武器范围 +100", "攻速 +25%", "初始 1 把小刀"], "negatives": ["闪避 -30%", "工程学 -10", "远程伤害 -10"],
        "core_plan": "精准暴击近战（手里剑/小刀/闪电匕首/盗贼匕首），因闪避 -30% 放弃闪避，主堆护甲 + 最大生命 + 暴击 + 近战伤害 + 吸血。",
        "start_weapon": "weapon_knife_1", "weapons": ["weapon_shuriken", "weapon_knife", "weapon_lightning_shiv", "weapon_thief_dagger"],
        "weapon_reason": "吃满精准武器 +100 范围与高暴击倍率，手里剑暴击弹射清群极强",
        "s_items": ["item_hunting_trophy", "item_tentacle", "item_sunglasses", "item_giant_belt", "item_warrior_helmet"],
        "a_items": ["item_coffee", "item_glasses", "item_clover"],
        "extra_ban": ["item_ghost_outfit", "item_cloak", "item_cape"],
        "up_early": ["stat_melee_damage", "stat_crit_chance", "stat_max_hp", "stat_armor", "stat_attack_speed"],
        "up_mid": ["stat_crit_chance", "stat_melee_damage", "stat_max_hp", "stat_armor", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_crit_chance", "stat_melee_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_ranger", "name": "Ranger (游侠)", "archetype": "ranged",
        "positives": ["范围 +50", "初始手枪", "远程伤害属性修正 +50%"], "negatives": ["无法装备近战武器", "最大生命值修正 -25%"],
        "core_plan": "纯远程爆发流（冲锋枪/霰弹枪/左轮/加特林），远程伤害收益 +50% 极高，因血量修正 -25% 需重点补足闪避、护甲与缓步动物防暴毙。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_double_barrel_shotgun", "weapon_revolver", "weapon_minigun", "weapon_sniper_gun"],
        "weapon_reason": "吃满 +50% 远程伤害修正，冲锋枪+霰弹枪兼顾清群与单体",
        "s_items": ["item_bandana", "item_ricochet", "item_baby_with_a_beard", "item_pumpkin", "item_glasses"],
        "a_items": ["item_coffee", "item_sunglasses", "item_vigilante_ring"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_max_hp", "stat_dodge", "stat_lifesteal"],
        "up_mid": ["stat_ranged_damage", "stat_dodge", "stat_max_hp", "stat_armor", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_dodge", "stat_max_hp", "stat_armor", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_mage", "name": "Mage (法师)", "archetype": "elemental",
        "positives": ["元素伤害修正 +25%", "初始 1 条蛇 + 1 根惊恐香肠"], "negatives": ["近战/远程伤害修正 -100%", "工程学修正 -50%"],
        "core_plan": "元素灼烧扩散流（电击枪/冰锥/魔杖/喷火器/火球），靠初始蛇+香肠扩散灼烧，主堆元素伤害、攻速、百分比伤害与五维防御。",
        "start_weapon": "weapon_taser_1", "weapons": ["weapon_taser", "weapon_icicle", "weapon_wand", "weapon_flamethrower", "weapon_fireball"],
        "weapon_reason": "纯元素武器完美吃 +25% 元素修正与蛇的灼烧扩散",
        "s_items": ["item_snake", "item_scared_sausage", "item_eye_surgery", "item_greek_fire", "item_strange_book", "item_bandana"],
        "a_items": ["item_coffee", "item_cyberball", "item_glasses"],
        "up_early": ["stat_elemental_damage", "stat_attack_speed", "stat_max_hp", "stat_armor", "stat_speed"],
        "up_mid": ["stat_elemental_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_percent_damage"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_elemental_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_chunky", "name": "Chunky (大壮)", "archetype": "melee",
        "positives": ["最大生命修正 +25%", "每 3 最大生命 +1% 伤害", "消耗品回血 +3"], "negatives": ["生命窃取 -100%", "再生/闪避修正 -50%", "移速修正 -100%"],
        "core_plan": "纯堆最大生命值与消耗品回血流（砍刀/修枝剪/后期土豆发射器），放弃移速与吸血，用超高血量+护甲+果园/柠檬水硬扛通杀。",
        "start_weapon": "weapon_chopper_1", "weapons": ["weapon_chopper", "weapon_pruner", "weapon_potato_thrower"],
        "weapon_reason": "砍刀与土豆发射器均直接按最大生命值缩放，修枝剪产果子补消耗品回血",
        "no_lifesteal": True, "no_speed": True,
        "s_items": ["item_extra_stomach", "item_lemonade", "item_weird_food", "item_garden", "item_padding", "item_spicy_sauce"],
        "a_items": ["item_tree", "item_fruit_basket", "item_piggy_bank", "item_tractor"],
        "up_early": ["stat_max_hp", "stat_melee_damage", "stat_armor", "stat_harvesting", "stat_luck"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_melee_damage", "stat_attack_speed", "stat_luck"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_attack_speed", "stat_melee_damage", "stat_luck"],
    },
    {
        "id": "character_old", "name": "Old (老叟)", "archetype": "ranged",
        "positives": ["敌人移速 -25%", "收获 +10", "地图缩小 33%", "敌人数量 -10%"], "negatives": ["自身速度 -10%"],
        "core_plan": "小地图慢怪环境极利好霰弹枪/扳手/冲锋枪，前期补正移速至 10%+，稳堆输出与护甲血量即可轻松过关。",
        "start_weapon": "weapon_double_barrel_shotgun_1", "weapons": ["weapon_double_barrel_shotgun", "weapon_smg", "weapon_wrench", "weapon_slingshot"],
        "weapon_reason": "小地图配慢怪让霰弹枪/冲锋枪命中率与覆盖率极高",
        "s_items": ["item_bandana", "item_snail", "item_wings", "item_running_shoes", "item_coffee"],
        "a_items": ["item_tree", "item_turret", "item_pocket_factory"],
        "up_early": ["stat_ranged_damage", "stat_speed", "stat_harvesting", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_speed", "stat_lifesteal", "stat_dodge"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_speed", "stat_percent_damage"],
    },
    {
        "id": "character_lucky", "name": "Lucky (幸运星)", "archetype": "ranged",
        "positives": ["幸运 +100", "幸运修正 +25%", "捡材料 75% 概率造成幸运缩放伤害"], "negatives": ["攻速 -60%", "经验获取 -50%"],
        "core_plan": "幸运捡钱输出流（弹弓/鲁特琴/修枝剪），必买小象、电子球、吸钱道具与幸运道具，靠捡材料触发高频弹射伤害清屏。",
        "start_weapon": "weapon_slingshot_1", "weapons": ["weapon_slingshot", "weapon_lute", "weapon_pruner", "weapon_stick"],
        "weapon_reason": "弹弓弹射与鲁特琴幸运缩放完美弥补 -60% 攻速",
        "s_items": ["item_baby_elephant", "item_cyberball", "item_sifds_relic", "item_baby_gecko", "item_alien_tongue", "item_clover", "item_lucky_charm", "item_pearl"],
        "a_items": ["item_tree", "item_metal_detector", "item_starfish", "item_cute_monkey", "item_piggy_bank"],
        "up_early": ["stat_luck", "stat_max_hp", "stat_speed", "stat_armor", "stat_ranged_damage"],
        "up_mid": ["stat_luck", "stat_max_hp", "stat_armor", "stat_dodge", "stat_speed", "stat_hp_regeneration"],
        "up_late": ["stat_luck", "stat_max_hp", "stat_dodge", "stat_armor", "stat_speed", "stat_percent_damage"],
    },
    {
        "id": "character_mutant", "name": "Mutant (变种人)", "archetype": "ranged",
        "positives": ["升级所需经验 -66%（超高升级频率）"], "negatives": ["商店道具与武器价格 +50%"],
        "core_plan": "超高频升级属性流：商店贵 50% 所以只买核心武器与极高性价比 S 级道具，靠每波大量升级强化直接把面板拉爆。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_double_barrel_shotgun", "weapon_revolver", "weapon_slingshot", "weapon_minigun"],
        "weapon_reason": "冲锋枪/霰弹枪吃满高频升级堆出的远程伤害与攻速",
        "s_items": ["item_coupon", "item_bandana", "item_ricochet", "item_vigilante_ring", "item_scarf"],
        "a_items": ["item_coffee", "item_tree", "item_bag"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_harvesting", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_percent_damage"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_generalist", "name": "Generalist (通才)", "archetype": "hybrid",
        "positives": ["每 1 远程伤害 +2 近战伤害", "每 2 近战伤害 +1 远程伤害"], "negatives": ["最多装备 3 近战 + 3 远程武器"],
        "core_plan": "3 仙人掌棍/长矛 + 3 霰弹枪/弹弓混伤互拐流，优先堆远程与近战伤害触发双向加成，兼顾清群与防御。",
        "start_weapon": "weapon_double_barrel_shotgun_1", "weapons": ["weapon_double_barrel_shotgun", "weapon_slingshot", "weapon_smg", "weapon_spear", "weapon_cacti_club", "weapon_stick"],
        "weapon_reason": "3 远程配 3 近战吃满双向伤害转化",
        "s_items": ["item_bandana", "item_coffee", "item_ricochet", "item_boxing_glove", "item_vigilante_ring"],
        "a_items": ["item_tree", "item_sunglasses", "item_heavy_bullets"],
        "up_early": ["stat_ranged_damage", "stat_melee_damage", "stat_attack_speed", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_ranged_damage", "stat_melee_damage", "stat_max_hp", "stat_armor", "stat_lifesteal", "stat_dodge"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_melee_damage", "stat_speed"],
    },
    {
        "id": "character_loud", "name": "Loud (大嗓门)", "archetype": "ranged",
        "positives": ["伤害 +30%", "敌人数量 +50%（海量经济与经验）"], "negatives": ["每波结束收获 -3"],
        "core_plan": "高怪量刷钱流（冲锋枪/霰弹枪/盗贼匕首），必须前期拉满贯穿/弹射清群火力，靠海量怪物滚雪球直接碾压。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_double_barrel_shotgun", "weapon_slingshot", "weapon_revolver", "weapon_minigun"],
        "weapon_reason": "高射速配贯穿/弹射把 +50% 怪群转化为巨额经济",
        "s_items": ["item_bandana", "item_ricochet", "item_gentle_alien", "item_mouse", "item_baby_with_a_beard", "item_coffee"],
        "a_items": ["item_hunting_trophy", "item_vigilante_ring", "item_metal_detector"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_max_hp", "stat_lifesteal", "stat_armor"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_lifesteal", "stat_dodge", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_multitasker", "name": "Multitasker (多面手)", "archetype": "melee",
        "positives": ["伤害 +20%", "可装备最多 12 把武器"], "negatives": ["每拥有 1 把武器伤害 -5%"],
        "core_plan": "12 把木棍无脑滚雪球：每把木棍自带原始羁绊与同武器固定近战伤害加成，12 把木棍指数级碾压 -5% 伤害惩罚。",
        "start_weapon": "weapon_stick_1", "weapons": ["weapon_stick"], "max_weapons": 12,
        "weapon_reason": "12 把木棍互相提供巨额固定近战伤害，完全无视武器数量惩罚",
        "s_items": ["item_coffee", "item_warrior_helmet", "item_retromation_hoodie", "item_boxing_glove", "item_vigilante_ring"],
        "a_items": ["item_tree", "item_coupon", "item_sunglasses"],
        "up_early": ["stat_percent_damage", "stat_attack_speed", "stat_max_hp", "stat_armor", "stat_melee_damage"],
        "up_mid": ["stat_percent_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_attack_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_attack_speed", "stat_speed"],
    },
    {
        "id": "character_wildling", "name": "Wildling (野人)", "archetype": "melee",
        "positives": ["原始武器吸血 +30%", "初始 1 把木棍"], "negatives": ["无法装备高于 2 阶（蓝色）的武器"],
        "core_plan": "纯原始武器（6 把 T2 木棍/长矛/弹弓），自带 30% 吸血续航无忧，将省下的合成资金全部投入属性道具堆爆面板。",
        "start_weapon": "weapon_stick_1", "weapons": ["weapon_stick", "weapon_spear", "weapon_slingshot"],
        "weapon_reason": "吃满原始武器 +30% 吸血，T2 木棍/弹弓性价比极高",
        "s_items": ["item_coffee", "item_vigilante_ring", "item_retromation_hoodie", "item_bandana", "item_power_generator"],
        "a_items": ["item_tree", "item_sunglasses", "item_warrior_helmet"],
        "up_early": ["stat_melee_damage", "stat_attack_speed", "stat_percent_damage", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_melee_damage", "stat_percent_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_attack_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_melee_damage", "stat_speed"],
    },
    {
        "id": "character_gladiator", "name": "Gladiator (角斗士)", "archetype": "melee",
        "positives": ["每多 1 种不同武器攻速 +20%", "近战伤害 +5"], "negatives": ["无法装备远程武器", "攻速 -40%", "幸运 -30"],
        "core_plan": "6 把不同近战武器（长矛/剑/幽灵斧/仙人掌棍/拳头/小刀）换取净 +80% 攻速，主堆近战伤害、血量、护甲与吸血。",
        "start_weapon": "weapon_spear_1", "weapons": ["weapon_spear", "weapon_sword", "weapon_ghost_axe", "weapon_cacti_club", "weapon_fist", "weapon_knife"],
        "weapon_reason": "6 种不同近战武器吃满 +120% 攻速加成",
        "s_items": ["item_boxing_glove", "item_warrior_helmet", "item_vigilante_ring", "item_tentacle", "item_retromation_hoodie"],
        "a_items": ["item_coffee", "item_tree", "item_sunglasses"],
        "up_early": ["stat_melee_damage", "stat_max_hp", "stat_armor", "stat_lifesteal", "stat_speed"],
        "up_mid": ["stat_melee_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_percent_damage"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_melee_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_saver", "name": "Saver (守财奴)", "archetype": "ranged",
        "positives": ["收获 +15", "每拥有 25 材料伤害 +1%", "初始 1 个存钱罐"], "negatives": ["商店物品与武器价格 +50%"],
        "core_plan": "存钱罐滚雪球流（长矛/冲锋枪/盗贼匕首）：W1-4 凑齐核心武器后每波高额留钱吃存钱罐 +20% 复利与每 25 金 +1% 伤害，配合护垫直接无敌。",
        "start_weapon": "weapon_spear_1", "weapons": ["weapon_spear", "weapon_smg", "weapon_thief_dagger", "weapon_slingshot"],
        "weapon_reason": "高基础伤长矛/冲锋枪完美放大留钱带来的巨额百分比伤害",
        "economy_mode": "compound_interest_saver",
        "reserves": {"W1-4": 60, "W5-10": 260, "W11-15": 650, "W16-20": 950},
        "s_items": ["item_padding", "item_piggy_bank", "item_coupon", "item_crown", "item_bag", "item_recycling_machine"],
        "a_items": ["item_tree", "item_coffee", "item_bandana"],
        "up_early": ["stat_harvesting", "stat_melee_damage", "stat_attack_speed", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_attack_speed", "stat_melee_damage", "stat_hp_regeneration"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_attack_speed", "stat_speed", "stat_hp_regeneration"],
    },
    {
        "id": "character_sick", "name": "Sick (病号)", "archetype": "ranged",
        "positives": ["最大生命 +12", "生命窃取 +25%"], "negatives": ["每秒扣 1 点血", "生命再生 -100"],
        "core_plan": "高频攻击吸血对冲扣血（冲锋枪/医疗枪/弹弓），严禁买再生道具，依靠高攻速 + 25% 吸血稳血线并补护甲闪避。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_medical_gun", "weapon_slingshot", "weapon_double_barrel_shotgun"],
        "weapon_reason": "极高攻击频率确保每帧稳定吸血抵消每秒掉血",
        "no_regen": True,
        "s_items": ["item_bandana", "item_ricochet", "item_vampire_tooth", "item_tentacle", "item_coffee"],
        "a_items": ["item_sunglasses", "item_vigilante_ring", "item_tree"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_max_hp", "stat_armor", "stat_lifesteal"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_attack_speed", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_farmer", "name": "Farmer (农夫)", "archetype": "melee",
        "positives": ["收获 +20", "每波收获额外 +3%", "满血吃消耗品 +1 收获"], "negatives": ["怪物掉落材料 -50%"],
        "core_plan": "修枝剪+花园满血吃果滚雪球流：尽量保持满血吃掉所有果子疯狂叠收获，W10 后用海量收获经济直接买满防御与输出。",
        "start_weapon": "weapon_pruner_1", "weapons": ["weapon_pruner", "weapon_spear", "weapon_sickle", "weapon_stick"],
        "weapon_reason": "修枝剪直接种出大量花园，配合农夫词条把收获滚到数千",
        "s_items": ["item_garden", "item_crown", "item_fertilizer", "item_tractor", "item_improved_tools", "item_lemonade", "item_spicy_sauce"],
        "a_items": ["item_tree", "item_lumberjack_shirt", "item_fruit_basket", "item_bag"],
        "up_early": ["stat_harvesting", "stat_max_hp", "stat_melee_damage", "stat_armor", "stat_speed"],
        "up_mid": ["stat_harvesting", "stat_max_hp", "stat_armor", "stat_dodge", "stat_melee_damage", "stat_hp_regeneration"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_melee_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_ghost", "name": "Ghost (幽灵)", "archetype": "melee",
        "positives": ["虚灵武器伤害 +10", "闪避 +30%", "闪避上限提升至 90%"], "negatives": ["护甲 -100（护甲无意义）"],
        "core_plan": "全虚灵武器（幽灵燧石/幽灵斧/幽灵权杖）叠加永久属性 + 必堆满 90% 闪避与超高 Max HP，彻底放弃护甲道具。",
        "start_weapon": "weapon_ghost_flint_1", "weapons": ["weapon_ghost_flint", "weapon_ghost_axe", "weapon_ghost_scepter"],
        "weapon_reason": "虚灵武器吃 +10 伤害并击杀永久叠加攻速/伤害/血量",
        "no_armor": True,
        "s_items": ["item_ghost_outfit", "item_retromation_hoodie", "item_cloak", "item_cape", "item_chameleon", "item_adrenaline", "item_tardigrade", "item_estys_couch"],
        "a_items": ["item_coffee", "item_wings", "item_running_shoes", "item_extra_stomach"],
        "up_early": ["stat_dodge", "stat_max_hp", "stat_attack_speed", "stat_melee_damage", "stat_speed"],
        "up_mid": ["stat_dodge", "stat_max_hp", "stat_hp_regeneration", "stat_lifesteal", "stat_percent_damage", "stat_speed"],
        "up_late": ["stat_dodge", "stat_max_hp", "stat_hp_regeneration", "stat_percent_damage", "stat_speed"],
        "targets_mid": {"stat_dodge": 75, "stat_max_hp": 70, "stat_speed": 20},
        "targets_late": {"stat_dodge": 90, "stat_max_hp": 100, "stat_speed": 25},
        "targets_final": {"stat_dodge": 90, "stat_max_hp": 130, "stat_speed": 28},
    },
    {
        "id": "character_speedy", "name": "Speedy (飞毛腿)", "archetype": "melee",
        "positives": ["速度 +30%", "每 2% 速度 +1 近战伤害"], "negatives": ["站立不动时护甲 -100", "基础护甲 -3"],
        "core_plan": "永不停步高移速近战（手里剑/骑枪/长矛），堆爆速度同步转化为近战伤害与发电机百分比伤害，战斗中严禁站桩。",
        "start_weapon": "weapon_shuriken_1", "weapons": ["weapon_shuriken", "weapon_jousting_lance", "weapon_spear", "weapon_sword"],
        "weapon_reason": "骑枪与手里剑完美利用高移速与移速转近战伤害",
        "s_items": ["item_power_generator", "item_wings", "item_running_shoes", "item_jetpack", "item_jet_pack", "item_terrified_onion", "item_coffee"],
        "a_items": ["item_adrenaline", "item_beanie", "item_hunting_trophy"],
        "extra_ban": ["item_statue", "item_barricade", "item_estys_couch"],
        "up_early": ["stat_speed", "stat_armor", "stat_max_hp", "stat_melee_damage", "stat_crit_chance"],
        "up_mid": ["stat_speed", "stat_armor", "stat_max_hp", "stat_dodge", "stat_lifesteal", "stat_attack_speed"],
        "up_late": ["stat_speed", "stat_armor", "stat_max_hp", "stat_dodge", "stat_percent_damage", "stat_attack_speed"],
        "targets_mid": {"stat_speed": 50, "stat_armor": 12, "stat_max_hp": 55, "stat_dodge": 35},
        "targets_late": {"stat_speed": 70, "stat_armor": 18, "stat_max_hp": 80, "stat_dodge": 50},
    },
    {
        "id": "character_engineer", "name": "Engineer (工程师)", "archetype": "engineering",
        "positives": ["工程学 +10", "工程学修正 +25%", "初始 1 把扳手", "建筑紧密生成"], "negatives": ["伤害属性修正 -50%"],
        "core_plan": "纯扳手+螺丝刀工程堡垒流，所有炮台集中生成形成超高密度火力网；完全不点百分比伤害，主堆工程学与五维防御。",
        "start_weapon": "weapon_wrench_1", "weapons": ["weapon_wrench", "weapon_screwdriver"],
        "weapon_reason": "炮台与地雷不受 -50% 伤害惩罚且享受 +25% 工程学修正与密集部署",
        "s_items": ["item_improved_tools", "item_pocket_factory", "item_turret", "item_turret_healing", "item_medical_turret", "item_turret_laser", "item_turret_flame", "item_landmines", "item_toolbox", "item_cog", "item_wandering_bot"],
        "a_items": ["item_tree", "item_lumberjack_shirt", "item_garden", "item_tyler"],
        "up_early": ["stat_engineering", "stat_max_hp", "stat_armor", "stat_harvesting", "stat_speed"],
        "up_mid": ["stat_engineering", "stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_engineering", "stat_hp_regeneration", "stat_speed"],
    },
    {
        "id": "character_explorer", "name": "Explorer (探险家)", "archetype": "engineering",
        "positives": ["生成更多树木", "初始伐木工衬衫", "速度 +10%", "拾取范围 +50%"], "negatives": ["地图扩大 33%", "怪量 +25%", "怪移速 +10%", "掉钱 -50%", "伤害 -40%"],
        "core_plan": "砍树+口袋工厂工程流（扳手/螺丝刀/木棍）：高砍树权重（tree_priority=0.75）配合伐木工衬衫一击秒树，靠口袋工厂刷满炮台无视 -40% 伤害。",
        "start_weapon": "weapon_wrench_1", "weapons": ["weapon_wrench", "weapon_screwdriver", "weapon_stick"],
        "weapon_reason": "炮台无视 -40% 伤害，配合海量树木+口袋工厂铺满地图",
        "tree_priority": 0.75,
        "s_items": ["item_pocket_factory", "item_tree", "item_bag", "item_turret", "item_improved_tools", "item_landmines", "item_lemonade", "item_garden"],
        "a_items": ["item_toolbox", "item_cog", "item_recycling_machine", "item_compass"],
        "up_early": ["stat_engineering", "stat_max_hp", "stat_armor", "stat_speed", "stat_harvesting"],
        "up_mid": ["stat_engineering", "stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_engineering", "stat_hp_regeneration", "stat_speed"],
    },
    {
        "id": "character_doctor", "name": "Doctor (医生)", "archetype": "ranged",
        "positives": ["医疗武器攻速 +200%", "再生 +5 且再生修正 +100%", "收获 +5"], "negatives": ["攻速 -100%", "护甲修正 -50%"],
        "core_plan": "纯医疗武器（医疗枪/剪刀/圆锯）吃满 +200% 医疗攻速与 +100% 再生修正，超高回血量站撸清屏，重点补最大生命、闪避与固定护甲。",
        "start_weapon": "weapon_medical_gun_1", "weapons": ["weapon_medical_gun", "weapon_scissors", "weapon_circular_saw"],
        "weapon_reason": "医疗标签抵消 -100% 攻速并净赚 +100% 攻速，自带吸血配双倍再生永动机",
        "s_items": ["item_medikit", "item_fairy", "item_bandana", "item_ricochet", "item_plant", "item_mushroom", "item_alien_worm"],
        "a_items": ["item_vigilante_ring", "item_tree", "item_sad_tomato"],
        "up_early": ["stat_ranged_damage", "stat_hp_regeneration", "stat_max_hp", "stat_harvesting", "stat_speed"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_dodge", "stat_hp_regeneration", "stat_armor", "stat_percent_damage"],
        "up_late": ["stat_max_hp", "stat_dodge", "stat_armor", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_hunter", "name": "Hunter (猎人)", "archetype": "ranged",
        "positives": ["范围 +100", "每 10 范围 +1% 伤害", "暴击率修正 +25%"], "negatives": ["收获修正 -100%", "最大生命修正 -33%"],
        "core_plan": "高范围暴击狙击流（十字弓/狙击枪/手里剑），主堆范围（直接转伤害）、暴击率与闪避，因血量修正 -33% 必拿缓步动物与满闪避保命。",
        "start_weapon": "weapon_crossbow_1", "weapons": ["weapon_crossbow", "weapon_sniper_gun", "weapon_shuriken", "weapon_revolver"],
        "weapon_reason": "十字弓与狙击枪范围缩放+高暴击完美契合猎人词条",
        "s_items": ["item_glasses", "item_sunglasses", "item_hunting_trophy", "item_tentacle", "item_bandana", "item_giant_belt", "item_lens"],
        "a_items": ["item_coffee", "item_ricochet", "item_vigilante_ring"],
        "extra_ban": ["item_fertilizer", "item_tractor", "item_crown"],
        "up_early": ["stat_range", "stat_crit_chance", "stat_ranged_damage", "stat_attack_speed", "stat_dodge"],
        "up_mid": ["stat_range", "stat_crit_chance", "stat_dodge", "stat_max_hp", "stat_armor", "stat_speed"],
        "up_late": ["stat_dodge", "stat_max_hp", "stat_armor", "stat_range", "stat_crit_chance", "stat_speed"],
    },
    {
        "id": "character_artificer", "name": "Artificer (技工)", "archetype": "ranged",
        "positives": ["爆炸伤害 +175%", "每 1 元素伤害 +4% 爆炸范围", "工具武器伤害 +100%"], "negatives": ["百分比伤害 -100%", "护甲修正 -50%"],
        "core_plan": "全屏爆炸流（粉碎机/木板/火箭筒/核弹发射器），必买炸药、塑料炸药与辣酱，堆元素伤害放大爆炸范围，用满闪避与高血量弥补护甲减半。",
        "start_weapon": "weapon_shredder_1", "weapons": ["weapon_shredder", "weapon_plank", "weapon_rocket_launcher", "weapon_nuclear_launcher", "weapon_sticky_grenade"],
        "weapon_reason": "爆炸与工具武器直接吃 +175% 爆炸伤与 +100% 工具伤",
        "s_items": ["item_dynamite", "item_plastic_explosive", "item_spicy_sauce", "item_bandana", "item_ricochet", "item_landmines"],
        "a_items": ["item_coffee", "item_garden", "item_weird_food"],
        "up_early": ["stat_ranged_damage", "stat_elemental_damage", "stat_attack_speed", "stat_max_hp", "stat_dodge"],
        "up_mid": ["stat_elemental_damage", "stat_max_hp", "stat_dodge", "stat_ranged_damage", "stat_armor", "stat_hp_regeneration"],
        "up_late": ["stat_dodge", "stat_max_hp", "stat_armor", "stat_elemental_damage", "stat_attack_speed", "stat_speed"],
    },
    {
        "id": "character_arms_dealer", "name": "Arms Dealer (军火商)", "archetype": "arms_dealer",
        "positives": ["武器价格 -95%", "收获 +30", "伤害修正 +33%", "初始危险兔子", "商店必出至少 1 把武器"], "negatives": ["进入商店时摧毁所有已装备武器"],
        "core_plan": "每波末锁 1 把主力武器保底，进店只花极少钱买满 6 把同向武器（优先远程或近战其一），全部预算砸向通用百分比伤害、攻速与防御道具。",
        "start_weapon": "weapon_pistol_1", "weapons": ["weapon_smg", "weapon_double_barrel_shotgun", "weapon_revolver", "weapon_slingshot", "weapon_spear", "weapon_stick"],
        "weapon_reason": "武器价格 -95%，每波低价补齐高攻速/清群武器即可",
        "s_items": ["item_coffee", "item_vigilante_ring", "item_bandana", "item_power_generator", "item_retromation_hoodie", "item_turret", "item_baby_elephant"],
        "a_items": ["item_tree", "item_sunglasses", "item_cyberball", "item_coupon"],
        "up_early": ["stat_percent_damage", "stat_attack_speed", "stat_harvesting", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_percent_damage", "stat_attack_speed", "stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_attack_speed", "stat_speed"],
    },
    {
        "id": "character_cyborg", "name": "Cyborg (改造人)", "archetype": "ranged",
        "positives": ["初始 1 把加特林", "远程伤害修正 +200%", "波次过半 100% 远程伤害转为 2 倍工程学"], "negatives": ["工程学修正 -75%", "近战/元素修正 -100%"],
        "core_plan": "前半波加特林/冲锋枪清屏、后半波巨额工程学炮台清场！核心疯狂堆远程伤害（收益 +200% 且后半波翻倍转工程）+ 配 2~3 把扳手与炮台道具。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_minigun", "weapon_smg", "weapon_wrench", "weapon_screwdriver", "weapon_double_barrel_shotgun"],
        "weapon_reason": "加特林/冲锋枪吃 3 倍远程修正，扳手炮台吃后半波 2 倍远程转工程",
        "s_items": ["item_turret", "item_turret_laser", "item_turret_flame", "item_medical_turret", "item_pocket_factory", "item_improved_tools", "item_bandana", "item_ricochet"],
        "a_items": ["item_coffee", "item_landmines", "item_glasses", "item_vigilante_ring"],
        "up_early": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_attack_speed", "stat_speed"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_speed", "stat_hp_regeneration"],
    },
    {
        "id": "character_glutton", "name": "Glutton (贪吃鬼)", "archetype": "melee",
        "positives": ["幸运 +50", "满血吃消耗品 +1% 爆炸伤害", "吃消耗品 100% 触发 500% 爆炸"], "negatives": ["商店价格 +25%", "经验获取 -25%"],
        "core_plan": "修枝剪+花园爆炸吃果流：满地果子靠满血拾取连续引爆清屏并永久叠加爆炸伤害，必买辣酱、炸药、花园与果篮。",
        "start_weapon": "weapon_pruner_1", "weapons": ["weapon_pruner", "weapon_shredder", "weapon_rocket_launcher", "weapon_spear"],
        "weapon_reason": "修枝剪大量产果触发 500% 爆炸，粉碎机/火箭筒吃爆炸伤加成",
        "s_items": ["item_garden", "item_spicy_sauce", "item_dynamite", "item_plastic_explosive", "item_lemonade", "item_weird_food", "item_fruit_basket"],
        "a_items": ["item_tree", "item_lumberjack_shirt", "item_improved_tools", "item_luck"],
        "up_early": ["stat_melee_damage", "stat_max_hp", "stat_luck", "stat_armor", "stat_speed"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_melee_damage", "stat_speed", "stat_hp_regeneration"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_speed", "stat_hp_regeneration"],
    },
    {
        "id": "character_jack", "name": "Jack (杰克)", "archetype": "ranged",
        "positives": ["对 Boss 和精英伤害 +125%", "材料掉落 +200%"], "negatives": ["怪物数量 -70%", "怪物血量 +175%", "怪物伤害 +35%（高难全精英）"],
        "core_plan": "极致单体点杀流（激光枪/左轮/狙击枪/长矛），绝不买增怪道具（温和外星人/老鼠），前期拉满单体伤害与攻速，中后期堆高护甲与闪避抗高伤精英。",
        "start_weapon": "weapon_laser_gun_1", "weapons": ["weapon_laser_gun", "weapon_revolver", "weapon_sniper_gun", "weapon_obliterator", "weapon_spear"],
        "weapon_reason": "超高单发伤害快速融化 +175% 血量精英与 Boss",
        "s_items": ["item_giant_belt", "item_silver_bullet", "item_coffee", "item_glasses", "item_sunglasses", "item_vigilante_ring"],
        "a_items": ["item_bandana", "item_ricochet", "item_power_generator"],
        "extra_ban": ["item_gentle_alien", "item_mouse", "item_alien_baby"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_percent_damage", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_attack_speed", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_lich", "name": "Lich (巫妖)", "archetype": "ranged",
        "positives": ["生命再生 +10", "生命窃取 +10%", "每次回血 100% 对随机敌人造成最大生命缩放伤害"], "negatives": ["伤害属性修正 -50%"],
        "core_plan": "高频回血触发弹射伤害流（冲锋枪/医疗枪/剪刀），无视 -50% 伤害修正，狂堆最大生命值（直接放大被动伤害）+ 吸血 + 再生 + 护甲。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_medical_gun", "weapon_scissors", "weapon_slingshot"],
        "weapon_reason": "高频命中疯狂触发吸血回血，每秒多次引爆巫妖被动伤害",
        "allow_self_dmg": True,
        "s_items": ["item_tentacle", "item_vampire_tooth", "item_medikit", "item_fairy", "item_blood_donation", "item_extra_stomach", "item_padding", "item_bandana"],
        "a_items": ["item_plant", "item_mushroom", "item_lemonade", "item_spicy_sauce"],
        "up_early": ["stat_max_hp", "stat_lifesteal", "stat_hp_regeneration", "stat_attack_speed", "stat_armor"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_hp_regeneration", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_lifesteal", "stat_speed"],
    },
    {
        "id": "character_apprentice", "name": "Apprentice (学徒)", "archetype": "ranged",
        "positives": ["每次升级获得 +2 近战 / +1 远程 / +1 元素 / +1 工程伤害"], "negatives": ["每次升级最大生命 -2"],
        "core_plan": "暴力成长玻璃炮（冲锋枪/弹弓/幽灵燧石）：输出随等级自动溢出，升级和商店把全部资源优先补最大生命值、护甲与闪避对冲 -2 Max HP 扣血。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_slingshot", "weapon_ghost_flint", "weapon_double_barrel_shotgun"],
        "weapon_reason": "自带成长远程伤害配冲锋枪/弹弓瞬间清屏，幽灵燧石还能补攻速",
        "s_items": ["item_extra_stomach", "item_padding", "item_bandana", "item_ricochet", "item_vigilante_ring"],
        "a_items": ["item_coffee", "item_tree", "item_shmoop"],
        "up_early": ["stat_max_hp", "stat_armor", "stat_attack_speed", "stat_lifesteal", "stat_dodge"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_speed", "stat_attack_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_speed"],
        "targets_mid": {"stat_max_hp": 70, "stat_armor": 14, "stat_dodge": 40, "stat_speed": 18},
        "targets_late": {"stat_max_hp": 95, "stat_armor": 20, "stat_dodge": 55, "stat_speed": 22},
    },
    {
        "id": "character_cryptid", "name": "Cryptid (神秘生物)", "archetype": "melee",
        "positives": ["额外生成 6 棵树", "每存活 1 棵树波末 +12 材料/经验且 +3 再生", "闪避上限 70% 且闪避加攻速"], "negatives": ["吸血 -100%", "范围 -100", "掉钱 -50%"],
        "core_plan": "绝对不砍树（tree_priority=0.0）！堆满 70% 闪避与树木数量，靠存活树木每波获得海量经济/经验与超高再生，配合利爪/修枝剪/木棍近战清怪。",
        "start_weapon": "weapon_claw_1", "weapons": ["weapon_claw", "weapon_pruner", "weapon_stick", "weapon_fist"],
        "weapon_reason": "短手近战不误砍外围树木，完美吃闪避叠攻速",
        "no_lifesteal": True, "tree_priority": 0.0,
        "s_items": ["item_tree", "item_adrenaline", "item_retromation_hoodie", "item_cloak", "item_cape", "item_chameleon", "item_ghost_outfit"],
        "a_items": ["item_wings", "item_running_shoes", "item_garden"],
        "extra_ban": ["item_lumberjack_shirt", "item_pocket_factory"],
        "up_early": ["stat_dodge", "stat_attack_speed", "stat_melee_damage", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_dodge", "stat_max_hp", "stat_armor", "stat_melee_damage", "stat_speed", "stat_percent_damage"],
        "up_late": ["stat_dodge", "stat_max_hp", "stat_armor", "stat_percent_damage", "stat_speed"],
        "targets_late": {"stat_dodge": 70, "stat_max_hp": 85, "stat_armor": 16, "stat_speed": 22},
        "targets_final": {"stat_dodge": 70, "stat_max_hp": 110, "stat_armor": 20, "stat_speed": 25},
    },
    {
        "id": "character_fisherman", "name": "Fisherman (渔夫)", "archetype": "melee",
        "positives": ["最大生命 +5", "收获 +20", "商店必出免费鱼饵且每饵 +2 收获"], "negatives": ["鱼饵在后续每波刷出高伤七鳃鳗", "掉钱 -50%"],
        "core_plan": "长矛/木棍/粉碎机高 AoE 开局，每波适度拿免费鱼饵（控制前期节奏防七鳃鳗秒杀）堆出巨额伤害与收获，W8 前补满护甲血量稳吃弹幕。",
        "start_weapon": "weapon_spear_1", "weapons": ["weapon_spear", "weapon_stick", "weapon_shredder", "weapon_double_barrel_shotgun"],
        "weapon_reason": "长矛超长穿刺瞬间秒杀波初冲脸的七鳃鳗群",
        "allow_bait": True,
        "s_items": ["item_bait", "item_coffee", "item_bandana", "item_warrior_helmet", "item_vigilante_ring"],
        "a_items": ["item_tree", "item_boxing_glove", "item_power_generator"],
        "up_early": ["stat_melee_damage", "stat_max_hp", "stat_armor", "stat_attack_speed", "stat_speed"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_melee_damage", "stat_hp_regeneration", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_melee_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_golem", "name": "Golem (魔像)", "archetype": "ranged",
        "positives": ["最大生命 +20 且修正 +33%", "护甲修正 +33%", "半血以下攻速 +40% / 移速 +20%"], "negatives": ["无法以任何方式恢复生命"],
        "core_plan": "零治疗硬汉流（弹弓/冲锋枪/左轮/尖刺盾）：彻底禁用所有再生、吸血、消耗品回血道具，狂堆 Max HP（+33%）、护甲（+33%）、满 60% 闪避与缓步动物。",
        "start_weapon": "weapon_slingshot_1", "weapons": ["weapon_slingshot", "weapon_smg", "weapon_revolver", "weapon_spiky_shield"],
        "weapon_reason": "弹弓/冲锋枪远程安全清怪减少掉血，尖刺盾直吃 +33% 护甲修正",
        "no_heal": True,
        "s_items": ["item_tardigrade", "item_padding", "item_exoskeleton", "item_warrior_helmet", "item_metal_plate", "item_bandana", "item_ricochet"],
        "a_items": ["item_coffee", "item_power_generator", "item_piggy_bank"],
        "up_early": ["stat_max_hp", "stat_armor", "stat_ranged_damage", "stat_attack_speed", "stat_dodge"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_speed", "stat_percent_damage"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_speed", "stat_percent_damage"],
        "targets_mid": {"stat_max_hp": 80, "stat_armor": 18, "stat_dodge": 45, "stat_speed": 18},
        "targets_late": {"stat_max_hp": 115, "stat_armor": 26, "stat_dodge": 60, "stat_speed": 22},
    },
    {
        "id": "character_king", "name": "King (国王)", "archetype": "ranged",
        "positives": ["幸运 +50", "每把 T4 武器 +25% 伤害/+25% 攻速", "每件不同 T4 道具 +5 血", "初始 T2 武器"], "negatives": ["每把 T1 武器 -15% 伤害/-15% 攻速", "每件不同 T1 道具 -2 血"],
        "core_plan": "合成冲刺 T4 武器流（冲锋枪/长矛/左轮/剑）：前期迅速合成脱离 T1 惩罚，尽量少买垃圾 T1 道具，靠高幸运直抓 T3/T4 核心道具与 4 阶武器起飞。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_spear", "weapon_revolver", "weapon_sword", "weapon_minigun"],
        "weapon_reason": "快速合阶至 T4 即可白嫖每把 +25% 伤害与 +25% 攻速",
        "s_items": ["item_tardigrade", "item_ricochet", "item_giant_belt", "item_retromation_hoodie", "item_exoskeleton", "item_bandana", "item_anvil"],
        "a_items": ["item_medikit", "item_fairy", "item_power_generator", "item_vigilante_ring"],
        "up_early": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_attack_speed", "stat_lifesteal"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_ranged_damage", "stat_dodge", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_speed"],
    },
    {
        "id": "character_renegade", "name": "Renegade (叛徒)", "archetype": "ranged",
        "positives": ["弹道 +2", "贯穿 +1", "每件不同 T1 道具 +10% 伤害"], "negatives": ["无法装备近战武器", "基础伤害 -400%", "精准度 -50%", "百分比伤害修正 -80%"],
        "core_plan": "广买不同种类 T1 道具消除 -400% 伤害（冲锋枪/左轮/霰弹枪/激光枪），弹道+2 贯穿+1 让每把枪都变成弹幕清屏神器，绝对不点百分比伤害。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_revolver", "weapon_double_barrel_shotgun", "weapon_laser_gun", "weapon_sniper_gun"],
        "weapon_reason": "额外 +2 弹道与 +1 贯穿让冲锋枪/左轮/激光枪瞬间化为弹幕收割机",
        "s_items": ["item_coffee", "item_tree", "item_cake", "item_plant", "item_mushroom", "item_lemonade", "item_glasses", "item_sunglasses", "item_bag", "item_coupon", "item_scared_sausage", "item_snake"],
        "a_items": ["item_baby_gecko", "item_alien_tongue", "item_cute_monkey", "item_baby_elephant", "item_turret", "item_landmines"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_max_hp", "stat_armor", "stat_lifesteal"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_attack_speed", "stat_speed"],
    },
    {
        "id": "character_one_arm", "name": "One Armed (独臂)", "archetype": "ranged",
        "positives": ["攻速 +200%", "伤害属性修正 +100%"], "negatives": ["只能装备 1 把武器"],
        "core_plan": "单武器极致爆发（闪电匕首/幽灵斧/弹弓/霰弹枪），利用 +200% 攻速和双倍伤害修正，配合弹射/贯穿/大胡子婴儿把单把武器拉成全屏清怪机器。",
        "start_weapon": "weapon_lightning_shiv_1", "weapons": ["weapon_lightning_shiv", "weapon_ghost_axe", "weapon_slingshot", "weapon_double_barrel_shotgun"], "max_weapons": 1,
        "weapon_reason": "闪电匕首/弹弓自带多目标清群，完美发挥 +200% 攻速与双倍伤害修正",
        "s_items": ["item_bandana", "item_ricochet", "item_baby_with_a_beard", "item_scared_sausage", "item_snake", "item_vigilante_ring"],
        "a_items": ["item_coffee", "item_sunglasses", "item_turret", "item_cyberball"],
        "up_early": ["stat_percent_damage", "stat_melee_damage", "stat_elemental_damage", "stat_max_hp", "stat_armor"],
        "up_mid": ["stat_percent_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_speed", "stat_hp_regeneration"],
    },
    {
        "id": "character_bull", "name": "Bull (公牛)", "archetype": "bull",
        "positives": ["最大生命 +20", "再生 +15 且修正 +50%", "护甲 +10", "受伤触发 300% 多维爆炸（1.5x 暴击）"], "negatives": ["无法装备任何武器"],
        "core_plan": "零武器碰瓷自爆流：主动撞小怪触发巨额全屏爆炸，必堆再生、护甲、最大生命、爆炸范围/伤害、近战/远程/元素伤害与献血自残道具。",
        "start_weapon": "", "weapons": [], "max_weapons": 0,
        "weapon_reason": "公牛无法装备武器，全靠受伤爆炸清场",
        "no_lifesteal": True, "allow_self_dmg": True,
        "s_items": ["item_blood_donation", "item_bloody_hand", "item_dynamite", "item_plastic_explosive", "item_spicy_sauce", "item_medikit", "item_fairy", "item_warrior_helmet", "item_exoskeleton"],
        "a_items": ["item_plant", "item_mushroom", "item_lemonade", "item_garden", "item_estys_couch"],
        "extra_ban": ["item_ghost_outfit", "item_cloak", "item_cape", "item_chameleon"],
        "up_early": ["stat_hp_regeneration", "stat_max_hp", "stat_armor", "stat_melee_damage", "stat_speed"],
        "up_mid": ["stat_hp_regeneration", "stat_max_hp", "stat_armor", "stat_percent_damage", "stat_melee_damage", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_hp_regeneration", "stat_percent_damage", "stat_speed"],
        "targets_mid": {"stat_max_hp": 75, "stat_armor": 20, "stat_hp_regeneration": 35, "stat_speed": 15},
        "targets_late": {"stat_max_hp": 110, "stat_armor": 28, "stat_hp_regeneration": 55, "stat_speed": 20},
    },
    {
        "id": "character_soldier", "name": "Soldier (士兵)", "archetype": "soldier",
        "positives": ["站立时伤害 +50% / 攻速 +50%", "速度 +10%", "拾取范围 +200%", "击退 +15"], "negatives": ["移动时无法攻击"],
        "core_plan": "站桩火力压制流（冲锋枪/霰弹枪/左轮/加特林）：开启 prefer_stationary=true，必买雕像、变色龙、路障与贯穿弹射，大怪/弹幕逼近时短促微移再立刻站桩输出。",
        "start_weapon": "weapon_double_barrel_shotgun_1", "weapons": ["weapon_double_barrel_shotgun", "weapon_smg", "weapon_revolver", "weapon_minigun", "weapon_laser_gun"],
        "weapon_reason": "站桩 +50% 攻速/伤害配霰弹枪与冲锋枪瞬间蒸发怪群",
        "prefer_stationary": True,
        "s_items": ["item_statue", "item_chameleon", "item_barricade", "item_bandana", "item_ricochet", "item_coffee"],
        "a_items": ["item_vigilante_ring", "item_glasses", "item_sunglasses", "item_turret"],
        "up_early": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_attack_speed", "stat_lifesteal"],
        "up_mid": ["stat_ranged_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_masochist", "name": "Masochist (受虐狂)", "archetype": "melee",
        "positives": ["每次受伤本波伤害 +5%", "最大生命 +10", "再生 +20", "护甲 +8"], "negatives": ["基础伤害 -100%"],
        "core_plan": "自残叠伤坦克流（尖刺盾/剪刀/拳头）：必买献血、血手等持续 1 伤道具自动叠加超高百分比伤害，主堆护甲、最大生命与再生，放弃闪避。",
        "start_weapon": "weapon_spiky_shield_1", "weapons": ["weapon_spiky_shield", "weapon_scissors", "weapon_fist", "weapon_spear"],
        "weapon_reason": "尖刺盾直接吃超高护甲缩放，剪刀补吸血续航",
        "allow_self_dmg": True,
        "s_items": ["item_blood_donation", "item_bloody_hand", "item_medikit", "item_fairy", "item_warrior_helmet", "item_metal_plate", "item_exoskeleton"],
        "a_items": ["item_plant", "item_mushroom", "item_lemonade", "item_estys_couch"],
        "extra_ban": ["item_ghost_outfit", "item_cloak", "item_cape"],
        "up_early": ["stat_armor", "stat_max_hp", "stat_hp_regeneration", "stat_attack_speed", "stat_melee_damage"],
        "up_mid": ["stat_armor", "stat_max_hp", "stat_hp_regeneration", "stat_attack_speed", "stat_speed"],
        "up_late": ["stat_armor", "stat_max_hp", "stat_hp_regeneration", "stat_attack_speed", "stat_speed"],
        "targets_mid": {"stat_armor": 22, "stat_max_hp": 75, "stat_hp_regeneration": 35, "stat_speed": 15},
        "targets_late": {"stat_armor": 32, "stat_max_hp": 110, "stat_hp_regeneration": 50, "stat_speed": 20},
    },
    {
        "id": "character_knight", "name": "Knight (骑士)", "archetype": "melee",
        "positives": ["每 1 护甲 +2 近战伤害", "基础护甲 +3"], "negatives": ["仅限 2 阶及以上近战武器", "攻速修正 -50%", "收获修正 -80%"],
        "core_plan": "纯堆护甲转近战伤害（剑/长矛/尖刺盾/战锤），护甲既是防御又是双倍输出，配合最大生命与再生/吸血轻松硬扛双 Boss。",
        "start_weapon": "weapon_sword_2", "weapons": ["weapon_sword", "weapon_spear", "weapon_spiky_shield", "weapon_hammer"],
        "weapon_reason": "剑与长矛完美放大护甲转化的超高近战伤害",
        "s_items": ["item_warrior_helmet", "item_metal_plate", "item_leather_vest", "item_exoskeleton", "item_stone_skin", "item_duct_tape", "item_coffee"],
        "a_items": ["item_boxing_glove", "item_vigilante_ring", "item_retromation_hoodie"],
        "extra_ban": ["item_fertilizer", "item_tractor", "item_crown"],
        "up_early": ["stat_armor", "stat_max_hp", "stat_percent_damage", "stat_hp_regeneration", "stat_speed"],
        "up_mid": ["stat_armor", "stat_max_hp", "stat_dodge", "stat_percent_damage", "stat_hp_regeneration", "stat_speed"],
        "up_late": ["stat_armor", "stat_max_hp", "stat_dodge", "stat_percent_damage", "stat_speed"],
        "targets_mid": {"stat_armor": 22, "stat_max_hp": 65, "stat_dodge": 30, "stat_speed": 15},
        "targets_late": {"stat_armor": 34, "stat_max_hp": 95, "stat_dodge": 45, "stat_speed": 20},
    },
    {
        "id": "character_demon", "name": "Demon (恶魔)", "archetype": "melee",
        "positives": ["波末 50% 材料转为最大生命（13 金=1 血）"], "negatives": ["用最大生命值购买商店道具与武器"],
        "core_plan": "幽灵权杖滚血经济流：靠幽灵权杖击杀永久加 Max HP + 波末留钱转血，前期控血不买死自己，W10 后坐拥数百血量配护垫/土豆发射器无敌碾压。",
        "start_weapon": "weapon_ghost_scepter_1", "weapons": ["weapon_ghost_scepter", "weapon_ghost_flint", "weapon_smg", "weapon_potato_thrower"],
        "weapon_reason": "幽灵权杖击杀永久加最大生命，相当于无限印钞机",
        "s_items": ["item_vigilante_ring", "item_bandana", "item_ricochet", "item_coffee", "item_estys_couch", "item_extra_stomach"],
        "a_items": ["item_tree", "item_bag", "item_crown", "item_gentle_alien"],
        "up_early": ["stat_max_hp", "stat_attack_speed", "stat_ranged_damage", "stat_armor", "stat_harvesting"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_lifesteal", "stat_hp_regeneration"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_baby", "name": "Baby (婴儿)", "archetype": "melee",
        "positives": ["收获 +12", "商店价格 -20%", "每次升级获得 1 个武器槽（上限 24）", "商店必出武器"], "negatives": ["初始仅 1 槽", "升级不给属性强化", "升级所需经验 +130%"],
        "core_plan": "24 把木棍海战术：前期必买经验加成道具加速开槽，全部插满木棍依靠原始羁绊与木棍互拐轻松淹没全图，防御全靠商店道具补齐。",
        "start_weapon": "weapon_stick_1", "weapons": ["weapon_stick"], "max_weapons": 24,
        "weapon_reason": "24 把木棍叠加指数级固定近战伤害，完美弥补升级无属性强化",
        "s_items": ["item_scarf", "item_diploma", "item_coffee", "item_vigilante_ring", "item_warrior_helmet", "item_exoskeleton", "item_retromation_hoodie"],
        "a_items": ["item_tree", "item_coupon", "item_gentle_alien", "item_mouse"],
        "up_early": ["stat_max_hp", "stat_armor", "stat_melee_damage", "stat_attack_speed", "stat_speed"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_lifesteal", "stat_percent_damage", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_vagabond", "name": "Vagabond (流浪汉)", "archetype": "hybrid",
        "positives": ["所有已装备武器互相贡献全部职业羁绊"], "negatives": ["无法装备重复武器", "护甲 -5", "闪避 -5%", "幸运/收获修正 -50%"],
        "core_plan": "6 把不同武器吃满多重羁绊（长矛/木棍/剑/冲锋枪/弹弓/电击枪），前期第一时间补正 -5 护甲与 -5% 闪避，靠全羁绊加成稳步平推。",
        "start_weapon": "weapon_spear_1", "weapons": ["weapon_spear", "weapon_stick", "weapon_sword", "weapon_smg", "weapon_slingshot", "weapon_taser"],
        "weapon_reason": "6 把不同武器触发多重叠加羁绊（原始/精准/重型/枪械）",
        "s_items": ["item_warrior_helmet", "item_metal_plate", "item_coffee", "item_bandana", "item_vigilante_ring"],
        "a_items": ["item_sunglasses", "item_tree", "item_boxing_glove"],
        "up_early": ["stat_armor", "stat_max_hp", "stat_melee_damage", "stat_ranged_damage", "stat_attack_speed"],
        "up_mid": ["stat_armor", "stat_max_hp", "stat_dodge", "stat_percent_damage", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_technomage", "name": "Technomage (科技法师)", "archetype": "elemental",
        "positives": ["初始 2 座炮台", "每 1 永久元素伤 +5% 建筑攻速", "每 1 建筑 +2 元素伤害"], "negatives": ["升级经验 +75%", "近战/远程伤害修正 -100%"],
        "core_plan": "元素+炮台双向互拐流（冰锥/电击枪/魔杖 + 扳手）：狂买炮台/地雷/花园堆元素伤害，同时元素伤害大幅加速所有炮台射速。",
        "start_weapon": "weapon_taser_1", "weapons": ["weapon_taser", "weapon_icicle", "weapon_wand", "weapon_wrench", "weapon_flamethrower"],
        "weapon_reason": "元素武器吃建筑转化的巨额元素伤，扳手造炮台反哺元素伤",
        "s_items": ["item_turret", "item_turret_laser", "item_turret_flame", "item_medical_turret", "item_landmines", "item_pocket_factory", "item_improved_tools", "item_scared_sausage", "item_snake"],
        "a_items": ["item_garden", "item_strange_book", "item_eye_surgery", "item_greek_fire"],
        "up_early": ["stat_elemental_damage", "stat_engineering", "stat_max_hp", "stat_armor", "stat_speed"],
        "up_mid": ["stat_elemental_damage", "stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_engineering"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_elemental_damage", "stat_engineering", "stat_speed"],
    },
    {
        "id": "character_vampire", "name": "Vampire (吸血鬼)", "archetype": "ranged",
        "positives": ["每损失 1% 血 +2% 伤害", "每损失 3% 血 +1% 吸血", "每损失 5% 血 +1 护甲"], "negatives": ["最大生命修正 -25%", "基础伤害 -60%", "再生 -100", "消耗品回血 -100"],
        "core_plan": "半血狂战士吸血流（冲锋枪/剪刀/长矛）：禁用再生与消耗品回血道具，靠高频攻击稳定吸血控血线，堆最大生命、护甲、闪避与攻速。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_scissors", "weapon_spear", "weapon_double_barrel_shotgun"],
        "weapon_reason": "高射速冲锋枪/剪刀稳定触发高额吸血控血输出",
        "no_regen": True,
        "s_items": ["item_vampire_tooth", "item_tentacle", "item_bandana", "item_ricochet", "item_coffee", "item_vigilante_ring"],
        "a_items": ["item_sunglasses", "item_bat", "item_leech"],
        "extra_ban": ["item_lemonade", "item_weird_food", "item_fruit_basket", "item_garden"],
        "up_early": ["stat_ranged_damage", "stat_attack_speed", "stat_max_hp", "stat_armor", "stat_lifesteal"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_lifesteal", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_ranged_damage", "stat_percent_damage", "stat_speed"],
    },
    {
        "id": "character_beast_master", "name": "Beast Master (驯兽师)", "archetype": "engineering",
        "positives": ["每 1 永久宠物 +2% 移速", "宠物伤害同时吃近战/远程/元素/工程四维加成"], "negatives": ["无法装备武器"],
        "core_plan": "纯宠物与召唤物阵地流：无法带武器，商店全力搜宠物/召唤物/炮台道具并多维叠伤害，配合五维防御与高移速拉扯清屏。",
        "start_weapon": "", "weapons": [], "max_weapons": 0,
        "weapon_reason": "无法装备武器，依赖宠物与召唤物输出",
        "s_items": ["item_turret", "item_turret_laser", "item_medical_turret", "item_landmines", "item_pocket_factory", "item_wandering_bot", "item_tyler", "item_baby_elephant", "item_cyberball"],
        "a_items": ["item_improved_tools", "item_garden", "item_tree", "item_bag"],
        "up_early": ["stat_engineering", "stat_max_hp", "stat_armor", "stat_harvesting", "stat_speed"],
        "up_mid": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_engineering", "stat_speed"],
        "up_late": ["stat_max_hp", "stat_armor", "stat_dodge", "stat_hp_regeneration", "stat_speed", "stat_engineering"],
    },
    {
        "id": "character_wounded", "name": "One-Hit / Wounded (一击必死)", "archetype": "ranged",
        "positives": ["速度 +5%", "收获 +8", "商店自动过滤无用的血量/再生/吸血/护甲道具"], "negatives": ["任何一次命中即死亡（一碰即死）"],
        "core_plan": "极致拉扯闪避流（冲锋枪/弹弓/左轮）：必拿所有缓步动物（多条命）+ 满 60% 闪避 + 高移速 + 极远风筝距离（kite_radius 350~400）+ 全屏贯穿清弹幕怪。",
        "start_weapon": "weapon_smg_1", "weapons": ["weapon_smg", "weapon_slingshot", "weapon_revolver", "weapon_double_barrel_shotgun", "weapon_minigun"],
        "weapon_reason": "高射速远程爆发第一时间秒杀远程吐弹怪与冲锋怪",
        "no_hp": True, "no_heal": True, "no_armor": True,
        "s_items": ["item_tardigrade", "item_bandana", "item_ricochet", "item_cloak", "item_cape", "item_chameleon", "item_adrenaline", "item_ghost_outfit", "item_wings", "item_running_shoes", "item_coffee"],
        "a_items": ["item_glasses", "item_sunglasses", "item_vigilante_ring", "item_snail"],
        "up_early": ["stat_dodge", "stat_ranged_damage", "stat_attack_speed", "stat_speed", "stat_range"],
        "up_mid": ["stat_dodge", "stat_speed", "stat_ranged_damage", "stat_attack_speed", "stat_percent_damage", "stat_range"],
        "up_late": ["stat_dodge", "stat_speed", "stat_ranged_damage", "stat_percent_damage", "stat_attack_speed", "stat_crit_chance"],
        "targets_mid": {"stat_dodge": 50, "stat_speed": 25},
        "targets_late": {"stat_dodge": 60, "stat_speed": 32},
        "targets_final": {"stat_dodge": 60, "stat_speed": 38},
    },
]


def main() -> None:
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    # Hand-authored strategies include shop rules not represented by the template.
    existing_keep = {
        "character_entrepreneur", "character_pacifist", "character_streamer",
        "character_multitasker", "character_knight",
    }
    written = 0
    profiles_data = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    profiles = profiles_data.setdefault("profiles", {})

    for spec in CHARACTER_SPECS:
        cid = spec["id"]
        if cid in existing_keep:
            continue
        strat = _make_strategy(spec)
        validate_strategy_schema(strat)
        dest = BASE_DIR / f"{cid}.json"
        dest.write_text(json.dumps(strat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written += 1

        # Ensure _profiles.json also has all 50 characters
        if cid not in profiles:
            profiles[cid] = {
                "archetype": spec["archetype"],
                "start_weapons": [spec["start_weapon"]] if spec["start_weapon"] else [""],
                "shop_weapons": [w.replace("weapon_", "") for w in spec["weapons"]],
            }

    PROFILES_PATH.write_text(json.dumps({"schema": 1, "profiles": profiles}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. Validate ALL strategy files through StrategyStore.resolve()
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as td:
        store = StrategyStore(Path(td))
        all_files = sorted(BASE_DIR.glob("character_*.json"))
        for f in all_files:
            cid = f.stem
            eff, ver = store.resolve(cid)
            assert eff["character_id"] == cid
        print(f"Generated {written} new strategies | Total strategies in base/: {len(all_files)} | Total profiles: {len(profiles)} | ALL VALIDATED!")


if __name__ == "__main__":
    main()
