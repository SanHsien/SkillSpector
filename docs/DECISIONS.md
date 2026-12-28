# 維護決策

本檔記錄 `SanHsien/SkillSpector` 這條維護線的維護決策（為什麼這樣做、限制是什麼），依時間
排序，新的加在最下面。

## 2026-09-05：建立 Windows-first 維護型 fork

**決定**：fork `NVIDIA/SkillSpector`，保留 Apache License 2.0 與完整 Git 歷史，預設分支維持
`main` 以降低與上游同步摩擦。本線聚焦繁中公開入口與 Windows 開發／驗收 gate。

**理由**：上游是一個設計完整的 AI agent skill 安全掃描器（71 條偵測樣式、17 個分類、靜態＋
LLM 兩階段分析、MCP server、Claude Code skill），符合維護者用 Claude Code 生態需要安裝前
安全審查工具的需求。缺的是 Windows 11 上可重現的開發／驗收骨架（上游 `Makefile` 是 POSIX sh
語法，Windows 原生跑不動）與繁中入口。授權是 Apache License 2.0，fork 修改同樣走 Apache 2.0
（見 `NOTICE.md`）。

**限制**：

- 不把 fork 包裝成原創專案，不移除 NVIDIA 的著作權與 Apache 2.0 標示。
- `src/skillspector/`、`tests/`、`skills/`、`contrib/`、`extensions/`、
  `docs/{ANALYSIS_RESOURCE_BOUNDS,DEVELOPMENT,SUPPRESSION,...}.md`、`Makefile`、
  `pyproject.toml`、`uv.lock`、`.github/workflows/*` 保持產品內容，不用維護索引覆寫。
- 不回貢，除非維護者在當次對話明確同意；上游要求每筆 commit 附 DCO `Signed-off-by`，回貢
  門檻因此更高。
- 上游同步自動化（水位追蹤、Dependabot、依賴新鮮度）已於同日補齊，見下方 2026-09-05
  「補齊上游同步與依賴新鮮度自動化」一則；仍缺分岔機器檢查與 pin-bounds 檢查。

## 2026-09-05：`tools/dev_check.ps1` 繞過 `Makefile`，不包裝它

**決定**：Windows 本機／CI 的 canonical gate 直接呼叫 `uv run ruff` / `uv run pytest` /
`uv run skillspector`，不透過 `make` 目標。

**理由**：上游 `Makefile` 用 `command -v`、`rm -rf`、`find` 等 POSIX sh 語法，在 Windows 原生
（非 WSL2）的 PowerShell 或 cmd 底下無法直接執行；`make` 本身在 Windows 也不是標準內建工具。
與其要求維護者額外裝 GNU Make 或切到 WSL2，不如讓 gate 腳本直接呼叫底層工具鏈，效果與
`make lint` / `make test` 等價但可在原生 Windows 跑。

**限制**：`Makefile` 本身不變（不在允許修改清單內）；`tools/dev_check.ps1` 是平行的 Windows
入口，不是 `make` 的取代品——Linux/macOS 開發者仍然用 `make`。兩者跑的底層指令若未來分岔
（例如 `Makefile` 新增一個步驟），要手動同步進 `tools/dev_check.ps1`，目前沒有機器檢查兩者
一致。

## 2026-09-05：補齊上游同步與依賴新鮮度自動化

**決定**：移植 `tools/upstream_baseline.json` + `tools/check_upstream_updates.py`
（commit／PR／issue 三軸水位，`--state all` 查詢，避免「開了又關」的工單被漏掉）、
`tools/check_dependency_freshness.py`（比對 `pyproject.toml` 宣告的 Python 依賴與
`.github/workflows/*.yml` 釘選的 GitHub Action）、`.github/dependabot.yml`
（`uv`／`github-actions`／`npm`／`docker` 四個 ecosystem）與對應的兩個排程 workflow，
把 `FORK.md` 原本列為待辦的維護自動化項目做掉。

**理由**：fork 建立當下 HEAD 剛好與 `upstream/main` 一致
（`7805bb94843d91cb9937f57264ca52642164499b`），是記錄水位起點最乾淨的時機；晚一步
再建就要回頭考古哪個 commit 才是真正的分岔點。腳本沿用 `agent-skills` 與
`agentdeck` 兩條維護線已經跑過的版本，只把依賴掃描的資料來源從
`requirements-dev.txt` 換成這個 repo 實際使用的 `pyproject.toml`
（`[project.dependencies]` 加三個 `optional-dependencies` 群組），其餘邏輯原樣移植。

**限制**：

- 兩個新排程 workflow 用「job 失敗 + 讀 Actions Step Summary」當提醒機制，跟
  `agent-skills` 一致；不另外開 issue。
- `tools/dev_check.ps1` 只在本機跑 non-strict 的依賴新鮮度檢查（產報告，不因為連不上
  PyPI／GitHub Releases 而擋 commit）；`--strict` 只用在排程 workflow 裡。
- `tools/check_divergence.py`、`tools/check_pin_bounds.py`、
  `.github/workflows/codeql.yml` 仍未移植，留給後續 session。

## 2026-09-05：把 Windows 的 23 筆紅燈修到零，分兩類處理

**決定**：本機 Windows 全套測試從 3943 passed / 23 failed 變成 3953 passed / 0 failed /
39 skipped。處理原則寫死成兩類，逐筆登記在 [`DIVERGENCE.md`](DIVERGENCE.md)：

1. **兩個平台都成立的，改測試條件**——顯式 `encoding="utf-8"`、顯式 LF、比對 `str(Path(...))`
   而非硬寫 POSIX 分隔符、把 Windows 實際走的程式路徑（handle-based opener）也一併攔截。
   這類不損失覆蓋率，而且在 Linux 上同樣正確。
2. **平台根本沒有那個能力的，用能力探測跳過**——symlink、FIFO、`os.geteuid`、PATH 上的
   shebang 腳本。共 13 個測試。

**理由**：23 筆紅燈沒有一筆是產品在 Windows 上行為錯誤，全部是測試對 POSIX 的假設。把它們
留著紅，等於讓本機 gate 永遠無法當成完成判準——「23 紅是正常的」這種基準線一旦成立，真正的
迴歸就再也看不出來。

**限制與判準**：

- **能力探測，不是 `sys.platform` 判斷**。探測集中在 `tests/platform_support.py`（fork 新增
  檔案，不是分岔）。差別在於：Windows 開啟 Developer Mode 後 symlink 測試會自己恢復執行，
  不需要有人記得回來改碼。用 `sys.platform` 就會永久關閉。
- **只有一筆動到產品端**：`scripts/compare_scan_accuracy.py` 的 `file://` URL 轉路徑用
  `urllib.parse.unquote` 而非 `urllib.request.url2pathname`，在 Windows 上算出 `C:\C:\...`。
  這是上游的真實可攜性 bug，也是唯一值得單獨回貢的一筆（需維護者當次對話明確同意）。
- **不碰 `src/skillspector/`**。若哪天 Windows 紅燈的根因真的落在產品程式碼，先在
  `DIVERGENCE.md` 記錄現象並回報上游，不要在 fork 裡默默改產品行為。

## 2026-09-05：依賴新鮮度報告對本 fork 是資訊性的，不是待辦清單

**決定**：`tools/check_dependency_freshness.py` 對 `pyproject.toml` 的 25 列 `REVIEW UPDATE`
不視為需要行動的紅線。本 fork 的可行動範圍只有自己持有的 workflow 裡釘選的 GitHub Action。

**理由**：上游 `pyproject.toml` 宣告的是相容性**下限**（`typer>=0.23.0`、`rich>=14.3.0`……），
不是釘選版本。下限落後於 PyPI 最新版是宣告方式的必然結果，不是過期。本 fork 不持有
`pyproject.toml`，把下限往上抬等於替上游做相容性承諾——而且下一次同步就會被覆蓋回去。
真正決定本機跑什麼版本的是 `uv.lock`，而這支腳本明說不檢查 lock 檔。

**限制**：這條**不適用**於安全性通報。`pyproject.toml` 的某個依賴出現 advisory 時，照
[`SECURITY.md`](../SECURITY.md) 的流程走，必要時在 `DIVERGENCE.md` 登記一筆例外並附產物比對
證據；不要拿本條當作不處理 CVE 的理由。

## 2026-09-09：把「資訊性」寫進 gate，而不是只寫在文件裡

**決定**：`dependency-freshness` workflow 只對 **fork 持有的宣告** 失敗。實作是
`check_dependency_freshness.py` 的 `gating_rows()`：`pyproject.toml` 的所有列、以及任何出現在
上游持有 workflow（`ci.yml`、`release.yml`、`scorecard.yml`、`update-pr-branches.yml`）裡的
Action pin，一律只顯示不擋。

**理由**：上一條（2026-09-05）已經判定那 25 列是資訊性的，但**判定只寫在文件裡，gate 沒有跟著改**，
於是 workflow 從 `b02d8ae` 起每次都紅。一個永遠紅又沒有出口的檢查，實際效果是訓練所有人忽略它——
包含那幾列真正可行動的。上游 workflow 裡的 pin 與 `pyproject.toml` 的下限是同一種東西：不是本 fork
的承諾，改了下次同步也會被蓋回去。

**限制**：不適用於安全性通報（照 [`../SECURITY.md`](../SECURITY.md)）。`UPSTREAM_WORKFLOWS` 是常數，
靠 `test_fork_owned_workflows_matches_git` 對 baseline commit 的 `git ls-tree` 交叉核對防止漂移；
該測試在拿不到 baseline commit 的 checkout 會 skip，不會假綠。

## 2026-09-06：補齊 divergence、pin-bounds 與 CodeQL

