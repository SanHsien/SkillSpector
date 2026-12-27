# Windows 覆核紀錄

## 2026-12-27 計時測試

修正 `1f48c5fd` 後，同一提交在下列五次 CI 連續通過。各次皆有 Windows 分片測試，未將取消或略過當成成功。

| 執行 | 觸發 | 結果 |
| --- | --- | --- |
| [52010325493](https://github.com/SanHsien/SkillSpector/actions/runs/52010325493) | pull_request | 通過 |
| [52012038721](https://github.com/SanHsien/SkillSpector/actions/runs/52012038721) | push | 通過 |
| [52096897923](https://github.com/SanHsien/SkillSpector/actions/runs/52096897923) | workflow_dispatch | 通過 |
| [52098403247](https://github.com/SanHsien/SkillSpector/actions/runs/52098403247) | workflow_dispatch | 通過 |
| [52100206587](https://github.com/SanHsien/SkillSpector/actions/runs/52100206587) | workflow_dispatch | 通過 |

後三次手動驗收各有四個分片記錄兩次測試之間最長的垃圾回收時間。三次的分片最大值依序為 0.172、0.234、0.172 秒。峰值接近每條規則的 0.25 秒上限。這批資料支持保留時鐘粒度與垃圾回收的修正，仍不足以將先前每次失敗都歸因於垃圾回收。

## 2026-12-28 Windows 本機回歸

[3ca88a9c](https://github.com/SanHsien/SkillSpector/commit/3ca88a9cc823c2d73a1f6f680dadda6caa3f23f0) 讓隔離測試建立暫存 Git 倉庫時不繼承行內設定。Windows 還原空白設定值後可能只剩筆數，導致下一個 git init 失敗。只隔離建立測試資料的兩個命令。待測的匿名 Git 呼叫和禁止讀取外層設定的斷言均保留。

- 首次完整執行有 28,165 過、5 失敗。四個子行程逾時和 Git 建庫失敗抽出後五個都過，未放寬任何逾時或計時上限。
- 依原順序跑匿名 Git 測試重現 1 失敗、16 過。修正後整個 `test_input_handler.py` 為 77 過、7 略過，Windows Quick 閘門通過。全套結果另看本次提交的 Windows CI。
