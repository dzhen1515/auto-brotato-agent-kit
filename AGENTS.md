# AGENTS.md — Brotato Agent Kit

## 首次啟動（Agent 必讀）

當使用者提到「初始化」「setup」，或任何 `brotato-*` MCP 工具回傳 `SETUP_REQUIRED`、`GAME_NOT_RUNNING` 時，嚴格按以下步驟執行：

1. 執行 `uv --version`。若找不到 `uv`：**停止**，提供官方安裝指令（Windows：`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`；macOS/Linux：`curl -LsSf https://astral.sh/uv/install.sh | sh`），並提醒安裝後**重啟本 Harness**。嚴禁 Agent 自行執行網路安裝腳本。
2. 執行 `uv sync`（在 Codex 沙盒中若無網路權限，請先向使用者申請）。
3. 執行 `uv run brotato-kit setup --check --json`，依 `steps[].next_action` 逐項處理。凡 `needs_user=true` 的步驟，先用一句話向使用者說明並取得同意，再帶 `--yes` 重跑該步驟。
4. 遇到 `needs_restart="harness"` 時，請使用者重新載入 MCP 或重啟 Harness；遇到 `needs_restart="game"` 時，執行 `uv run brotato-kit launch`。
5. 直到 `ready=true` 才開始呼叫遊戲控制工具。

**禁止事項**：
- 禁止修改 repo 以外、`setup` 未列出的任何檔案。
- 禁止在 repo 內寫入本機絕對路徑。

---

## 核心操作模式

本套件提供兩套 MCP Server（`brotato-controller` 16 工具、`brotato-rag` 2 工具）：
- **模式 A（長跑無人值守 + 總教練復盤與拓展）**：呼叫 `start_session(...)` 啟動獨立 Detached Runner，透過 `get_runner_status()` 追蹤、必要時 `stop_session(job_id)`；陣亡後呼叫 `get_recent_deaths()` + `search_wiki()` 診斷，以 `update_strategy(..., dry_run=True)` 或 `manage_extensions(action="upsert", kind="behavior|patch|profile|strategy", ...)` 動態修正策略與行為邏輯（全部受 AST 白名單保護並支援回滾）。
- **模式 B（逐波手動微操）**：依序透過 `run_control`、`wait_for_phase`、`decide_wave_reward`、`shop_action`、`set_threat_config` 與 `get_game_state` 控制單局。

詳細遊戲策略規範見 `skills/auto-brotato/SKILL.md`；環境依賴見 `docs/DEPENDENCIES.md`；各 Harness 串接指南見 `docs/HARNESS_GUIDE.md`。