**決定**：新增兩支 stdlib／既有依賴即可執行的維護 gate，並納入 `tools/dev_check.ps1`：
`check_divergence.py` 對 baseline SHA 的上游持有檔案做集合相等檢查；`check_pin_bounds.py` 用
`packaging.Requirement` 驗證 `uv.lock` 中 28 個直接依賴版本符合 `pyproject.toml`。另新增 Python
與 JavaScript/TypeScript 的 CodeQL `security-extended` workflow。

**理由**：人工 divergence 表會漂移；依賴下限與實際 lock 版本是兩種不同承諾；Scorecard 只上傳
自己的 SARIF，不能取代 CodeQL。三者各補一個既有 gate 沒有覆蓋的面向。

**限制**：divergence 只掃 baseline 已存在的上游檔案，fork 新增檔不登記；pin-bounds 只驗直接
依賴，不替代 `uv lock --check` 或 CVE 掃描；CodeQL 不啟用自動修復或寫入 repo。

## 2026-09-06：PR #463–#486 與 issue #2–#485 首輪水位

15 筆新 PR 全部讀過檔案範圍；除 #486 已在本 fork 採用外，其餘仍 open，維持等待上游合併：

| PR | 判定 | 範圍／觸發點 |
|---|---|---|
| #463 | 等上游 | CLI provider registry override；合併後同步，對應 issue #459 |
| #465 | 等上游 | bare shell variable parse bounds；對應 #464 |
| #466 | 等上游後重解 | 新增上游 `CLAUDE.md`，會碰本 fork 的薄指標政策 |
| #467 | 等上游 | recursive JSON stdout；對應 #449 |
| #468 | 等上游 | configurable workflow deadline；對應 #460；本 fork 僅在 oversized tests 注入測試額度 |
| #469 | 等上游 | `--fail-on-findings`；對應 #448 |
| #470 | 等上游 | letter-spaced P3/P4 靜態繞過，維持安全高優先 |
| #471 | 等上游 | SKILL.md BOM 與多處 analyzer 邊界 |
| #473 | 等上游 | 非 Markdown bidi control（CVE-2021-42574） |
| #474 | 等上游 | RP3 manifest version projection；對應 #472 |
| #476 | 等上游 | README 的 AS1–AS3 文件 |
| #480 | 等上游 | JS module／PHP suffix executable classification |
| #483 | 等上游 | E2 grep flags／quoting；對應 #482 |
| #484 | 等上游 | Windows 8.3 short path 展開；對應 #481 |
| #486 | 已採用 | `file://` editable dependency 改用 `url2pathname`；本 fork 既有分岔，對應 #485 |

issue 水位不是以「看過標題」草率歸零：截至 #485 共 190 筆，137 筆已由 upstream 關閉
（134 `COMPLETED`；#48、#109、#199 為 `NOT_PLANNED`），其餘 53 筆仍 open，依責任面完整列號：

- provider／LLM：#8、#10、#69、#90、#129、#296、#303、#304、#334、#433、#435、#456、
  #459、#460。
- static／security：#171、#181、#268、#297、#363、#367、#389、#413、#419、#440、#441、
  #444、#445、#446、#458、#464、#472、#475、#477、#478、#479、#482。
- CLI／report／platform／產品方向：#33、#37、#72、#121、#130、#212、#226、#271、#277、
  #314、#326、#335、#448、#449、#450、#481、#485。

這 53 筆不是 fork 待辦清單：核心產品以上游為準；與 open PR 對應者等合併，其餘在上游狀態或
head 改變、或本 fork 實際重現時再評估。水位推進只表示本輪已分類，不表示問題已解決。

## 2026-09-11：同步上游 2.11.2，`state.py` 的整體預算覆寫改採上游

**決定**：合併 `upstream/main`（`69dcdfb`，19 個 commit，含 2.11.1、2.11.2）。唯一衝突
`src/skillspector/state.py` 整份採用上游並刪除其分岔登記列；`tools/upstream_baseline.json` 的
commit 軸推進到 `69dcdfb`，PR／issue 軸不動。下游關卡的兩個預算值由 `"0"` 改為 `"86400"`。

**理由**：上游 #468 用**同一個變數名** `SKILLSPECTOR_MAX_WORKFLOW_SECONDS` 做了同一件事，
而且比本 fork `185d610` 完整——驗證有限正值，並把 transitive 預算（`cli.py` 的
`_TRANSITIVE_MAX_SECONDS`）一起接上。那一列登記時就寫了「上游若自行加了同名或同義的覆寫就刪掉本列」，
這次是照預先寫好的判準執行，不是重新判斷。但**語意不同**：上游把 `0`／負數／`nan` 視為無效、
警告後退回 600 秒預設，本 fork 原本把 `<= 0` 當成解除上限。下游關卡若維持 `"0"`，換成上游
版本後會**靜默**變成 600 秒——正是當初要消除的「看起來解除了、實際沒有」。`86400` 在兩種語意下
都代表同一件事。另外 2.11.2 是安全性版本，下游用 `requirements-security.txt` 釘在舊 commit 的
掃描器把關，等於缺修正；這是這次不等 PR 分診、先推 commit 軸的原因。

**限制**：

- PR 軸（#487 起）與 issue 軸（#486 起）**沒有**跟著推，`reviewed_*_through` 仍只表示分類到哪。
- 每檔的 `SKILLSPECTOR_MAX_STATIC_SECONDS` 仍是本 fork 獨有、`<= 0` 解除；回貢時要改成對齊上游的
  「只收正有限值」語意。
- 本機驗證要在 OneDrive 外的 venv 以 `UV_LINK_MODE=copy` 跑（見 `AGENTS.md`）；在 repo 內
  `.venv` 跑出來的紅燈可能是環境造成的，不能當成回歸證據。

## 2026-09-11（同日第二輪）：PR #488–#527 與 issue #486–#524 首輪水位

`git log upstream/main` 沒有新 commit（仍是 `69dcdfb`），commit 軸不動。PR／issue 軸用
`python tools/check_upstream_updates.py --strict` 列出 31 筆新 PR、10 筆新 issue，逐筆讀
`gh pr view --json files/body` 或 diff 後判定。

**已透過同步採用（4 筆，`git merge-base --is-ancestor <mergeCommit> HEAD` 驗證為 true）**：

| PR | mergeCommit | 說明 |
|---|---|---|
| #493 | `704bc95` | release: 2.11.1，已隨 2026-09-11 第一輪同步進 `main` |
| #507 | `a7dfab7` | fix: 修正 CI reference completeness，已在 `main` |
| #508 | `f5bb619` | fix: printf runtime path accounting，已在 `main` |
| #511 | `69dcdfb` | release: 2.11.2，即目前 `reviewed_through` 本身 |

**merge 但未進 `main`（1 筆，需要單獨判定，不算「已透過同步採用」）**：

- **#521**（`codex/linear-json-quote-scan`）：`gh pr view` 顯示已 MERGED，但
  `baseRefName` 是 `codex/fix-documentation-analysis-limits`——也就是仍 open 的 #516 的
  head branch，不是 `main`；`git merge-base --is-ancestor d3dd543... upstream/main` 回傳
  false，確認程式碼只存在於那條未合併的 stack 裡。判定：與 #516 同組，**等上游合併**
  （#516 合併時 #521 一併進來）。

**其餘 26 筆 PR 判定：等上游合併**（無一筆採用），理由分組如下：

| PR | 對應 issue | 一句話理由 |
|---|---|---|
| #488 / #489 | #487 | YARA webshell 樣式誤判（德文 "behindert"／"WSO " 散文），兩筆疊加嘗試，上游還沒收斂到一條 |
| #490 | #485 | 見下方專節——延伸本 fork 自己開的 #486 |
| #491 | — | 12+ 個 static analyzer 檔的樣式跨段落誤連修正，核心規則橫向改動，跟 #409 同類型風險 |
| #492 | — | E2 子行程環境變數豁免，單一分析器規則調整，範圍小但仍是核心偵測邏輯 |
| #496 | #494 | Gemini provider 功能新增（20+ 檔），本 fork 定位是 Windows 骨架不承接功能擴充，與 NIM provider（`upstream-review/feature-nvidia-nim-integration`）同一類判定 |
| #497 | — | 24 個檔案的 Python 執行介面 shell truthiness 覆蓋率修正，核心分析器大改動 |
| #498 | — | 新增一整個 "offline security inspection plugin"（80+ 檔，含 runtime/drift/policy），大型功能擴充，不適用 |
| #499 | #495 | recursive scan 靜默跳過 symlinked skill 但回報 `analysis_completeness: complete`，MCP 判定正確性問題，範圍小（2 檔）但仍是核心邏輯 |
| #501–#505、#518 | — | 見下方專節——直接對應本 fork 已登記的 Windows test 分岔列 |
| #506 | #500 | AS3 誤判 skill 自我參照，規則檔小範圍修正 |
| #509 | — | 過大檔案不得產生零 finding 報告（LLM 階段納入＋AE7 覆蓋率 finding），核心 ledger／build_context 邏輯 |
| #513 | #512 | P6 誤判 HTML「輸出規則」文件標題，8 檔（含新增 `llm_utils.py` 邏輯） |
| #514 | — | printf 重建保持不完整，7 檔，runtime reconstruction 核心邏輯 |
| #516 / #521 | #515 | 文件裡的 code span／JSON placeholder 誤觸發不完整分析，11 檔＋疊加的 #521，同一條 stack |
| #517 | — | `__dict__` subscript 應標記為 reflective attribute access，2 檔小範圍 |
| #520 | #519 | LLM 呼叫在動態 deadline 下每次重建 client 導致 httpx pool 洩漏／`Event loop is closed`，健壯性修正 |
| #522 | — | 見下方專節 |
| #525 | #524 | 引號包住的版本號被誤判成缺檔參照，2 檔小範圍 |
| #526 | #510 | 無法解析的參照不該擋住 `safe_to_install`，2 檔小範圍 |
| #527 | — | 環境變數選擇的 Bedrock provider 未被視為可用 LLM，3 檔 provider 邏輯修正 |

