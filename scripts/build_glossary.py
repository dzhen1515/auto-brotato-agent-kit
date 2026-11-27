"""Build _assets/glossary_zh_en.json from curated core Brotato terms + optional local progress/wiki files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

CORE_ENTRIES: List[Dict] = [
    # Stats
    {"en": "Max HP", "zh": ["最大生命值", "最大血量", "血量上限", "生命值"], "type": "stat"},
    {"en": "HP Regeneration", "zh": ["生命再生", "回血", "每秒回血"], "type": "stat"},
    {"en": "Life Steal", "zh": ["生命窃取", "吸血"], "type": "stat"},
    {"en": "Damage", "zh": ["伤害", "百分比伤害"], "type": "stat"},
    {"en": "Melee Damage", "zh": ["近战伤害"], "type": "stat"},
    {"en": "Ranged Damage", "zh": ["远程伤害"], "type": "stat"},
    {"en": "Elemental Damage", "zh": ["元素伤害"], "type": "stat"},
    {"en": "Attack Speed", "zh": ["攻击速度", "攻速"], "type": "stat"},
    {"en": "Crit Chance", "zh": ["暴击率", "暴击", "暴擊率", "暴擊"], "type": "stat"},
    {"en": "Engineering", "zh": ["工程学", "工程"], "type": "stat"},
    {"en": "Range", "zh": ["范围", "射程"], "type": "stat"},
    {"en": "Armor", "zh": ["护甲", "護甲"], "type": "stat"},
    {"en": "Dodge", "zh": ["闪避", "閃避"], "type": "stat"},
    {"en": "Speed", "zh": ["速度", "移速"], "type": "stat"},
    {"en": "Luck", "zh": ["幸运", "幸運"], "type": "stat"},
    {"en": "Harvesting", "zh": ["收获", "收穫"], "type": "stat"},
    {"en": "Knockback", "zh": ["击退", "擊退"], "type": "stat"},
    {"en": "Pickup Range", "zh": ["拾取范围", "捡材料范围", "拾取範圍"], "type": "stat"},
    # Key Characters
    {"en": "Well Rounded", "zh": ["全能者"], "type": "character"},
    {"en": "Brawler", "zh": ["斗士", "鬥士"], "type": "character"},
    {"en": "Crazy", "zh": ["狂人"], "type": "character"},
    {"en": "Ranger", "zh": ["游侠", "遊俠"], "type": "character"},
    {"en": "Mage", "zh": ["法师", "法師"], "type": "character"},
    {"en": "Chunky", "zh": ["大壮", "大壯"], "type": "character"},
    {"en": "Old", "zh": ["老叟"], "type": "character"},
    {"en": "Lucky", "zh": ["幸运星", "幸運星"], "type": "character"},
    {"en": "Mutant", "zh": ["变种人", "變種人"], "type": "character"},
    {"en": "Generalist", "zh": ["通才"], "type": "character"},
    {"en": "Loud", "zh": ["大嗓门", "大嗓門"], "type": "character"},
    {"en": "Multitasker", "zh": ["多面手"], "type": "character"},
    {"en": "Wildling", "zh": ["野人"], "type": "character"},
    {"en": "Pacifist", "zh": ["和平主义者", "和平主義者"], "type": "character"},
    {"en": "Gladiator", "zh": ["角斗士", "角鬥士"], "type": "character"},
    {"en": "Saver", "zh": ["守财奴", "守財奴"], "type": "character"},
    {"en": "Sick", "zh": ["病号", "病號"], "type": "character"},
    {"en": "Farmer", "zh": ["农夫", "農夫"], "type": "character"},
    {"en": "Ghost", "zh": ["幽灵", "幽靈"], "type": "character"},
    {"en": "Speedy", "zh": ["飞毛腿", "飛毛腿"], "type": "character"},
    {"en": "Entrepreneur", "zh": ["企业家", "企業家"], "type": "character"},
    {"en": "Engineer", "zh": ["工程师", "工程師"], "type": "character"},
    {"en": "Explorer", "zh": ["探险家", "探險家"], "type": "character"},
    {"en": "Doctor", "zh": ["医生", "醫生"], "type": "character"},
    {"en": "Hunter", "zh": ["猎人", "獵人"], "type": "character"},
    {"en": "Artificer", "zh": ["技工"], "type": "character"},
    {"en": "Arms Dealer", "zh": ["军火商", "軍火商"], "type": "character"},
    {"en": "Streamer", "zh": ["主播"], "type": "character"},
    {"en": "Cyborg", "zh": ["改造人"], "type": "character"},
    {"en": "Glutton", "zh": ["贪吃鬼", "貪吃鬼"], "type": "character"},
    {"en": "Jack", "zh": ["杰克", "傑克"], "type": "character"},
    {"en": "Lich", "zh": ["巫妖"], "type": "character"},
    {"en": "Apprentice", "zh": ["学徒", "學徒"], "type": "character"},
    {"en": "Cryptid", "zh": ["神秘生物"], "type": "character"},
    {"en": "Fisherman", "zh": ["渔夫", "漁夫"], "type": "character"},
    {"en": "Golem", "zh": ["魔像"], "type": "character"},
    {"en": "King", "zh": ["国王", "國王"], "type": "character"},
    {"en": "Renegade", "zh": ["叛徒"], "type": "character"},
    {"en": "One Armed", "zh": ["独臂", "獨臂"], "type": "character"},
    {"en": "Bull", "zh": ["公牛"], "type": "character"},
    {"en": "Soldier", "zh": ["士兵"], "type": "character"},
    {"en": "Masochist", "zh": ["受虐狂"], "type": "character"},
    {"en": "Knight", "zh": ["骑士", "騎士"], "type": "character"},
    {"en": "Demon", "zh": ["恶魔", "惡魔"], "type": "character"},
    # Key Items & Weapons
    {"en": "Padding", "zh": ["护垫", "護墊"], "type": "item"},
    {"en": "Piggy Bank", "zh": ["存钱罐", "存錢罐", "小猪存钱罐"], "type": "item"},
    {"en": "Esty's Couch", "zh": ["埃斯蒂的沙发", "沙发", "沙發"], "type": "item"},
    {"en": "Tardigrade", "zh": ["缓步动物", "緩步動物", "水熊虫"], "type": "item"},
    {"en": "Sifd's Relic", "zh": ["西夫德的遗物", "遗物"], "type": "item"},
    {"en": "Baby Gecko", "zh": ["小壁虎"], "type": "item"},
    {"en": "Alien Tongue", "zh": ["外星舌头", "外星舌頭"], "type": "item"},
    {"en": "Cute Monkey", "zh": ["可爱猴子", "小猴子"], "type": "item"},
    {"en": "Baby Elephant", "zh": ["小象"], "type": "item"},
    {"en": "Metal Detector", "zh": ["金属探测器", "金屬探測器"], "type": "item"},
    {"en": "Starfish", "zh": ["海星"], "type": "item"},
    {"en": "Turret", "zh": ["炮塔", "砲塔"], "type": "item"},
    {"en": "Medical Turret", "zh": ["医疗炮塔", "醫療砲塔"], "type": "item"},
    {"en": "Landmines", "zh": ["地雷"], "type": "item"},
    {"en": "Garden", "zh": ["花园", "花園"], "type": "item"},
    {"en": "Gentle Alien", "zh": ["温和外星人"], "type": "item"},
    {"en": "Mouse", "zh": ["老鼠"], "type": "item"},
    {"en": "Wrench", "zh": ["扳手"], "type": "weapon"},
    {"en": "Screwdriver", "zh": ["螺丝刀", "螺絲刀"], "type": "weapon"},
    {"en": "SMG", "zh": ["冲锋枪", "衝鋒槍"], "type": "weapon"},
    {"en": "Slingshot", "zh": ["弹弓", "彈弓"], "type": "weapon"},
    {"en": "Spear", "zh": ["长矛", "長矛"], "type": "weapon"},
    {"en": "Stick", "zh": ["木棍", "树枝"], "type": "weapon"},
    {"en": "Hand", "zh": ["手", "巴掌"], "type": "weapon"},
    {"en": "Taser", "zh": ["泰瑟枪", "電擊槍"], "type": "weapon"},
    {"en": "Pruner", "zh": ["修枝剪"], "type": "weapon"},
    {"en": "Shuriken", "zh": ["手里剑", "手裡劍"], "type": "weapon"},
    {"en": "Excalibur", "zh": ["王者之剑", "王者之劍"], "type": "weapon"},
    {"en": "Potato Thrower", "zh": ["土豆发射器", "馬鈴薯發射器"], "type": "weapon"},
    {"en": "Danger 5", "zh": ["危险5", "危險5", "D5"], "type": "stat"},
    {"en": "Elite", "zh": ["精英怪", "精英"], "type": "stat"},
    {"en": "Boss", "zh": ["首领", "頭目"], "type": "stat"},
]


def build_glossary(output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": 1, "entries": CORE_ENTRIES}
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(CORE_ENTRIES)} glossary entries -> {output_path}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    build_glossary(root / "src" / "brotato_kit" / "_assets" / "glossary_zh_en.json")
