# 拓展指南（AI 執行期擴充）

任何 AI 接入後，先呼叫 `manage_extensions(action="schema")` 自我發現：回傳所有 `kind`、behavior hooks（含範本）、條件語言合法變數/函式（`ALLOWED_VARS`/`ALLOWED_FUNCS`）、威脅設定鍵範圍與 macro ops。

## 工作流程
1. `schema` → 2. `validate` 迭代至合法 → 3. `upsert(dry_run=True)` 取得 `base_version`
→ 4. `upsert(dry_run=False, expect_base=...)` → 必要時 `rollback(steps=1)`。

## kind
| kind | 用途 |
|---|---|
| strategy / patch / profile | 角色策略、局部補丁、設定檔 |
| behavior | 決策掛鉤（見下） |
| macro | 聲明式多步驟安全巨集 |

## behavior hooks
- `combat_policy`、`shop_item_bonus`、`upgrade_bonus`、`item_box_override`（既有）
- `shop_reroll_rule` 以購買後的餘額扣除 `shop.reroll_price`，至少保留 `min_gold_after`。相容舊資料的 `reroll_cost`，未提供價格時跳過刷新。每波上限 `max_rerolls`（全域 ≤ 10）。
- `shop_lock_rule`：鎖定 `item_ids` 中尚未購買/鎖定的商店格
- `death_diagnosis`：死亡時條件成立即附加 `{tag, advice}` 至死亡報告

所有 `when` 條件以白名單 AST 直譯器評估（禁屬性、下標、lambda、import），`"always"` 為真。

可將 `get_game_state(verbose=True)` 的原始資料傳給巨集。升級選項來自 `upgrades.options`，選牌沿用橋接器的 `index`。`player.items` 中的 `id` 與 `count` 會提供給 `has_item`、`count_item` 和 `items_count`。控制台的簡要查詢 `get_game_state(include=["inventory"])` 直接回傳物品數量對照表。

## macro
- 步驟上限 **≤ 20**（`max_steps`），無迴圈、無遞迴（巨集不可呼叫巨集）
- 僅允許白名單 op：讀取類（`get_state`、`decide_shop`、`decide_upgrade`、`decide_item_box`、`compute_combat_policy`、`diagnose_death`、`note`）與寫入類（`set_threat_config`、`shop_action`、`decide_wave_reward`，參數皆驗證）
- 步驟鍵：`when`（不成立則跳過）、`stop_if`（成立則結束）、`save_as` / `from`（傳遞前一步結果）
- 執行：`manage_extensions(action="run", kind="macro", name=N, payload={"state"?, "character_id"?, "execute"?})`；預設 `execute=False` 僅規劃不寫入

```json
{"max_steps": 5, "steps": [
  {"op": "decide_shop", "save_as": "plan", "when": "wave >= 1"},
  {"op": "shop_action", "from": "plan", "stop_if": "always"}
]}
```