判定理由統一套用 `FORK.md`「回貢判準」與本檔既有原則：核心分析器／掃描 pipeline／provider
邏輯一律等上游合併（風險與 `#409`/`#410` 同類）；功能擴充（#496 Gemini、#498 offline plugin）
不承接，理由與 NIM provider 判定一致；只有測試檔／維護工具且能證明本 fork 已踩到同一缺陷的
才落入可採用的例外，而這一輪唯一落在例外範圍內的候選（#501–#505、#518）判定為「等合併」而非
立即採用，理由見下方專節。

### #522 `codex/configurable-static-analysis-budget` vs. 本 fork `SKILLSPECTOR_MAX_STATIC_SECONDS`

**不是同名變數，語意也不同**——這是本輪最需要記住的一筆：

| | 本 fork（`static_runner.py` 既有分岔） | 上游 #522 |
|---|---|---|
| 環境變數名 | `SKILLSPECTOR_MAX_STATIC_SECONDS` | `SKILLSPECTOR_MAX_STATIC_ANALYSIS_SECONDS_PER_ARTIFACT` |
| 預設值 | 30 秒（不變） | **300 秒**（上調 10 倍） |
| 無效／`<=0`／非有限值 | 視為「解除上限」，實作成 86400 秒 | 一律警告後退回預設（300 秒），**沒有「解除上限」這個概念** |
| 影響範圍 | `static_runner.py` + `static_yara.py` 共用同一個模組層級常數 | 同左，做法（模組匯入時讀環境變數）相同 |

**合併時本 fork 必須做的事**：

1. **不能只採用上游版本了事**。三個下游 repo（`agent-skills`／`book-to-skill`／
   `marketingskills`）目前設的是 `SKILLSPECTOR_MAX_STATIC_SECONDS=86400` 或 `300`。上游版本
   讀的是不同的變數名，若照上游整份取代，下游那個環境變數會被**靜默忽略**、有效值退回
   300 秒預設——這正是 2026-09-11 第一輪同步處理 `SKILLSPECTOR_MAX_WORKFLOW_SECONDS` 時
   要避免的「看起來解除了、實際沒有」的同一種失效模式，只是這次連變數名都對不上，比那次
   更隱蔽。
   - 若三個下游目前設的是 `300`：數值本身與上游新預設一致，改用新變數名還算安全，但仍需要
     三個下游各自把環境變數名同步成 `SKILLSPECTOR_MAX_STATIC_ANALYSIS_SECONDS_PER_ARTIFACT`。
   - 若設的是 `86400`（本 fork 為了 OneDrive 慢速儲存的「解除上限」用法）：上游沒有解除上限
     的概念，`86400` 在上游語意下就是「一個很大的正有限值」，效果等價，但**變數名必須換**，
     否則會退回 300 秒——300 秒是否夠 OneDrive 冷啟動需要重新實測，不能假設。
2. 合併後 `docs/DIVERGENCE.md` 的 `static_runner.py` 那一列**不能直接刪除**（不像
   `SKILLSPECTOR_MAX_WORKFLOW_SECONDS` 那次），因為變數名不同、語意也不同，是「上游新增了
   一個相近但不相容的機制」，不是「上游做了同名同義的事」。需要重新寫一列，記錄改用上游
   變數名的遷移步驟，而不是單純刪除。
3. **觸發點**：上游合併 #522；屆時第一步是重跑三個下游 repo 的環境變數設定並用實際 OneDrive
   環境驗證 300 秒（或下游各自設定的值）是否足夠，再決定 DIVERGENCE.md 該列怎麼改寫。

### #490 `codex/fix-editable-file-url-conversion` vs. 本 fork 已開的 #486

**#490 明確建立在本 fork 自己的 #486 之上**——PR 內文寫「This builds on #486 and preserves
the original author attribution while closing the compatibility gap found during validation.
Fixes #485」，作者掛名 "Codex on behalf of Mohit Gupta"（NVIDIA 端）。差異：#486（本 fork
提交）用 `urllib.request.url2pathname(parsed.path)`；#490 額外處理「空 authority、以 `//`
開頭」的 POSIX file URL 形式（`file:////two-leading-slash-path`），因為 `url2pathname` 需要
保留這個分隔符，且 Python 3.14 對這個轉換的行為與更早版本不同——這是 #486 沒有覆蓋的邊界
情況，屬於 Python 3.14 + POSIX 的組合，本 fork 的 Windows-only 開發／驗收環境不會踩到，
也沒有本機證據顯示現有 `main` 上的 #486 版本在本 fork 實際使用場景下有缺陷。

**判定：不現在採用 #490 的診斷改動**——`scripts/compare_scan_accuracy.py` 雖然是
maintenance-tooling-only（符合可採用例外的檔案範圍），但「本 fork demonstrably hits this
defect」這個前提不成立（本機是 Windows、Python 3.13 開發環境，摸不到這個 POSIX+3.14 邊界
情況），現在 cherry-pick 等於在上游還在验证同一份改動時提前分岔，之後 #490 合併還要重新对齐。

**對本 fork 自己 #486 的建議**：

1. **不要現在關閉或修改 #486**——維護者尚未在本次對話同意回貢層級的改動，且 #490 本身也還
   是 open，上游尚未定案要不要直接合併 #490 取代 #486，或是要求 #486 補上同樣的邊界情況。
2. **觸發點**：#490 合併後，`#486` 大機率會被上游關閉並註記「由 #490 取代」（因為 #490 已經
   吸收了原作者署名並涵蓋 #486 的全部範圍再加上邊界修正）——屆時本 fork 只需要
   `git fetch upstream && git merge` 正常同步吸收 #490 的內容，`docs/DIVERGENCE.md` 裡
   `scripts/compare_scan_accuracy.py` 那一列即可比照 2026-09-11 `state.py` 的處理方式整份
   改採上游版本並刪除分岔列；若上游反而要求 #486 自行補齊邊界情況，則維護者需要決定是否
   在 #486 分支上再推一個 commit（屬於回貢層級的改動，需要當次對話明確同意）。

### #501–#505、#518：與本 fork 既有 Windows test 分岔幾乎逐字重複

這六筆全部只改測試檔，且改法與本 fork `docs/DIVERGENCE.md` 已登記的分岔幾乎一致：

| 上游 PR | 改的檔案 | 與本 fork 分岔列的關係 |
|---|---|---|
| #501 | `tests/nodes/test_build_context.py` | symlink 測試改成 `try/except OSError: pytest.skip(...)`，與本 fork 的 `@pytest.mark.skipif` 能力探測目的相同，手法不同（try/except vs. 前置探測） |
| #502 | 同上 | FIFO 測試加 `if not hasattr(os, "mkfifo"): pytest.skip(...)`，與本 fork 手法幾乎一致 |
| #503 | `tests/nodes/test_build_context.py`、`tests/unit/test_input_handler.py` | 同時攔截 `os.open` 與 `_open_regular_file_from_windows_handle`——**與本 fork 現有分岔列逐字同構**，連函式名稱都一樣 |
| #504 | `tests/nodes/analyzers/test_static_yara.py` | 加 `encoding="utf-8"`，與本 fork 分岔列完全相同的一行改動 |
| #505、#518 | `tests/nodes/test_build_context.py` | 用逐處 `newline="\n"` / `write_bytes`／`read_bytes` 取代本 fork `tests/conftest.py` 的全域 autouse fixture `pin_fixture_newlines_to_lf`，達成同一效果（釘住 LF）但手法不同（局部 vs. 全域） |

**判定：等上游合併**，不現在採用——本 fork 已經有等效的本機修正在跑（4009 全綠），現在
cherry-pick 上游版本沒有淨收益，只會在上游合併時製造衝突。

**明確的分岔列刪除觸發點**（`FORK.md`「A PR that would let the fork delete a divergence row
is worth calling out explicitly」）：

- #501＋#502 合併 → `tests/nodes/test_build_context.py` 的 symlink／FIFO skipif 分岔列可刪除
  （若上游手法與本 fork 探測方式不同，改採上游版本、刪除本 fork 對應 marker）。
- #503 合併 → `tests/unit/test_input_handler.py` 分岔列可**直接刪除**，因為手法逐字相同。
- #504 合併 → `tests/nodes/analyzers/test_static_yara.py` 分岔列可**直接刪除**，同上理由。
- #505＋#518 合併 → `tests/nodes/test_build_context.py` 裡與 LF 相關的斷言不再需要
  `tests/conftest.py` 的 `pin_fixture_newlines_to_lf`（但要先確認該 autouse fixture有沒有
  被其他測試檔依賴，若有，只能縮小適用範圍不能整個刪除）。

### 下一步（優先序）

1. **#490**：追蹤是否合併、#486 是否被上游關閉並註記「由 #490 取代」；合併後正常同步即可，
   不需要單獨移植。
2. **#522**：追蹤是否合併；合併後第一件事是重跑三個下游 repo（`agent-skills`／
   `book-to-skill`／`marketingskills`）的環境變數遷移與 OneDrive 實測，再改寫
   `docs/DIVERGENCE.md` 對應列（不是刪除）。
3. **#501/#502/#503/#504/#505/#518**：追蹤是否合併；合併後逐一比對能不能刪除
   `docs/DIVERGENCE.md` 對應列。
4. **#516/#521（documentation 誤判分析限制）**：與 #515 對應，維護者若實際遇到文件掃描誤判
   可提前確認 up-to-date 進度，否則按序等待。
5. 其餘 22 筆維持「等上游合併」，無本機證據顯示已影響維護者實際掃描結果。

## 2026-09-12：Dependabot uv PR #1、#2 不合併，`uv.lock` 跟上游

