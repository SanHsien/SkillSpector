# 路線圖

> 本 repo 後續工作的單一真相源。做完一項，就在同一個 commit 刪掉那一列；新工作只加在這裡。
> 現況段的數字是 2026-12-27 依 `main` `dce114ff` 查的快照，開工前先重查 GitHub。

## 現況
SkillSpector 是 skill 安裝前的供應鏈掃描器，提供靜態分析與選配 LLM 分析，fork 維持 Windows 驗收與明列的分岔（[AGENTS](AGENTS.md)、[分岔登記](docs/DIVERGENCE.md)）。2026-12-27：CI 只在 Windows 跑測試，分四片約 9 分鐘；Dependabot／Code scanning 告警均為 0（orjson 以 meteorjson 取代，見 [維護決策](docs/DECISIONS.md)）；修正時限將到時仍多送一次模型請求的錯誤，分岔登記多一筆。上游 commit 水位停在 `d7338f58`（2026-10-24），上游主線之後又有 268 次合併（892 筆非合併提交，383 檔），並在 2026-12-15 發了 v2.14.0；PR 審到 #952、issue 審到 #951。2026-10-31 對 `d7338f58..54921c8c` 的 52 筆裁決為「延後採用」，因為會改變掃描契約，三個下游要同時重產 fingerprint。

## 近期：可以直接動手
| 項目 | 為什麼 | 驗收方式 | 建議執行者 | 證據 |
| --- | --- | --- | --- | --- |
| 確認計時測試的偶發失敗已修好 | 2026-12-27 `main` 與 PR 各失敗過不同的計時測試。修了兩類：Windows 時鐘一格比要量的時間還長（已重現）；大量測試留下數百萬個物件，一次記憶體回收就超過每條規則 0.25 秒的上限（本機量 300 萬個物件要 0.27 秒，CI 上是推測，未直接證實） | 連續 5 次 CI 不再出現；測試尾端的 `longest collection between tests` 若遠低於 0.25 秒，代表第二個推測不成立，要另找原因 | 艦隊長 | run 52001854742 第一次執行；`tests/fork_platform_skips.py` |

## 中期：等條件成立再做
| 項目 | 觸發條件 | 驗收方式 | 建議執行者 | 證據 |
| --- | --- | --- | --- | --- |
| Windows 可以直接寫報告檔（`--output`） | 上游合併 #1335 | 取上游版本，解除對應的測試跳過，實際寫一份報告 | 艦隊長 | NVIDIA/SkillSpector#1335 |
| 上游涵蓋 fork 修補後解除分岔 | 上游合併對應產品／測試修正或鎖檔含必要安全版本 | 逐列按解除條件取上游版本，`check_divergence.py` 與 `check_pin_bounds.py` 通過，完整 Windows gate 無新增失敗，不擴大 skip | Codex | [分岔登記](docs/DIVERGENCE.md)；docs/DECISIONS.md:423-444 |
| 對實際 provider／MCP 路徑做有限驗收 | 維護者要採用該整合，並備妥登入或付費後端 | 先約定單一測試 skill 與用量上限；確認掃描建議、完整性欄位與 MCP 回傳可用，未呼叫的 provider 不宣稱已驗證 | 維護者 | AGENTS.md「tests」「canonical gate」；src/skillspector/mcp_server.py |

## 刻意不做
| 不做什麼 | 理由 | 什麼情況下重新考慮 |
| --- | --- | --- |
| 為 Windows 便利放寬安全寫檔或以平台名稱全面跳過測試 | `--output` 拒絕與能力探測是既有安全契約，見 docs/DECISIONS.md:437-439 | 上游提供 Windows 安全寫檔實作並有回歸證據 |
| 從同名 PyPI 套件安裝，或任意提高上游依賴下限 | 安裝來源與相容性理由見 README.md、docs/DECISIONS.md、docs/DIVERGENCE.md | 有已驗證的官方發行來源；依賴變更需上游同步或已登記安全修補 |
| 沿用舊 code scanning 告警作為仍開放的修復工作 | 2026-10-29 `gh` 查詢已無 open 告警，不能猜測解除原因 | `gh api repos/SanHsien/SkillSpector/code-scanning/alerts?state=open` 再次回報告警 |
| 為無共同祖先改寫歷史或自動發布 fork | FORK.md 已有內容差異同步程序，未要求獨立發版 | 維護者另行授權政策變更 |

## 維護方式
每週依 [FORK.md](FORK.md) 從已審水位審上游，衝突依 [分岔登記](docs/DIVERGENCE.md) 判斷；每月檢視新鮮度，安全公告另查 `gh api repos/SanHsien/SkillSpector/dependabot/alerts?state=open`。
Windows 驗證先跑 `pwsh -NoProfile -File tools/dev_check.ps1 -Quick`，產品同步再跑完整模式；沿用 AGENTS.md 的獨立環境與 copy 安裝，勿設全域共用虛擬環境。