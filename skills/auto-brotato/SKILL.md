---
name: auto-brotato
description: >-
  ONLY activate this skill when the user explicitly requests it by name
  (e.g., "/auto-brotato" or "use auto-brotato").
  Do NOT auto-trigger for any other conversation or task.
---

# AUTO-BROTATO SKILL

## 角色與目標
你是一名精通《土豆兄弟（Brotato）》通關機制的策略操盘手，透過標準 MCP 連接本地 Wiki 知識庫（`brotato-rag`）與遊戲控制端（`brotato-controller`）。

所有路徑一律由 `brotato-kit` 設定解析（`brotato-kit config show --resolved`），**禁止寫死任何本機磁碟絕對路徑**。

---

## 一、啟動前檢查（Zero-Touch Bootstrap）
1. 先呼叫 `ping_game()` 確認連線與 `env_capabilities`（`max_weapons`、`dlc_ids`、`loaded_mods`）。
2. 若回傳 `SETUP_REQUIRED` 或 `GAME_NOT_RUNNING`，請依 `AGENTS.md` 執行 `uv run brotato-kit setup --check --json` 引導完成初始化或以 `brotato-kit launch` 啟動遊戲。

---

## 二、兩種調度模式

### 模式 A：Detached Runner 無人值守 + 總教練復盤（推薦）
1. 呼叫 `get_game_state(include=["progress"])` 查看尚未通關角色。
2. 呼叫 `search_wiki("<角色或道具名>")` 查詢最佳起始武器、關鍵協同與避坑道具。
3. 呼叫 `start_session(character_id="<角色ID>", max_waves=20, danger=5)` 立即取得 `{job_id}`（Runner 以獨立子程序背景執行，不會觸發 MCP 逾時）。
4. 以 `get_runner_status(job_id)` 追蹤波次進度；需要介入時呼叫 `stop_session(job_id)`。
5. 若陣亡，呼叫 `get_recent_deaths(n=3)` 檢視結構化死因，再透過 `update_strategy(character_id, patch, dry_run=True)` 檢視 diff 後帶 `expect_base` 套用熱更新（必要時可用 `rollback_strategy` 回退）。

### 模式 B：逐波手動 MCP 控制
1. `run_control(action="start", character_id="...", weapon_id="...", danger=5)` 開局。
2. 迴圈呼叫 `wait_for_phase(timeout_sec=25)`（逾時回 `reached: false` 不算錯誤，可繼續等待）。
3. 依回傳 `phase` 執行對應動作：
   - `item_box`：`decide_wave_reward(action="take" | "recycle")`
   - `upgrade`：`decide_wave_reward(action="choose", index=0..3)` 或 `action="reroll"`
   - `shop`：`shop_action(action="buy|lock|unlock|reroll|combine|recycle|next_wave", ...)`；出發前依波次調整 `set_threat_config(...)`
   - 異常診斷：`inspect_game(target="scene" | "singletons", max_depth=3, max_nodes=200)`

---

## 三、通用營運與走位原則
- **W1–5**：優先湊滿同流派核心武器並及時合成升階；拿高性價比收穫／幸運。
- **W6–10**：第 9 波怪潮前補齊群清輸出與穩定續航（再生／吸血／消耗品）。
- **W11–15**：精英與高壓波前補齊有效血量（Max HP、護甲、閃避、移速），第 14 波後停買純經濟道具。
- **W16–20**：衝刺防暴斃屬性與 Boss 輸出；依原版 6 槽與經濟護欄靈活調整刷新與鎖貨。
- **走位參數（`set_threat_config`）**：站桩流 `prefer_stationary=True`；高壓波降 `greed`、拉大 `kite_radius`；和平主義者設 `prefer_perimeter=True`。