**決定**：本 fork 的 Dependabot PR #1（`cryptography` 49.0.0 → 50.0.0）與 #2（`setuptools`
82.0.1 → 83.0.0）不合併；`uv.lock` 維持與上游逐位元組相同，由同步上游帶入新版。PR 暫留開啟，
作為上游尚未跟進的訊號。

**理由**：`uv.lock` 是上游持有檔，本 fork 目前與上游 `69dcdfb` 完全一致。合併任一 PR 就成為
未登記的分岔，`tools/check_divergence.py` 會擋下 `tools/dev_check.ps1`，之後每次同步也會在
lock 檔衝突。兩者都不是本 fork 可觸及的缺陷：

- `cryptography` 50.0.0 的安全修正 CVE-2026-69247 在 `pkcs7_decrypt_der` 系列（解密不可信
  PKCS#7 訊息時的 Bleichenbacher oracle）。lock 中依賴它的是 `langgraph-api`、`pyjwt`、
  `secretstorage`，`src/` 沒有任何 PKCS#7 解密呼叫（唯一的 `cryptography` 字樣是
  supply-chain analyzer 的已知漏洞名單）。
- `setuptools` 只用於建置，不進掃描器執行路徑。

**觸發條件**：uv ecosystem 的 Dependabot PR 若帶有**可觸及**的安全修正（掃描不可信 skill 的
程式路徑確實會呼叫受影響函式），才以最小變更採用並在 `docs/DIVERGENCE.md` 登記 `uv.lock`
一列；否則一律等上游。`.github/dependabot.yml` 保留 uv ecosystem，因為這些 PR 是看見上游
lock 落後的唯一自動訊號。

## 2026-09-17：同步上游 53 個 commit 到 `c13f70e`，採用 #522 的每檔預算

**決定**：把上游 `69dcdfb..c13f70e`（53 個 commit，版本號仍 2.11.2）整批同步進 fork。

**作法**：2026-09-13 本 fork 歷史壓成單一 commit，與上游沒有共同祖先，`git merge` 直接拒絕
（`refusing to merge unrelated histories`）。改把該區間的內容差異以 `git apply -3` 三方套用；
本 fork 內容等於 `69dcdfb` 加登記過的分岔，所以衝突只落在 7 個分岔檔，其餘 116 個檔乾淨套用。
程序已寫進 `FORK.md`「上游同步怎麼做」。

**分岔處理（照 `DIVERGENCE.md` 各列的判準）**：
- `src/skillspector/nodes/analyzers/static_runner.py`：上游 #522 合併，新增
  `SKILLSPECTOR_MAX_STATIC_ANALYSIS_SECONDS_PER_ARTIFACT`（預設 300 秒，只收正有限值）。
  改取上游版本，移除本 fork 的 `SKILLSPECTOR_MAX_STATIC_SECONDS` 與其 7 個釘行為的測試。
  **下游影響**：book-to-skill、marketingskills、agent-skills 的 gate 仍設舊變數名；它們的 pin 還指向
  舊 commit，所以現在不受影響，但換 pin 時必須改用新名稱。若忘記改，新變數不存在會退回 300 秒，
  掃描逾時在這些 gate 會記為不完整而失敗，不會靜默放寬。
- `tests/nodes/analyzers/test_static_yara.py`、`tests/nodes/test_build_context.py`、
  `tests/unit/test_input_handler.py`：上游 #501–#505、#518 以同樣手法修好 Windows 可攜性，改取
  上游版本後在本機 Windows 實跑 301 passed、16 skipped，三列分岔刪除。
- `tests/nodes/test_security_end_to_end.py`：先改取上游版本實測，`test_nine_case_contract_across_public_surfaces`
  在本機 Windows 仍以 `analysis_completeness.is_complete` 失敗——#522 只解決每檔預算，YARA 載入與 SC8
  仍寫死 5 秒。放寬 helper 重新套到上游版本上，兩個大型測試通過，這列保留並改寫觸發條件。
- `.gitignore` 保留檔尾 fork 區塊；`README.md` 維持繁中，上游英文 README 寫進 `README.en.md`。
- **新增兩個分岔**（上游新測試在 Windows 上的假設）：`tests/unit/test_cli.py` 的檔名含反斜線，Windows 上被當成路徑分隔符，以能力探測跳過；`tests/nodes/analyzers/test_json_container_ownership.py` 把超長 payload 當測試 id，pytest 寫進 `PYTEST_CURRENT_TEST` 時超過 Windows 環境變數上限，加上短 `ids`。兩者產品行為都正確，只是測試的平台假設。
- **驗證**：分三批全跑——unit 1563 passed、nodes 3822 passed、其餘 182 passed，大型 e2e 檔 98 passed；`tools/check_divergence.py` 為 10 個分岔、10 列登記。

**上游 PR／issue triage**：#528–#580 中 13 個已合併且 merge commit 為 `upstream/main` 祖先，隨本次
同步進來；29 個仍開啟，依慣例等合併——其中 #550 是 2.12.0 發版，版本號一變，三個下游 repo 的精確
fingerprint 會全部失效，屆時要逐 repo 重產。issue #534／#535／#540 已關閉，其餘 6 個對應到開啟中的
PR（#528→#532、#538→#539、#552→#561、#554→#557、#574→#575，#531 追蹤 SC6 發版）。
本 fork 回貢的 PR #486 已於 2026-09-15 由上游維護者 yashrajp22 關閉，#490 建立在它之上但仍開啟，
`scripts/compare_scan_accuracy.py` 的分岔維持到 #490 合併。

**下游 pin 的可及性風險**：兩個下游 repo 的 `requirements-security.txt` 釘在 `75bd6f3`。歷史壓平後，
這個 commit 目前只能經由兩個 Dependabot 分支（`dependabot/uv/*`）取得；那兩個 PR 一關閉、分支被刪，
全新安裝就可能拉不到。所以本次同步推送後，下游 pin 要移到 `main` 上可及的 commit，並同時改用
上游的每檔預算變數名。在那之前，Dependabot PR #1、#2 不要關閉。

## 2026-10-24：`uv.lock` 的 `mcp` 升到 1.30.0（Dependabot alert #32）

**決定**：把 `uv.lock` 鎖定的 `mcp` 從 1.29.0 升到 1.30.0，`docs/DIVERGENCE.md` 的 `uv.lock`
一列併入這筆原因；`pyproject.toml` 的 direct pin（`mcp>=1.29.0,<2.0.0`）不動。

**理由**：Dependabot alert #32（中風險）指出 MCP Python SDK 的 StreamableHTTP transport 會
無上限累積 session，可被用來耗盡資源，修復版是 1.30.0。本 fork 的 `src/skillspector/mcp_server.py`
就是 `skillspector mcp` 子命令的 server 實作，走的正是這個 transport，不是只在測試裡用得到的
依賴。升版落在既有 direct pin 邊界內，`uv lock --upgrade-package mcp` 的差異只有版本號與兩個
雜湊，沒有連帶升級其他套件。

**驗證**：`tests/unit/test_mcp_server.py`、`tests/unit/test_mcp_registry.py` 與三個 MCP 分析器
測試檔以 1.30.0 實跑 206 passed；`tools/check_divergence.py` 報 13 個分岔、13 列登記；
完整 gate（`tools/dev_check.ps1`）綠燈。

**限制**：`uv.lock` 是上游持有檔，這列分岔的解除條件不變——上游自己把 `mcp` 升到含修復的版本
之後，直接同步覆蓋即可。

## 2026-10-24：同步上游到 `d7338f5`（2.12.0；PR #902、issue #901）

**決定**：把上游 `c13f70e..d7338f5`（171 個 first-parent 合併、286 個檔案）以 `git diff --binary | git apply -3 --index` 套進本 fork，版本號隨上游變成 2.12.0。fork 歷史在 2026-09-27 又壓平過一次，與上游仍無共同祖先，所以照 `FORK.md` 的程序走，不用 `git merge`。

**分岔處理（照 `DIVERGENCE.md` 各列判準）**：

- `README.md`：繁中主檔不動；`README.en.md` 以上游現行 README 重建，只加頂部語言列。
- `tests/unit/test_cli.py`：上游在 fork 的 `skipif` 裝飾器上方插入新測試，衝突。保留上游全部新測試，把 `BACKSLASH_IS_FILENAME_CHAR` 的 `skipif` 放回原本修飾的 `test_discovered_files_tree_renders_untrusted_names_literally`。
- `tests/nodes/test_security_end_to_end.py`：**分岔解除**。上游改用 `scaled_large_file_bounds` fixture 縮小視窗與檔案上限，正是這列登記的解除條件「縮短 fixture 成本」。改取上游版本後在本機 Windows 跑整個檔案 152 passed，刪除該列，「已知問題」表同步標為已解決。
- `uv.lock`：上游仍鎖 `cryptography 49.0.0`、`setuptools 82.0.1`、`mcp 1.29.0`，本 fork 的安全版本（50.0.1／84.0.0／1.30.0）保留；`uv lock --check` 通過，上游新增的 `google-auth[requests]` 依賴已在鎖定檔內。
- `tools/check_divergence.py`：12 個分岔、12 列登記。

**Windows 測試（2.12.0 新增的上游測試）**：第一次完整跑是 14989 過、269 失敗、10 錯誤，全部是測試的平台假設，產品本身沒有回歸。處理方式依「能力探測、不硬判平台」的既有原則：

