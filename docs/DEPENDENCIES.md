# 執行環境與依賴項說明（`DEPENDENCIES.md`）

**設計原則**：本專案**絕不打包**任何 Python 虛擬環境、圖片素材或外部二進位執行檔。隨包附帶的《土豆兄弟》官方 Wiki 知識庫（595 篇 `.md`）為固定純文本語料，直接透過 Python 標準庫 SQLite FTS5 檢索，**不需要任何向量化／機器學習套件、GPU 驅動、第三方工作坊 Mod 或語料更新爬蟲**。

---

## 核心必要依賴（所有機器適用）

| 組件 | 最低需求 | 說明 |
| :--- | :--- | :--- |
| **Python** | `>= 3.11`（`.python-version` 指定 `3.12`） | 使用 `uv` 時會自動下載對應版本；標準庫 `tomllib` 需 ≥ 3.11。 |
| **套件管理工具** | `uv`（推薦）或 `pip >= 24` | 執行 `uv sync --locked` 依 `uv.lock` 安裝，預設包含測試工具。 |
| **Python 核心依賴** | `mcp>=2.3,<3` | 僅 MCP stdio 伺服器需要；`brotato_kit.runner` 與離線 FTS5 檢索為 100% 純標準庫。 |
| **SQLite FTS5** | 內建於標準 Python `sqlite3` | 由 `brotato-kit doctor` 自動檢測；若精簡版 Python 未編譯 FTS5，將自動退回純 Python BM25。 |
| **遊戲本體** | 《土豆兄弟（Brotato）》（原版 `v1.0`–`v1.2.0.4`，Steam 版） | 內建 Godot ModLoader `6.0.0`（僅需透過 `brotato-kit deploy-mod` 部署本套件自帶的 `LocalAI-AgentBridge.zip` 通訊橋接器，無需任何第三方工作坊 Mod）。新機需先啟動過一次遊戲以建立 `user://` 目錄。 |
