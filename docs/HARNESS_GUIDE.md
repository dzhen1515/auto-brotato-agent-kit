# 多 Harness 串接指南（`HARNESS_GUIDE.md`）

所有外部 Agent Harness 均共用同一組標準 MCP `stdio` 入口（`brotato-kit mcp controller` 與 `brotato-kit mcp rag`）以及 `AGENTS.md` 首次啟動協議。

> **重要提醒**：請確保 Harness 的工具執行逾時上限設定為 **≥ 60 秒**（Codex 設定檔已預設 `tool_timeout_sec = 90`、`startup_timeout_sec = 60`）。長時間自動對局一律透過 Detached Job（`start_session`）背景執行，不會阻塞 MCP 連線。

## 各家 Harness 自動發現與串接對照表

| Harness | 專案內建自動發現檔 | 生效範圍 | 注意事項 |
| :--- | :--- | :--- | :--- |
| **Claude Code** | `.mcp.json`、`CLAUDE.md`、`.claude/skills/auto-brotato/SKILL.md` | 專案級 | 首次開啟資料夾時請核准專案 MCP Server。 |
| **Cursor** | `.cursor/mcp.json`、`.cursor/rules/brotato.mdc`、`AGENTS.md` | 專案級 | 採用 `${workspaceFolder}` 展開路徑；安裝 `uv` 後請重啟 Cursor 讓 PATH 生效。 |
| **Antigravity** | `.agents/skills/auto-brotato/SKILL.md`（專案級）+ `~/.gemini/config/mcp_config.json`（使用者級） | 混合 | 執行 `uv run brotato-kit setup --harness antigravity --yes` 可安全合併 `brotato-*` 項目（寫入前自動備份 `.bak`，絕不更動既有其他 MCP Server）。 |
| **Codex CLI** | `.codex/config.toml`（受信任專案）／`~/.codex/config.toml`、`AGENTS.md` | 專案／使用者級 | 已內建 `startup_timeout_sec = 60` 與 `tool_timeout_sec = 90`；首次 `uv sync` 請允許沙盒連網。 |

## Antigravity 設定與升級

請在專案根目錄執行 `uv run brotato-kit setup --harness antigravity --check --json`，查看 `harness_config` 和部署步驟。確認要套用變更後執行 `uv run brotato-kit setup --harness antigravity --yes`，依 `needs_restart` 重新載入 MCP 或遊戲。

新版透過 `uv run --directory` 固定服務的工作目錄。若舊設定使用 `--project`，請先核對 `brotato-kit config show --resolved` 的 `state_dir`。若要沿用先前儲存在專案外的策略，可在兩個服務的 `env` 指定相同的 `BROTATO_KIT_STATE_DIR`。更新設定不會搬移存檔。

只有設定變動時才備份並更新現有的 `mcp_config.json`。其他服務、額外環境變數和停用工具清單會保留。若 JSON 格式錯誤，請先修正原檔再重試。

## 手動匯出各家 MCP 設定

```bash
uv run brotato-kit export-config --harness claude-code
uv run brotato-kit export-config --harness cursor
uv run brotato-kit export-config --harness antigravity
uv run brotato-kit export-config --harness codex
```

## 常用診斷指令

```bash
uv run brotato-kit config show --resolved
uv run brotato-kit doctor --runner-survival
```