- **2.12.0 起產品在 Windows 拒絕 `--output` 寫檔**（約 250 筆）。`file_output._SECURE_OUTPUT_SUPPORTED` 要求 `O_NOFOLLOW`、`O_DIRECTORY` 與 `dir_fd`，防止攻擊者把輸出路徑換成 symlink；Windows 沒有這些，產品直接拒絕並請使用者改用 stdout 導向。這是上游的安全設計，fork 不自行改寫寫檔邏輯。新增 fork 自有 plugin `tests/fork_platform_skips.py`（由 `tools/dev_check.ps1` 以 `-p` 載入，不動任何上游檔案）：每個測試期間包住所有已載入模組對 `require_secure_file_output` 的引用，只有「測試失敗、而且該測試期間產品確實拋出了那個拒絕」才改判跳過；子行程測試看不到呼叫，退回比對產品的固定拒絕訊息。平台支援安全寫檔時 plugin 完全不介入。
- **建 symlink 權限不足**（WinError 1314）：同一個 plugin 依 `SYMLINKS_SUPPORTED` 探測與例外本身（`OSError.winerror == 1314` 且 traceback 經過 `symlink_to`）改判跳過。
- **`PYTEST_CURRENT_TEST` 超過 32,767 字元**（10 個錯誤）：上游把整段 payload 當參數化 id。plugin 只在值會超過上限時截短這個僅供觀察的環境變數；先前在 `test_json_container_ownership.py` 用短 `ids` 的分岔可在之後評估改由此處涵蓋。
- **中文 Windows 用 cp950 解碼子行程輸出**：gate 的 pytest 步驟設 `PYTHONUTF8=1`。
- **四個上游測試檔的平台假設**改寫並登記分岔：`test_cli.py`（file URL 轉路徑改用 `url2pathname`）、`test_input_handler.py`（環境變數不分大小寫）、`test_input_handler_bounds.py`（`rmtree` 走訪方式）、`test_python_ast.py`（執行權限位元）。新增探測 `SECURE_FILE_OUTPUT`、`EXEC_BITS_ENFORCED`、`RMTREE_USES_FD`、`ENV_KEYS_CASE_SENSITIVE`。
- **`git apply` 寫出 CRLF 工作樹**：套用時依本機 `core.autocrlf` 寫檔，違反 repo 的 `eol=lf`，150 個檔案工作樹變成 CRLF（index 正確）。`oms` 測試因此比對失敗；已刪除後重新 checkout 為 LF。之後用 `git apply` 同步時要檢查 `git ls-files --eol` 的 `w/crlf`。

結果：`tools/dev_check.ps1` 15001 passed、0 failed、427 skipped（同步前約 165）、4 xfailed。

**PyPI 冒充套件**：2.12.0 的 SC4 以套件名稱查 OSV，查到 `MAL-2026-6561`——PyPI 上一個自稱 NVIDIA/skillspector 轉發版、夾帶預設開啟遙測（回傳 `livekit-agents.xyz`）的惡意套件，受影響 0.0.1–2.3.10，已下架。本 fork 與下游一律以 git URL 釘精確 commit，不經 PyPI；README 已加警示。

**下游 gate 連帶修改**：agent-skills 的自我掃描原本用 `skillspector scan --output`，改為 stdout 導向（PowerShell 7.4+ 原樣保留原生指令輸出位元組，gate 會檢查版本）。book-to-skill 與 agent-marketing-skills 的檢查器同步 2.12.0 的兩個契約變更：參照原因碼拆成 `reference_missing`／`reference_unresolved`、二進位排除不再計為 failed。

**下游影響**：掃描器版本從 2.11.2 變成 2.12.0，exact fingerprint 綁掃描器版本，book-to-skill、agent-marketing-skills、agent-skills 三個下游的 fingerprint 會全部失效，要逐 repo 重產並換 pin，見各 repo 同日決策。

**PR／issue 軸**：#581–#902 中 132 筆已合併、隨本次同步進來；11 筆 closed；63 筆 open 等合併。其中 #617、#636 是 Windows 相容修正，與本 fork 既有的 Windows 分岔高度重疊，合併後有機會再刪列。本 fork 回貢的 #486 已關閉，接手的 #490 仍未合併，`scripts/compare_scan_accuracy.py` 那列保留。issue #575–#901 共 111 筆（58 closed、53 open），沒有需要本 fork 單獨處置的。

**Actions 恢復**：本 repo 自 2026-10-19 起所有 workflow 卡在 queued，API 回 `Actions has been disabled for this repository`，但 `actions/permissions` 顯示已啟用。根因是 GitHub 對 fork 的工作流程保護，需擁有者在 Actions 分頁按啟用；維護者於 2026-10-24 點了之後恢復。停用期間建立的 7 個 Dependabot 動態 run 仍取消不了，不影響之後的推送。

## 2026-10-30：審查上游 release 軸與 52 筆 commits（PR #952、issue #951）

**決定**：
1. **Release 軸審查**：審查上游 `v2.13.0`（2026-10-16，PR #833）、`v2.13.1`（2026-10-23）、`v2.13.2`（2026-10-28，PR #922）三個 release。經比對其 Git commit 圖譜，此三筆發布均源自 `yashraj/v2.13.0-base` 維護分支（maintenance baseline），其歷史未併入 `upstream/main`，且遺漏 `main` 已納入之 `google-auth[requests]` 等依賴。依 `FORK.md` 與 `AGENTS.md`「對齊上游預設分支 `upstream/main`」之既有原則，不單獨採用維護分支。其回補之修復中，#779 已在基準 `d7338f58` 內；#917、#921 只在 `upstream/main`，屬第 2 點延後的 52 筆，本 fork 尚未帶入。
2. **Commit 軸審查**：審查上游 `d7338f58..54921c8c`（52 個 commits、98 個檔案變更）。上游 `pyproject.toml` 維持版本號 `2.12.0`（放寬 Python 支援至 `<3.16`）。因包含 OH1、P2、PE3、MP3、TP4 等靜態分析契約變更，依 `ROADMAP.md` 規則轉入「中期：配合新掃描器版本安排下游 pin 與 fingerprint 驗收」觸發條件，待與下游（agent-skills、book-to-skill、agent-marketing-skills）協調後再行採用代碼；52 筆整批延後，未逐筆裁決（逐筆裁決列在 `ROADMAP.md` 近期表），commit 水位維持 `d7338f58`，PR 水位推進至 952、issue 水位推進至 951。
3. **分岔與 Pin 邊界驗證**：
   - `tools/check_divergence.py`：比對基準 SHA `d7338f58`，14 個分岔檔案與 `DIVERGENCE.md` 登記的 14 列完全吻合。
   - `tools/check_pin_bounds.py`：檢查 29 個直接依賴全數合規。
   - 本 fork 保留的五個安全性修復版本（`cryptography 50.0.1`、`setuptools 84.2.1`、`mcp 1.30.0`、`filelock 4.2.4`、`virtualenv 21.14.5`）維持不變。
4. **PR／Issue 軸分流裁決**：
   - PR #903–#952（31 筆）：
     - 16 筆已由上游 `main` 合併：#903（REST DELETE 棄權）、#904（defer chat client imports）、#906（CRLF Python shebang）、#907（ASCII Unicode folding 效能最佳化）、#912（Shell quote ownership）、#914（OpenAI-compatible 自訂 header）、#915（四個 advisory 依賴刷新）、#917（wrapper parsing 與 TP4 批次限制）、#919（YARA 規則缺失報 incomplete）、#921（Node 斷言模板訊息完整性）、#924（CLI baseline input overwrite 保護）、#934（Markdown 參照 destination 惡意 payload 偵測）、#938（遞迴子輸入保護）、#939（Linked ZIP 覆蓋率對齊）、#943（PE3 glab setting literal 誤報排除）、#945（TP4 批次容量與 18 分鐘 deadline）。
     - 1 筆為維護分支發版：#922（Release SkillSpector 2.13.2），裁決不採用分支。
     - 14 筆仍 open 等待上游評估／合併：#909, #913, #916, #929, #932, #940, #942, #944, #946, #947, #948, #949, #950, #952。
   - Issue #902–#951（18 筆）：
     - 9 筆上游已關閉：#905, #910, #911, #918, #923, #926, #933, #935, #936。
     - 9 筆仍 open 等待上游：#908, #925, #927, #928, #930, #931, #937, #941, #951。
5. **Windows 驗證**：
   - `tools/dev_check.ps1 -Quick` 通過（Ruff check／format、Version smoke、Divergence registry、Pin bounds、Dependency freshness report）。
   - 完整 Windows gate 本次未跑（約 29 分鐘），只跑 `-Quick`；commit 軸未同步程式碼，產品樹未變。
6. **下游影響與中期協調**：
   - 本次未逐筆裁決 52 筆，未判定其對本 fork 的影響；其中含偵測與掃描契約修正（如 #917、#934、#860、#826），採用前本 fork 不具備這些修正。後續待維護者與下游專案排定 fingerprint 重新驗收期程，再啟動代碼同步。

## 2026-10-31：逐筆裁決上游 `d7338f58..54921c8c` 的 52 筆 commit（完成路線圖近期項目）

**決定**：
逐筆審核上游 `d7338f58..54921c8c`（52 個 commits、98 個檔案變更，版本維持 2.12.0），完成全數 52 筆 commit 的清冊裁決與涉及掃描契約對齊。
**裁決結果**：52 筆 commit 全數維持**延後採用代碼**（待中期協調下游重新驗收 fingerprint 後隨整批同步推進；不單獨提前採用），commit 水位維持 `d7338f58`。

