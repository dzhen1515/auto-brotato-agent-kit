# 執行環境與依賴項說明（`DEPENDENCIES.md`）

**設計原則**：本專案**絕不打包**任何 Python 虛擬環境、圖片素材或外部二進位執行檔。隨包附帶的《土豆兄弟》官方 Wiki 知識庫（595 篇 `.md`）為固定純文本語料，直接透過 Python 標準庫 SQLite FTS5 檢索，**不需要任何向量化／機器學習套件、GPU 驅動或語料更新爬蟲**。

---

## 核心必要依賴（所有機器適用）

| 組件 | 最低需求 | 說明 |
| :--- | :--- | :--- |
| **Python** | `>= 3.11`（`.python-version` 指定 `3.12`） | 使用 `uv` 時會自動下載對應版本；標準庫 `tomllib` 需 ≥ 3.11。 |
| **套件管理工具** | `uv`（推薦）或 `pip >= 24` | 執行 `uv sync --locked` 依 `uv.lock` 安裝，預設包含測試工具。 |
| **Python 核心依賴** | `mcp>=2.3,<3` | 僅 MCP stdio 伺服器需要；`brotato_kit.runner` 與離線 FTS5 檢索為 100% 純標準庫。 |
| **SQLite FTS5** | 內建於標準 Python `sqlite3` | 由 `brotato-kit doctor` 自動檢測；若精簡版 Python 未編譯 FTS5，將自動退回純 Python BM25。 |
| **遊戲本體** | Steam《土豆兄弟（Brotato）》 | 橋接器 manifest 列出 `1.0.0.0`、`1.1.0.0`、`1.2.0.0`、`1.2.0.4`、`1.2.0.8`。新機需先啟動遊戲一次以建立 `user://`。 |

## Steam 工作坊部署

Windows Steam `1.2.0.8` 實測會略過遊戲的 `mods/` 及未訂閱的目錄。可將橋接器獨立放在遊戲實際載入的工作坊目錄中。此操作不會訂閱、上傳或修改其他模組的 ZIP。Steam 更新或取消訂閱可能移除額外檔案。

1. 執行 `uv run brotato-kit setup --check --json`。若遊戲已在執行但無法連線，先查看 `user://logs/modloader.log` 和 `user://logs/godot.log`，確認已啟用模組、載入路徑與腳本錯誤。
2. 關閉遊戲。若已有多份 `LocalAI-AgentBridge.zip`，將多餘的檔案備份到掃描目錄之外。請保留要更新的工作坊副本。
3. 選擇同一 Steam 遊戲庫內已訂閱、允許放置橋接器的 `steamapps/workshop/content/1942280/<ID>/`。把下列 `<ID>` 換成該目錄的數字名稱，再執行 `uv run brotato-kit deploy-mod --workshop-item <ID>`。未指定 ID 時只部署到 `Brotato/mods/`。
4. 重新啟動遊戲，執行 `uv run brotato-kit setup --check --json`。確認 `ready=true`，包含遊戲實際回報的橋接器版本檢查。

移除時請關閉遊戲，執行 `uv run brotato-kit undeploy-mod --workshop-item <ID>`。加上 `--restore-backup` 可還原上一次覆寫前的 `.zip.bak`。

### 啟動時閃退

Windows Steam `1.2.0.8` 實測中，只載入 `Darkly77-ContentLoader 6.2.3` 和 `Darkly77-Brotils 1.1.2` 也會閃退。相同環境停用前者後可進入主選單。遇到相同問題時，先備份存檔與模組設定，再透過模組管理停用該項測試。這項結果僅適用於上述版本組合。