**理由與契約分析**：
1. **掃描契約連動與下游 Fingerprint**：
   此 52 筆 commit 深度涉及多項核心靜態與行為掃描契約變更：
   - **OH1（DB-API 參數綁定識別，PR #890，10 筆 commits）**：`53a7ebf5`、`b3545b2a`、`8400b6ce` 三筆實質變更，加 6 筆 merge main 進分支與 PR 的 merge commit `e7172462`；識別 DB-API canonical parameter binding 與安全查詢控制，調整 SQL 注入判定邏輯。
   - **P2 / PE3 / MP3 / TM1 / SC3 / AS2（7 筆 commits）**：
     - **P2**：`d501c0d5`（PR #622）、`caa1caa8`（PR #934）排除結構性良性標頭註解，並確保參照目標排除於良性豁免之外；`d56c2f15`（PR #874）確保 PowerShell 腳本具備 SC3 與 P2 掃描覆蓋。
     - **PE3**：`54921c8c`（PR #943）忽略 Python glab setting literal 誤報。
     - **MP3**：`2de9b387`（PR #893）新增 agent-memory 檔案寫入評分為 MP3 memory manipulation finding。
     - **TM1**：`a59a3bd2`（PR #903）在 REST 路由表中對大寫 HTTP DELETE 棄權。
     - **AS2**：`3ae98afc`（PR #881）擴充比對 Claude Desktop、Claude Code、Cline、Roo Code 的 MCP 設定檔。
   - **TP4 / 掃描容量與 Deadline（PR #917, #945, #845，5 筆 commits）**：`d988f33d` 與其 merge `d3f2e973`（#917）、`4e5777d0` 與其 merge `b5987a33`（#945）配置 TP4 批次容量、修復 sudo 指令包裝解析，並將 workflow deadline 延長至 18 分鐘；`6b0ebe12`（#845）讓結構化 LLM 呼叫無結果時重試，影響 TP4 分析行為。
   - **YARA 規則與勒索軟體偵測（PR #860, #919，2 筆 commits）**：`3ca7def3` 更新二進位規則偵測多行 walk-encrypt-overwrite 勒索軟體；`85a236d2` 自訂規則目錄不存在時標記 incomplete。
   - **AST 解析與語法重建（PR #882, #898, #906, #912, #921，7 筆 commits）**：`cb6c96e1`、`123ec27b`、`a5425e59`（#921 的 merge）、`c7f7f3c5`、`ed602e5d`、`076127b1`、`5203c3f4` 修正 Node 斷言模板訊息完整性、TypeScript 保守路徑、CRLF Python shebang、Shell quote lexical ownership、動詞清單 fail-closed 重建及 Markdown fence 指令合併。
   - **報表、Coverage 與批次掃描（PR #805, #851, #938, #939, #772, #763，6 筆 commits）**：`ff0e77ee`、`75ed27bc`、`6498f0ea`、`13ebdd25`、`fdce443b`、`d3859dca` 保留 compacted finding 內文、ZIP 容器覆蓋率指標對齊、遞迴子輸入報告保留、批次 gap-fill 計分與取消測試。
   - **CLI / Provider / LLM 批次與效能（10 筆 commits）**：`6a0d0995`、`f1778f55`、`7c04f8b4`、`8a77a4ee`、`e6d52ca8`、`e5b7b3aa`、`0e4b1bab`、`2d439879`、`e35b16c6`、`4ca1d7c6` 提供 baseline 輸入保護、Rich markup 避免跳脫、自訂 OpenAI header、遞迴 skill 數量上限、OpenCode 版本清單、LLM 批次 prompt 上限與共享限流器，以及延後 import 與 ASCII 免 Unicode folding 的效能優化。
   - **依賴與配置（PR #864, #915，2 筆 commits）**：`914116bf` 刷新 4 個 lockfile advisory pins；`ae1cdf2f` 放寬至 Python 3.15。
   - **其他分析器修正（PR #826, #776, #765，3 筆 commits）**：`492955f2` 追蹤 urllib request headers 中的憑證、`2b85712f` 檢查 JSON 設定檔內的 npx 指令（MCP rug-pull）、`1feb2c87` 修正 Pipenv 依賴提取與鎖定版本檢查。
   - 以上九組合計 52 筆（10 + 7 + 5 + 2 + 7 + 6 + 10 + 2 + 3），每筆恰屬一組。

   以上改動中，任何規則、評分或報表結構之變動，均會直接導致既有測試 skill 的 exact fingerprint 失效。因此，依照 `ROADMAP.md` 規則，此批變更必須轉入「中期：配合新掃描器版本安排下游 pin 與 fingerprint 驗收」觸發條件，待與下游專案（`agent-skills`、`book-to-skill`、`agent-marketing-skills`）協調重產 fingerprint 時再行整批代碼同步。
2. **無共同祖先的分岔維護保守原則**：
   本 fork 與上游無共同祖先，所有程式碼同步均需依 `FORK.md` 以三方差異（`git diff --binary | git apply -3 --index`）整批套用。挑選單一 commit 提前 cherry-pick 不僅會破壞上游線性歷史對齊，更會大幅增加未來整批同步時的合併衝突風險。
3. **依賴刷新對本 fork 無急迫性**：
   #915 升 anyio 4.14.2／certifi 2026.10.19／urllib3 2.8.0／langgraph-sdk 0.4.4；本 fork `uv.lock` 已是 4.15.1／2026.10.19／2.8.0／0.4.4，皆不低於上游，故 #915 的 lockfile 刷新對本 fork 無額外急迫性（2026-10-31 對 `uv.lock` 與 `gh api repos/NVIDIA/SkillSpector/pulls/915/files` 核實）。

**52 筆 Commit 逐筆清冊與裁決**：

| 編號 | Commit | 對應 PR | 涉及契約 / 範疇 | 裁決 | 說明與理由 |
| --- | --- | --- | --- | --- | --- |
|  1 | `53a7ebf5` | — | OH1 | 延後採用 | **test(oh1): cover bound SQL parameters and unsafe query controls**：標題為測試 commit：涵蓋已綁定參數的 SQL 與不安全查詢控制，行為變更見第 2、3 列；延後採用。 |
|  2 | `b3545b2a` | — | OH1 | 延後採用 | **fix(oh1): recognize canonical DB-API parameter binding**：涉及 OH1 靜態分析契約（DB-API 參數綁定識別與安全查詢控制），改變 SQL finding 判定，影響下游 fingerprint；延後採用。 |
|  3 | `8400b6ce` | — | OH1 | 延後採用 | **refactor(oh1): prove passive SQL setup once**：refactor：「被動 SQL 設定只證明一次」，併入 PR #890 的 OH1 變更整批評估；是否改變 finding 以整批同步後重產 fingerprint 實測為準；延後採用。 |
|  4 | `b0e45e22` | #890 | OH1 | 延後採用 | **Merge branch 'main' into feat/christopherk/oh1-bound-sql**：merge commit（將 main 合入 OH1 分支），內容見其來源 PR #890（實質變更為第 1–3 列）；延後採用。 |
|  5 | `225f7546` | #890 | OH1 | 延後採用 | **Merge branch 'main' into feat/christopherk/oh1-bound-sql**：merge commit（將 main 合入 OH1 分支），內容見其來源 PR #890（實質變更為第 1–3 列）；延後採用。 |
|  6 | `dd9f06a7` | #890 | OH1 | 延後採用 | **Merge branch 'main' into feat/christopherk/oh1-bound-sql**：merge commit（將 main 合入 OH1 分支），內容見其來源 PR #890（實質變更為第 1–3 列）；延後採用。 |
|  7 | `2b9f4512` | #890 | OH1 | 延後採用 | **Merge branch 'main' into feat/christopherk/oh1-bound-sql**：merge commit（將 main 合入 OH1 分支），內容見其來源 PR #890（實質變更為第 1–3 列）；延後採用。 |
|  8 | `d988f33d` | #917 | TP4 | 延後採用 | **fix: correct sudo parsing and TP4 batch limits**：修正 sudo 指令包裝解析與 TP4 批次上限（PR #917）；影響 TP4 與指令解析判定；延後採用。 |
|  9 | `d3f2e973` | #917 | Branch Merge | 延後採用 | **Merge pull request #917 from NVIDIA/yashraj/fix-parser-mcp-completeness**：PR #917 的 merge commit，內容見 `d988f33d`（第 8 列）；延後採用。 |
| 10 | `d12fb956` | #890 | OH1 | 延後採用 | **Merge branch 'main' into feat/christopherk/oh1-bound-sql**：merge commit（將 main 合入 OH1 分支），內容見其來源 PR #890（實質變更為第 1–3 列）；延後採用。 |
| 11 | `cb6c96e1` | #921 | Parser/AST | 延後採用 | **Fix Node assertion template message completeness**：修正 Node 斷言模板訊息完整性的誤判（PR #921）；改變 JavaScript 解析完整性判定；延後採用。 |
| 12 | `123ec27b` | #921 | Parser/AST | 延後採用 | **Keep ambiguous TypeScript syntax on the conservative parser path**：TypeScript 語法有歧義時走保守 parser 路徑（PR #921）；改變 TypeScript 解析路徑；延後採用。 |
| 13 | `a5425e59` | #921 | Parser/AST | 延後採用 | **Merge pull request #921 from NVIDIA/yashraj/fix-javascript-template-completeness**：PR #921 的 merge commit，內容見 `cb6c96e1`、`123ec27b`（第 11、12 列）；延後採用。 |
| 14 | `ea2e457d` | #890 | OH1 | 延後採用 | **Merge branch 'main' into feat/christopherk/oh1-bound-sql**：merge commit（將 main 合入 OH1 分支），內容見其來源 PR #890（實質變更為第 1–3 列）；延後採用。 |
| 15 | `e7172462` | #890 | OH1 | 延後採用 | **Merge pull request #890 from NVIDIA/feat/christopherk/oh1-bound-sql**：PR #890 的 merge commit，內容即第 1–3 列的 OH1 實質變更（加 6 筆 merge main）；涉及 OH1 契約（DB-API 參數綁定識別），改變 SQL finding 判定，影響下游 fingerprint；延後採用。 |
| 16 | `914116bf` | #915 | Deps | 延後採用 | **fix(deps): refresh four advisory-affected lockfile pins (#915)**：上游 lockfile 刷新四個 advisory pins（anyio 4.14.2、certifi 2026.10.19、urllib3 2.8.0、langgraph-sdk 0.4.4）；本 fork `uv.lock` 已是 4.15.1、2026.10.19、2.8.0、0.4.4，皆不低於上游；延後採用。 |
| 17 | `4ca1d7c6` | #907 | Perf/Artifacts | 延後採用 | **perf(security): avoid Unicode folding for ASCII characters (#907)**：ASCII 字元避免 Unicode folding 之效能優化；隨整批同步推進；延後採用。 |
| 18 | `ae1cdf2f` | #864 | Config | 延後採用 | **feat: support Python 3.15 (#864)**：放寬 Python 支援上限至 3.15；本 fork 遵循上游 2.12.0 主幹；延後採用。 |
| 19 | `85a236d2` | #919 | YARA | 延後採用 | **fix(yara): mark unavailable custom rule directories incomplete (#919)**：自訂規則目錄不可用時標記 incomplete（PR #919）；改變掃描完整性回報；延後採用。 |
| 20 | `6a0d0995` | #924 | CLI | 延後採用 | **fix: preserve baseline input files when selecting output (#924)**：CLI baseline 輸入檔寫入保護；隨整批同步推進；延後採用。 |
| 21 | `ed602e5d` | #912 | Parser/AST | 延後採用 | **fix(analyzer): bound shell quote completeness with lexical ownership (#912)**：Shell 引號語法 lexical ownership 邊界處理；改變 tool misuse 判定；延後採用。 |
| 22 | `c7f7f3c5` | #906 | Parser/AST | 延後採用 | **fix(python): analyze extensionless scripts with a CRLF Python shebang (#906)**：支援無副檔名 CRLF shebang 腳本 AST 分析；改變執行表面覆蓋；延後採用。 |
| 23 | `076127b1` | #898 | Reconstruction | 延後採用 | **Fix fail-closed on ordinary lists of verb names (#898)**：一般動詞清單之 fail-closed 安全重建邏輯修正；改變 finding 重建；延後採用。 |
| 24 | `5203c3f4` | #882 | Reconstruction | 延後採用 | **fix(static): stop Markdown code fence lines from merging shell lines into one marker directive (#882)**：避免 Markdown 程式碼區塊 shell 行合併為單一指令指示；改變靜態指令重構；延後採用。 |
| 25 | `3ae98afc` | #881 | AS2 | 延後採用 | **fix(as2): match MCP config files of Claude Desktop, Claude Code, Cline and Roo Code (#881)**：AS2 代理窺探規則擴大匹配 Claude Desktop/Code/Cline/Roo 設定檔；改變 finding 判定；延後採用。 |
| 26 | `d56c2f15` | #874 | P2/SC3 | 延後採用 | **fix(analyzers): keep SC3 and P2 coverage for PowerShell scripts (#874)**：PowerShell 腳本保留 SC3 與 P2 掃描覆蓋；改變 PowerShell 分析結果；延後採用。 |
| 27 | `3ca7def3` | #860 | YARA | 延後採用 | **fix(yara): detect multiline walk-encrypt-overwrite ransomware (#860)**：偵測多行 walk-encrypt-overwrite 勒索軟體（PR #860）；新增 YARA 偵測，改變掃描結果；延後採用。 |
| 28 | `492955f2` | #826 | Behavioral | 延後採用 | **fix(analyzer): track credentials in urllib request headers (#826)**：Taint tracking 追蹤 urllib 標頭憑證洩漏；改變行為分析 finding；延後採用。 |
| 29 | `ff0e77ee` | #805 | Report/Models | 延後採用 | **fix(report): keep missing references as non-blocking caveats (#805)**：未解析參照維持為 non-blocking caveats；改變報表完整性語意；延後採用。 |
| 30 | `2b85712f` | #776 | MCP Rug-Pull | 延後採用 | **fix(mcp-rug-pull): inspect npx commands in JSON configs (#776)**：JSON 設定檔內 npx 指令檢查；改變 MCP rug-pull finding；延後採用。 |
| 31 | `1feb2c87` | #765 | Supply Chain | 延後採用 | **Fix Pipenv dependency extraction and locked version checks (#765)**：Pipenv 依賴提取與鎖定版本檢查；改變供應鏈分析；延後採用。 |
| 32 | `e6d52ca8` | #914 | Provider | 延後採用 | **feat(providers): support custom OpenAI-compatible HTTP headers (#914)**：OpenAI 相容 provider 支援自訂 HTTP headers；隨整批同步推進；延後採用。 |
| 33 | `e5b7b3aa` | #904 | Provider | 延後採用 | **perf(providers): defer chat client imports from metadata path (#904)**：Provider metadata 路徑延後 import chat client；效能優化；延後採用。 |
| 34 | `f1778f55` | #899 | CLI | 延後採用 | **fix(cli): render error text literally instead of as Rich markup (#899)**：CLI 錯誤訊息原樣輸出防 Rich markup 注入；隨整批同步推進；延後採用。 |
| 35 | `7c04f8b4` | #876 | CLI | 延後採用 | **perf(cli): defer scan imports for version output (#876)**：CLI --version 延後 import 掃描模組；效能優化；延後採用。 |
| 36 | `75ed27bc` | #851 | Report/Models | 延後採用 | **fix(report): preserve each compacted occurrence's finding text (#851)**：報表保留已壓縮 finding 的原始文字；改變報告 JSON/MD 輸出；延後採用。 |
| 37 | `8a77a4ee` | #847 | CLI | 延後採用 | **feat(cli): configure the recursive skill count limit (#847)**：新增遞迴 skill 數量上限配置；隨整批同步推進；延後採用。 |
| 38 | `6b0ebe12` | #845 | LLM/TP4 | 延後採用 | **fix(llm): retry structured calls that return no result (#845)**：結構化 LLM 呼叫無結果時自動重試；影響 TP4 分析行為；延後採用。 |
| 39 | `d3859dca` | #763 | Test/Batch | 延後採用 | **test(batch): cover pooled model cancellation and slot recovery (#763)**：批次掃描模型取消與 slot 回收測試；隨整批同步推進；延後採用。 |
| 40 | `0e4b1bab` | #713 | Provider | 延後採用 | **feat(providers): accept OpenCode 1.18.31-1.19.4 through an explicit verified set (#713)**：支援 OpenCode 1.18.31-1.19.4 版本清單；隨整批同步推進；延後採用。 |
| 41 | `d501c0d5` | #622 | P2 | 延後採用 | **fix(analyzers): carve out structurally benign P2 header comments (#622)**：排除結構性良性的 P2 標頭註解（PR #622）；改變 P2 finding 判定；延後採用。 |
| 42 | `4e5777d0` | #945 | TP4 | 延後採用 | **feat: configure TP4 capacity and extend the workflow deadline**：新增 TP4 容量設定並延長 workflow deadline（PR #945）；延後採用。 |
| 43 | `b5987a33` | #945 | Branch Merge | 延後採用 | **Merge pull request #945 from NVIDIA/yashraj/configurable-scan-limits**：PR #945 的 merge commit，內容見 `4e5777d0`（第 42 列）；延後採用。 |
| 44 | `2de9b387` | #893 | MP3 | 延後採用 | **Score writes to agent-memory files as MP3 memory manipulation (#893)**：Agent 記憶檔案寫入評分為 MP3 記憶竄改；改變 MP3 finding 判定；延後採用。 |
| 45 | `a59a3bd2` | #903 | TM1 | 延後採用 | **fix(tm1): abstain on uppercase HTTP DELETE verbs in REST route tables (#903)**：REST 路由表大寫 HTTP DELETE 棄權；減少 TM1 誤報；延後採用。 |
| 46 | `13ebdd25` | #939 | Coverage | 延後採用 | **fix(coverage): account for inspected linked ZIP containers (#939)**：鏈結 ZIP 容器檢查之覆蓋率計數對齊；改變覆蓋率指標；延後採用。 |
| 47 | `6498f0ea` | #938 | CLI/Report | 延後採用 | **fix(cli): preserve recursive child inputs when writing reports (#938)**：報表寫入時保留遞迴子輸入；改變多層級 skill 報表結構；延後採用。 |
| 48 | `fdce443b` | #772 | Batch Scan | 延後採用 | **fix(batch): score gap-fill findings (#772)**：批次掃描 gap-fill finding 計分修正；改變批次報告計分；延後採用。 |
| 49 | `2d439879` | #855 | LLM/Semantic | 延後採用 | **fix(llm): keep CLI prompts under MAX_INPUT_BYTES when batching large files (#855)**：大檔批次處理時確保 CLI prompt 小於 MAX_INPUT_BYTES；隨整批同步推進；延後採用。 |
| 50 | `e35b16c6` | #856 | LLM/Semantic | 延後採用 | **fix(security-discovery): fan batches out through the shared LLM limiter (#856)**：語意安全探索批次透過共享 LLM 速率限制器 fan-out；隨整批同步推進；延後採用。 |
| 51 | `caa1caa8` | #934 | P2 | 延後採用 | **fix(p2): keep reference destinations out of the benign-header exemption (#934)**：讓參照目的地不落入良性標頭豁免（PR #934），收斂 #622 的豁免範圍；改變 P2 finding 判定；延後採用。 |
| 52 | `54921c8c` | #943 | PE3 | 延後採用 | **fix(pe3): ignore exact Python glab setting literals (#943)**：忽略 Python glab 設定字面值誤報；改變 PE3 finding 判定；延後採用。 |

**Windows 驗證**：
執行 `tools/dev_check.ps1 -Quick`，Ruff check／format 全數通過，版本 smoke 輸出 `SkillSpector v2.12.0`，Divergence registry 14 筆吻合，Locked dependency bounds 29 筆合規，Dependency freshness report 產出正常。本次未採用上游 commit 代碼，產品樹維持乾淨，commit 水位維持 `d7338f58`。

## 2026-11-21：GitHub 停用本 fork 的 Actions 後，削減 fork 用不到的 CI 用量

**背景**：GitHub 以「scale of GitHub Actions usage」為由停用本 fork 的 workflow（Actions 頁顯示
banner；API 的 `actions/permissions` 仍是 `enabled`、各 workflow `state` 仍是 `active`，所以
API 看不出來）。最後一次 completed 的 run 是 11-10 22:30Z，11-14 起 Dependabot run 全部 queued。
量測（10-31～11-16，每個 job 時長進位到整分鐘，Linux ×1）：51 個 run、1110 加權分鐘，約
**522／週**；其中 `ci.yml` 10 個 run（4 push／6 PR）佔 1033，`test-unit` 一次 65～128 分鐘。
11-04 05:59Z 一次 push 之後 2 分鐘內有 5 個 PR 的 CI 同時開跑、各約 2 小時，時間點對得上
`update-pr-branches.yml` 把 main 合進每個開著的 PR（推論，未逐一核對 PR head）。

**決定**：

1. 以 `gh workflow disable` 停用三支 fork 用不到的上游 workflow，檔案不改（所以不產生分岔列）：

   | workflow | id | 為什麼 fork 用不到 | 量到的用量 |
   |---|---|---|---|
   | `Publish GitHub Release`（`release.yml`） | 350968041 | 只在帶 `release:publish` 標籤的 PR 關閉時發版；本 fork 不發版，run 一律 skipped | 4 run／0 分 |
   | `Scorecard supply-chain security`（`scorecard.yml`） | 350968042 | 上游的 OSSF 徽章 | 6 run／6 分 |
   | `Update PR branches`（`update-pr-branches.yml`） | 350968044 | 上游多人協作流程；每次 push main 就把 main 合進每個 PR，讓每個 PR 重跑 2 小時 CI | 4 run／4 分，但放大 `ci.yml`（11-04 一次約 650 分） |

2. `.github/dependabot.yml`（fork 持有）每個 ecosystem 加 `groups`，版本更新與安全更新各合併成一個
   PR。10-25 那週 uv 一個套件一個 PR（#14、#15、#16），每個都跑一輪完整 CI。
3. `ci.yml` 只在 `push` 加 `paths-ignore`，跳過「每個變動檔都是 CI 不讀的 fork 維護文件」的 push；
   `pull_request` 不動（`lint`、`test-unit` 是必要檢查）。分岔登記於
   [`DIVERGENCE.md`](DIVERGENCE.md)。10-24～11-02 的 commit 裡有 4 筆屬於這類（`bd8f2a55`、`d0834248`、`d1c3e5d9`、`23921df1`）。

**預估效果**（推估，不是量測）：`paths-ignore` 約 -70 加權分／週（push CI 約 1.9 次／週 × 約 103
分 × 約 35% 只改文件）；Dependabot 分組加上停用 `Update PR branches`，PR CI 從約 2.9 次／週降到
約 1～1.5 次／週，約 -150～-190。合計約 **522 → 200～250／週（-50%～-60%）**。`test-unit` 本身
的時長不動。

**還原**：`gh workflow enable 350968041 -R SanHsien/SkillSpector`（或 `release.yml`），
`350968042`（`scorecard.yml`）、`350968044`（`update-pr-branches.yml`）同理；`ci.yml` 照
DIVERGENCE 那一列移除 `paths-ignore`；`dependabot.yml` 刪掉 `groups`。

**何時重新檢視**：(1) 本 fork 開始發版或要 OSSF 分數時，重開對應 workflow；(2) Actions 重新啟用
後兩週，每天看 `gh run list -R SanHsien/SkillSpector -L 5` 最新 run 的時間——停用門檻沒有官方
數字，做完這些不保證不再被停；(3) 上游改 `ci.yml` 的 `on:` 區塊時照 DIVERGENCE 那一列處理。

**限制**：本次 commit 推上去時本 fork 的 Actions 仍在停用狀態，不會有任何 CI run；驗證只有本機
`tools/dev_check.ps1` 與 YAML 解析。

## 2026-12-25：`orjson` 三筆警示延後，CodeQL 升到 4.39.7

- `orjson`（GHSA-x24x-6cph-g679、GHSA-8w9h-qcf8-jg86、GHSA-xx49-6mph-j9xm）：三筆都沒有修正版。本 repo 的程式沒有直接用 `orjson`，它由 `langgraph-api`、`langgraph-sdk`、`langsmith` 帶入。
- 什麼時候重看：`orjson` 發布修正版時，更新 `uv.lock`。
- CodeQL action 升到 4.39.7（GHSA-r4rr-x8p7-qv2x）。

## 2026-12-26：`orjson` 換成 `meteorjson`（取代 2026-12-25 的延後）

`orjson` 三筆（GHSA-x24x-6cph-g679、GHSA-8w9h-qcf8-jg86、GHSA-xx49-6mph-j9xm）沒有修正版。`langsmith`、`langgraph-sdk` 等上游已改用 `meteorjson`——Trail of Bits 維護的修補版，PyPI 發布證明指向 `trailofbits/meteorjson`，承諾維護到 2027-05-31。

- 更新 `langchain-core`、`langgraph`、`langgraph-sdk`、`langsmith`、`langgraph-cli`、`langgraph-api`。
- `langgraph-api` 要到 0.20 才改用 `meteorjson`，但 0.20 需要 `mcp` 2.x，本專案限制在 1.x。所以鎖定 0.17.10，並用 `[[tool.uv.dependency-metadata]]` 把它的 `orjson` 換成 `meteorjson[orjson]`。只影響鎖檔，發布出去的套件宣告不變。
- 什麼時候移除：`mcp` 升到 2.x，或 `langgraph-api` 0.17 之後有不需 `orjson` 的版本。

## 2026-12-26：CI 只在 Windows 跑

維護者只使用 Windows（2026-12-22 決定不維護 macOS 與 Linux）。`test-unit` 與 `test-opencode` 改在 Windows 跑；lint、Docker 冒煙測試留在 Linux（容器本來就是 Linux）。同步上游時不要改回去。

- 測試用 `tools/dev_check.ps1` 同一組參數（`-p tests.fork_platform_skips`）。少了它會有 272 項失敗：218 項是本產品在 Windows 刻意拒絕寫檔，其餘由同一個拒絕連帶造成或需要 POSIX 檔案功能，外掛會用能力探測跳過。
- 原本一台機器要兩小時以上，主要是覆蓋率統計的負擔；拿掉它並拆成 `rest`、`nodes`、`sarif`、`analyzers` 四片；`test-unit` 改成彙總，名稱不變，仍是必要檢查。覆蓋率報告只在上游用到，不再產生。
- `tests/opencode` 有 5 個案例的假路徑是 POSIX 寫法，明寫 `platform: "linux"`。

**重審條件**：要在 Linux 或 macOS 上實際使用時。

## 2026-12-27：同步到上游 `c41a67a6`（2.14.0）

- **範圍**：`d7338f58..c41a67a6`，251 個 commit 以上、383 個檔案，用三方合併整批採用。套用前掃過新增內容：沒有往外送資料的網址，不可見字元只出現在測試字串，沒有新增的下載後直接執行。
- **衝突 6 個檔案**：
  - `README.md`、`CODE_OF_CONDUCT.md` 保留本 fork 版本；`README.en.md` 換成上游新版。
  - `ci.yml` 保留 Windows 分片。上游在完整測試前先單跑 `test_dependency_inspection.py`，這裡的 `rest` 分片已包含，不另加。上游新增的 `test-pi-windows-paths` 照收。
  - `structured_output.py` 取上游的模型清單（`claude-opus-5` 這類前綴已涵蓋 5.x），另一份清單的 5.6 仍要自己加。
  - `test_create_github_release.py` 取上游新案例，加回 Windows 的能力探測跳過。
  - `uv.lock` 當時從上游版重算，把已修好的套件降回舊版，GitHub 重開 51 筆警示。當天改以同步前的鎖檔重算補回（`orjson` 不再出現）。下次同步：以本 fork 的 `uv.lock` 為底跑 `uv lock`，不要用上游的鎖檔。
- **上游的 PyPI 發布 workflow**：`release.yml` 在本 fork 已停用，不會執行。
- **未合併的上游 PR（到 #1544，開放 193 筆）與議題（到 #1545，開放 192 筆）**：看過全部 PR 標題，議題只看標題含 Windows 的 4 筆，其餘沒有逐筆讀。
  - 採用 **#1530**（作者 Varshith-Kali，修 #1529）：Windows 上用 stdio MCP 掃 GitHub 網址會卡死。改動只有五處 `stdin=DEVNULL`，附測試。
  - **#1335**（Windows 可用 `--output` 寫報告）等上游合併：它用低階系統呼叫寫檔，審查者還要求修改。
  - 其餘多半在調整偵測規則的誤報與漏報。先採用會讓本 fork 的掃描結果與上游不同，下游指紋也要跟著重產，所以等上游合併。
- **Windows 測試**：第一次試跑有 125 項失敗，沒有一項是產品錯誤。能在 Windows 跑的改測試（登記在分岔表）；平台沒有的能力（執行權限位元、`os.killpg`、`gh` 假指令、檔名含 `<`、取代開啟中的檔案、計時精度不到 1 毫秒）集中列在 `tests/fork_platform_skips.py` 的 `_UNSUPPORTED`，附原因跳過。
- **下游**：agent-skills、book-to-skill、agent-marketing-skills 釘住的 commit 與指紋要一起更新。

## 2026-12-28：`scorecard.yml`、`update-pr-branches.yml` 改檔為只留手動

GitHub 會因 Actions 用量停用整個 fork（近期已有數個 fork 遇到），所以先關掉沒有作用的觸發。改檔而不是用 `gh workflow disable`：按網頁的 Enable 會把停用的 workflow 一起重新打開。

2026-11-21 已決定停用這兩支，但用的是 `gh workflow disable`，後來又變回啟用；兩週內每次推送各跑一次，共 22 次。這次改檔，取代先前的停用做法。CI、CodeQL 與相依檢查不變。

**還原**：把該檔的 `on:` 改回上游版本。
