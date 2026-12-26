# 分岔登記表

本檔登記本 fork 對**上游持有檔案**的每一筆修改——上游原本就有這個檔案，本 fork 動了它。
新增的檔案（上游沒有對應版本，例如 `AGENTS.md`、`FORK.md`、`tests/platform_support.py`、
`tools/` 底下的維護工具）不算分岔，不登記在這裡；那些檔案的清單見 [`FORK.md`](../FORK.md)。

## 維護契約

**改動任何一個上游持有的檔案，就必須在這裡加一列。** `tools/check_divergence.py` 以
`tools/upstream_baseline.json` 的完整 SHA 為基準，比對 working tree 與本節唯一表格；新增但
上游不存在的 fork 檔案不算分岔。比對明確停用 rename detection，所以上游檔案改名仍會以原路徑
刪除列入分岔。這一步已納入 `tools/dev_check.ps1`，缺列或過期列都會擋下 gate。

最後一欄「跟進上游時怎麼處理」是這張表的重點：寫成**可執行的判準**，讓日後同步上游時不必
重新評估一次判斷，照著欄位裡的規則做決定即可。

## Windows 測試現況

| 時間 | 指令 | 結果 |
|---|---|---|
| fork 當下（未改任何檔） | `uv run pytest -m "not integration and not provider" tests/` | 3943 passed / **23 failed** / 26 skipped |
| 本表所列分岔套用後（2026-09-11，同步上游 2.11.2） | 同上（OneDrive 外 venv、`UV_LINK_MODE=copy`，分兩批） | **4009 passed / 0 failed / 39 skipped / 38 deselected / 4 xfailed** |
| 同步上游到 `c13f70e` 後（2026-09-17） | 同上，分三批：`tests/unit`、`tests/nodes`（大型 e2e 檔另跑）、其餘 | **unit 1563 passed／29 skipped；nodes 3822 passed／11 skipped／4 xfailed；其餘 182 passed／16 skipped；`test_security_end_to_end.py` 98 passed** |

23 筆紅燈全部是**測試對 POSIX 的假設**，不是產品在 Windows 上的行為錯誤。處理原則分兩類：

- **能在兩個平台都成立的，改測試條件**（顯式 UTF-8、顯式 LF、比對 `Path` 而非硬寫 POSIX 分隔
  符、把 Windows 實際走的程式路徑也一併攔截）。這類不損失覆蓋率。
- **平台根本沒有那個能力的，用能力探測跳過**（symlink、FIFO、`os.geteuid`、PATH 上的
  shebang 腳本）。用探測不用 `sys.platform`：Windows 開了 Developer Mode 之後 symlink 測試
  會自己恢復執行，不需要改碼。探測集中在 `tests/platform_support.py`。

## 分岔清單

| 上游檔案 | 上游原狀 | 本 fork 狀態 | 為什麼分岔 | 跟進上游時怎麼處理 |
|---|---|---|---|---|
| `src/skillspector/nodes/analyzers/static_patterns_tool_misuse.py` | 路徑說明的正規式寫成 `(?:/[…/…]+)+`，重複段落有歧義 | 改成等價的 `/[…/…]+` | 特製的 skill 可讓掃描器卡死（24 次重複 0.9 秒，每多一次加倍；CodeQL `py/redos`） | 上游自己修好時取上游版本並刪本列 |
| `tests/nodes/analyzers/test_markdown_table_boundaries.py` | — | 新增上列的耗時測試 | 對應上列修正 | 隨上列一起處理 |
| `tests/conftest.py` | 只有 `mock_resolve_context_length` 一個 autouse fixture | 加 `pin_fixture_newlines_to_lf`：Windows 上把 `Path.write_text` 的預設 newline 釘成 `\n` | `Path.write_text` 在 Windows 預設把 `\n` 轉成 `\r\n`，fixture 寫進磁碟的位元組與 Linux CI 不同，12 個斷言檔案內容的測試在本機紅、CI 綠。釘 LF 是把平台從**輸入**拿掉，不是放寬斷言 | **保留**。上游若自己加了 newline 處理就移除本 fixture；上游 conftest 有其他變更時照常合併，本 fixture 是獨立追加的區塊，衝突機率低 |
| `tests/test_bundled_execution_surface_acceptance.py` | `subprocess.run(..., text=True)`，無 `encoding` | 加 `encoding="utf-8"` | CLI 輸出 UTF-8，`text=True` 用 locale codec 解碼，cp950 在 reader thread 丟 `UnicodeDecodeError`。這是 warning 不是 failure，所以在紅燈統計裡看不到，但輸出會被截斷 | **保留** |
| `tests/unit/test_create_github_release.py` | 3 個測試用 `#!/usr/bin/env python3` + `chmod 0o755` 造 `gh` stub 放上 PATH；1 個測試斷言 `"docs/release/..."` 出現在 stderr；5 處 `text=True` 無 encoding | 3 個測試加 shebang-stub 能力探測 skip；斷言改成比對 `str(Path("docs/release/..."))`；5 處加 `encoding="utf-8"` | Windows `CreateProcessW` 對無副檔名的指令只會補 `.exe`，PATH 上的 shebang 腳本永遠找不到，stub 完全不生效。分隔符那筆則是腳本用平台分隔符印路徑，斷言硬寫 POSIX 形式 | 分隔符與 encoding 兩筆**保留**（兩平台皆正確）。stub skip 保留到上游把 `gh` 執行檔改成可注入（例如讀 `GH_BINARY` 環境變數）為止——那之後 Windows 就能跑，刪掉 marker |
| `tests/nodes/analyzers/test_json_container_ownership.py` | `test_unproven_json_or_fence_structure_grants_no_quote_ownership` 的 parametrize 沒給 `ids`，兩個超長 payload（`_MAX_JSON_QUOTE_CONTAINER_CHARS` 長度）直接變成測試 id | parametrize 加 `ids=`，超過 200 字元的 payload 改用 `payload-<長度>-chars` 當 id；測試內容不變 | 上游 `b5c5d8e`（2026-09-17 同步進來）新增。pytest 會把測試 id 寫進環境變數 `PYTEST_CURRENT_TEST`，Windows 環境變數上限 32,767 字元，兩個案例在 setup 就丟 `ValueError`（本機 4 個 error）。縮短 id 後 71 passed，兩個平台都成立 | **保留**，值得回貢——這是無條件的可攜性改善。上游自行加上短 id 就刪除本列 |
| `tests/unit/test_cli.py` | (1) `test_discovered_files_tree_renders_untrusted_names_literally` 用含終端跳脫序列的檔名（結尾是 `\`，帶一個反斜線）組成 `Path("folder") / name`；(2) `test_recursive_sarif_uses_real_encoded_directory_and_preserves_external_sources` 用 `Path(unquote(urlsplit(resolved).path))` 把 file URL 轉回路徑 | (1) 加 `@pytest.mark.skipif(not BACKSLASH_IS_FILENAME_CHAR, ...)`，探測放在 `tests/platform_support.py`；(2) 改用 `url2pathname(urlsplit(resolved).path)` | (1) 上游 #565 的測試假設反斜線是普通檔名字元，Windows 上它是路徑分隔符，也根本不能建立含反斜線的檔名。(2) 2026-10-24 同步 2.12.0 進來：Windows 上 file URL 的路徑部分是 `/C:/...`，`unquote` 之後仍帶開頭斜線，比較永遠不等；`url2pathname` 在 POSIX 等同 `unquote`、在 Windows 去掉開頭斜線，產品輸出的 URI 本身正確，與本 fork 回貢的 #486 同一類修法 | **保留**，直到上游讓 (1) 改用不含反斜線的跳脫序列或自行加平台守衛、(2) 改用 `url2pathname`；兩者都解決後刪除本列 |
| `tests/unit/test_compare_scan_accuracy.py` | 3 個測試斷言 `st_uid == os.geteuid()` | 加 `@pytest.mark.skipif(not HAS_GETEUID, ...)` | Windows 沒有 `os.geteuid`，也沒有等價的數值 uid 概念。這 3 個測試驗的是 POSIX 檔案擁有權語意，在 Windows 上沒有可對應的斷言 | **永久保留**。`scripts/compare_scan_accuracy.py` 是 POSIX-only 的維護者基準測試工具（fresh-HOME worktree + 擁有權檢查），不打算 Windows 化 |
| `scripts/compare_scan_accuracy.py` | `Path(urllib.parse.unquote(parsed.path))` 把 `file://` URL 轉路徑 | 改用 `urllib.request.url2pathname(parsed.path)`，並補 `import urllib.request` | **這是上游的真實可攜性 bug，不是測試假設**：Windows 的 file URL path 是 `/C:/Users/...`，前導斜線讓 `Path()` 當成根，算出 `C:\C:\Users\...` 然後 `resolve(strict=True)` 丟 `WinError 123`。`url2pathname` 是標準函式庫給這件事的正解 **已回貢**：[issue #485](https://github.com/NVIDIA/SkillSpector/issues/485) →
[PR #486](https://github.com/NVIDIA/SkillSpector/pull/486)（branch `fix/windows-file-url-editable-dependency`，帶 DCO sign-off）。**上游 merge 後就從本表刪掉這一列**，改成同步上游即可。2026-09-17：#486 已於 2026-09-15 由上游維護者 yashrajp22 關閉，改由上游 [PR #490](https://github.com/NVIDIA/SkillSpector/pull/490)（建立在 #486 之上並補 Python 3.14 的空 authority 情境）接手，#490 仍未合併；觸發條件改為 #490 合併 |
| `.gitignore` | 上游版本 | 檔尾追加 fork 區塊（`.ruff_cache/`、`.mypy_cache/`、兩份生成報告） | 本 fork 的維護工具會在工作區產生報告檔，不加就會被 `git add -A` 收進去 | **保留**。上游變更照常合併，追加區塊在檔尾，衝突機率低 |
| `CODE_OF_CONDUCT.md` | 2.14 起新增 Contributor Covenant 3.0，通報信箱是 NVIDIA | 保留本 fork 的簡短版本，連到上游 | 本 fork 只有一位維護者；把通報導到 NVIDIA 會讓人找錯人 | **保留** |
| `README.md` | 英文說明文件 | `git mv` 成 `README.en.md`（內容原封不動，只在頂部加一行語言列），另新寫繁中 `README.md` | README 是上游最常動的檔。就地翻譯會讓每次同步整檔衝突；改名保留鏡像，同步時 `README.en.md` 可以直接吃上游的 diff | **保留**。同步上游時：`git checkout upstream/main -- README.md && git mv -f README.md README.en.md`，重加語言列，再人工判斷繁中 `README.md` 要不要跟著更新 |
| `tests/unit/test_input_handler.py` | (1) `test_secure_open_traverses_search_only_ancestors` 測試時 `os.chmod(parent, 0o111)` 且 finally `0o755`；(2) `test_anonymous_git_drops_ambient_auth_and_config` 以 `{key: env[key] for key in transport}` 比對大小寫並存的代理變數（`HTTPS_PROXY` 與 `https_proxy`） | (1) 改為僅 owner 搜尋權限 `0o100` 與清理權限 `0o700`；(2) 依 `ENV_KEYS_CASE_SENSITIVE` 探測，不分大小寫的平台改用大寫鍵比對 | (1) 消除 CodeQL 警報 #5、#6（`py/overly-permissive-file`），`0o100` 已滿足 search-only 驗證目的。(2) 2026-10-24 同步 2.12.0 進來：Windows 環境變數名稱不分大小寫，先設 `HTTPS_PROXY` 再設 `https_proxy` 其實是同一個變數，`os.environ` 的鍵是大寫，原測試用小寫鍵查會 `KeyError`；產品確實把代理設定帶進 git 子行程，只是鍵名被平台正規化 | **保留**。(1) 可回饋上游；(2) 上游改成不分大小寫比對後刪除該部分；#1530 的 stdin 測試在上游合併後取上游版本 |
| `tests/unit/test_input_handler_bounds.py` | `test_running_clone_remeasures_after_git_metadata_disappears` 以自訂 context manager 取代 `os.scandir`，模擬 git 中途刪除 metadata | 位元組上限小於內容的參數組（`max_bytes=10`）在 `RMTREE_USES_FD` 為否時 `pytest.skip` | 2026-10-24 同步 2.12.0 進來。截斷路徑會呼叫 `shutil.rmtree` 清掉 clone；替換後的 `os.scandir` 只符合 POSIX 以目錄 fd 逐層刪除的用法，Windows 的路徑式刪除把它當成迭代器使用而 `TypeError`。`max_bytes=100` 的兩組不經清理，照常執行 | **保留**，直到上游的 stub 同時支援兩種 rmtree 走訪方式；#1530 的 stdin 測試在上游合併後取上游版本 |
| `tests/test_python_ast.py` | `test_real_env_split_substitution_has_executing_and_nonexecuting_branches` 先斷言檔案不可執行，再以 `/usr/bin/env -S` 實跑 | 加 `@pytest.mark.skipif(not EXEC_BITS_ENFORCED, ...)` | 2026-10-24 同步 2.12.0 進來。Windows 沒有 POSIX 執行權限位元，`os.access(path, os.X_OK)` 對既有檔案永遠為真，也沒有 `/usr/bin/env`；這個測試在 Windows 上沒有可對應的情境 | **保留**，直到上游自行加平台守衛 |
| `tests/unit/test_input_handler_ssrf.py` | `TestAllowlistConfiguration` 使用 `assert "<domain>" in ALLOWED_*_HOSTS` | 改為集合子集斷言 `assert {"<domain>", ...}.issubset(ALLOWED_*_HOSTS)` | 消除 CodeQL 警報 #1~#4（`py/incomplete-url-substring-sanitization` 誤報）。CodeQL 靜態分析誤將 frozenset 成員檢查當成未解析 URL 字串包含；改用 `issubset` 完全消除誤報 | **保留**。可回饋上游；上游修復後可刪除此列 |
| `uv.lock` | 鎖定 `cryptography==49.0.0`、`setuptools==82.0.1`、`mcp==1.29.0`、`filelock==3.29.4`、`virtualenv==21.7.13` | 升級至 `cryptography==50.0.1`、`setuptools==84.2.1`、`mcp==1.30.0`、`filelock==4.2.4`、`virtualenv==21.14.5` | 消除 Dependabot alerts #1、#2（CVE-2026-69247 高風險 Bleichenbacher oracle 漏洞與 CVE-2026-59890 中風險 Unicode 規範化衝突）與 #32（MCP Python SDK 的 StreamableHTTP transport session 無上限累積，修復版 1.30.0）；2026-10-24 再處理 Dependabot PR #10：filelock 3.29.4 有 GHSA-567q-5qvw-pf92、GHSA-9vhv-jxww-xfm5、GHSA-v4x8-3wr5-3wq8 三筆 Windows 相關公告（oplock 卡住 SoftFileLock、ReadWriteLock 的 SQLite 側檔可被其他本機使用者操作），只在 4.2.1 起修復，經 poetry → virtualenv 進入 dev extra；`virtualenv` 隨之升級以允許 filelock 4。同日再處理 Dependabot PR #11：setuptools 84.0.0 有 GHSA-xmj3-9gf7-h52w（舊式 wheel 安裝時經 `namespace_packages.txt` 在 Windows 上路徑逃逸），84.1.0 起修復，uv 解析到 84.2.1，經 grpcio-tools 進入 dev extra。全部落在 direct pin 邊界內 | **保留或隨上游更新**。若上游後續釋出更新包含安全版本，則直接同步覆蓋 |
| `.github/workflows/ci.yml` | `push` 與 `pull_request` 都只限 `branches: ["main"]`，沒有路徑過濾；`test-unit`、`test-opencode` 在 Linux 跑 | 只在 `push` 加 `paths-ignore`，列出 CI 沒有任何 job 會讀的 fork 維護文件（`AGENTS.md`、`FORK.md`、`NOTICE.md`、`ROADMAP.md`、`README.md`、`CODE_OF_CONDUCT.md`、`CHANGELOG.zh-TW.md`、`docs/DECISIONS.md`、`docs/DIVERGENCE.md`、`docs/UPSTREAM.md`、`.cursor/**`、`.github/dependabot.yml`）；`pull_request` 不動。測試改在 Windows 跑：`test-shard` 分四片並載入 `tests.fork_platform_skips`，`test-unit` 只彙總；加 `workflow_dispatch` | 2026-11-21 GitHub 以「Actions 用量規模」停用本 fork 的 workflow。`test-unit` 一次 65～128 分鐘，fork 只改維護文件的 push 每次都白跑一輪（10-24～11-02 有 4 筆這類 commit）。`pull_request` 不加過濾：`lint`、`test-unit` 是必要檢查，路徑過濾會讓只改文件的 PR 停在「Expected — waiting」。`tools/upstream_baseline.json` 刻意不列：`tests/unit/test_fork_maintenance_checks.py` 會讀它。見 [`DECISIONS.md`](DECISIONS.md) 2026-11-21。維護者只使用 Windows，見 `DECISIONS.md` 2026-12-26 | **保留**。上游改 `on:` 區塊時照常合併，再把這段 `paths-ignore` 加回 `push` 底下；任何 CI job 開始讀清單裡的檔案（例如上游新增測試讀 `README.md`），就把那一項從清單移除 |
| `pyproject.toml` | 沒有 `[[tool.uv.dependency-metadata]]` | 用它把 `langgraph-api` 0.17.10 的 `orjson` 換成 `meteorjson[orjson]` | `orjson` 的漏洞沒有修正版；只影響鎖檔，見 `DECISIONS.md` 2026-12-26 | `mcp` 升到 2.x，或 `langgraph-api` 不再需要 `orjson` 時移除 |
| `tests/opencode/skillspector_scan_lib.test.ts` | 5 個案例沒指定 `platform`，跟著執行機器走 | 明寫 `platform: "linux"` | 案例的假路徑是 POSIX 寫法，在 Windows 會失敗 | 上游自己指定平台後，取上游版本 |
| `tests/unit/test_gemini_provider.py` | ADC 逾時案例用 0.01 秒 | 改 0.1 秒 | 2026-12-27：Windows 上執行緒可能晚於 10 毫秒才啟動，工作執行緒看到已逾時就直接結束，測試偶發失敗 | 上游放寬後取上游版本 |
| `tests/unit/test_pi_extension.mjs` | 直接比對 `readdirSync` 的順序；磁碟序號與錯誤訊息照 POSIX 寫 | 先 `.sort()` 再比；Windows 只比序號的低 32 位；訊息也接受 Windows 的說法 | Windows 列目錄不分大小寫；磁碟序號有 64 位元，Node 只回報低 32 位；父目錄不對時 Windows 走另一條檢查，訊息不同 | 上游自己處理後，取上游版本 |
| `tests/nodes/test_security_remediation.py` | 壓縮檔裡的 PDF／GIF 預期原因是 `opaque_content` | 改成 `binary_text_projection_limit` | 上游 `c41a67a6` 自己的 CI 也紅這兩項：兩個 PR 先後合併，產品改了原因代碼、測試沒跟上；結果同樣是「部分檢查」 | 上游修好後取上游版本 |
| `tests/nodes/analyzers/test_static_patterns.py` | — | 新增 `test_go_post_rule_runs_only_when_its_literal_is_present`；`test_lazy_gap_matching_stops_soon_after…` 改用 `perf_counter` 計時 | 釘住上一列的行為；Windows 的 CPU 時鐘一格 15.6 毫秒，比要量的時間還長。`test_static_regex_engine_interrupts_unterminated_prefixes` 的 curl 文字加長，因為正規式引擎的計時一格 1 毫秒，快的機器會先比對完 | 同上 |
| `tests/nodes/analyzers/test_static_patterns_supply_chain_lockfiles.py` | 用 `"packages/a"` 查結果 | 改用 `str(Path("packages/a"))` | 產品存與查都用平台自己的分隔符，Windows 是反斜線；只有測試寫死 `/` | **保留** |
| `tests/unit/test_osv_client.py` | 先設 `no_proxy` 再刪 `NO_PROXY` | 對調順序 | Windows 環境變數不分大小寫，後刪會把剛設的也刪掉，測試變成真的連網 | **保留**；可回貢 |
| `tests/unit/test_osv_local_db.py` | 測試用的資料庫檔設成唯讀 | 只在 POSIX 設唯讀 | Windows 不能取代或刪除唯讀檔 | **保留** |
| `tests/unit/test_lazy_workflow_imports.py` | 子行程環境只留 4 個變數 | 多留 `SYSTEMROOT` | Windows 少了它，Python 的 socket 無法初始化 | **保留**；可回貢 |
| `src/skillspector/nodes/analyzers/static_patterns_data_exfiltration.py` | Go `http.Post` 規則每份文件都跑 | 內容沒有 `.Post` 就跳過這條規則 | 2026-12-27：這條規則掃 256,000 字的非 ASCII 文件要 0.14 秒，單條規則上限 0.25 秒，較慢的機器會把一般中文文件報成「部分檢查」；偵測結果不變 | 上游加快這條規則後取上游版本；可回貢 |
| `src/skillspector/dependency_inspection.py` | DNS 查詢子行程沿用父行程的 stdin | 加 `stdin=subprocess.DEVNULL` | 2026-12-27 採用上游未合併的 PR #1530（作者 Varshith-Kali）：在 Windows 用 stdio MCP 掃 GitHub 網址時，git 會接手伺服器的 stdin 而卡死 | 上游合併 #1530 後取上游版本 |
| `src/skillspector/input_handler.py` | `git ls-remote` 與 `git clone`沿用父行程的 stdin | 加 `stdin=subprocess.DEVNULL` | 2026-12-27 採用上游未合併的 PR #1530（作者 Varshith-Kali）：在 Windows 用 stdio MCP 掃 GitHub 網址時，git 會接手伺服器的 stdin 而卡死 | 上游合併 #1530 後取上游版本 |
| `src/skillspector/providers/_agent_cli.py` | OpenCode 版本與登入檢查沿用父行程的 stdin | 加 `stdin=subprocess.DEVNULL` | 2026-12-27 採用上游未合併的 PR #1530（作者 Varshith-Kali）：在 Windows 用 stdio MCP 掃 GitHub 網址時，git 會接手伺服器的 stdin 而卡死 | 上游合併 #1530 後取上游版本 |
| `tests/provider/test_opencode_cli.py` | 沒有 stdin 測試 | 加 #1530 的測試 | 同上 | 上游合併 #1530 後取上游版本 |
| `tests/unit/test_dependency_inspection.py` | 沒有 stdin 測試 | 加 #1530 的測試 | 同上 | 上游合併 #1530 後取上游版本 |
| `src/skillspector/llm_analyzer_base.py` | 重試前最多睡到時限為止，醒來再判斷 | 剩餘時間不夠等完就直接以時限結束 | 2026-12-27：Windows 時鐘約 15 毫秒才跳一次，剛好睡到時限時看起來還有時間，會多送一次付費請求；上游 main 仍是舊寫法 | 上游改掉後取上游版本，保留 `tests/nodes/test_fork_retry_deadline.py` |
| `src/skillspector/providers/anthropic/model_registry.yaml` | 最新 Claude 是 5.5 | 加 `claude-opus-5-6`、`claude-sonnet-5-6` | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |
| `src/skillspector/providers/anthropic_proxy/model_registry.yaml` | 最新 Claude 是 5.5 | 加 `claude-opus-5-6`、`claude-sonnet-5-6` | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |
| `src/skillspector/providers/bedrock/model_registry.yaml` | 最新 Claude 是 5.5 | 加兩個模型的 `global.anthropic.*`（官方只列 `global`） | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |
| `src/skillspector/providers/structured_output.py` | 強制工具／temperature 拒收名單到 5.5 | 兩份名單加 5.6 | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |
| `tests/unit/test_anthropic_provider.py` | 參數化到 5.5 | 加入 5.6 案例 | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |
| `tests/unit/test_bedrock_provider.py` | 參數化到 5.5 | 加入 5.6 案例 | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |
| `tests/unit/test_model_capabilities.py` | 參數化到 5.5 | 加入 5.6 案例 | 2026-12-22：Anthropic 發布 5.6，上游 main 還沒加；沒登記的模型會用錯上限，並送出 5.6 會回 400 的強制工具與 temperature | **上游加入 5.6 後就刪掉這一列**，直接採用上游版本 |

## 已知但**不**登記為分岔的上游問題

| 現象 | 判斷 |
|---|---|
| `tests/nodes/test_security_end_to_end.py` 的大型案例在冷啟動或 CI 負載下可能耗盡 SC8 或 YARA 載入的 5 秒上限（每檔預算上游 #522 起預設 300 秒）（整體上限自上游 2.11.1 起為 600 秒，已不是瓶頸）；上游自己的 Linux CI 也因此間歇失敗 | **已由上游解決（2026-10-24 同步 2.12.0 時確認）**：上游改用 `scaled_large_file_bounds` fixture 縮小視窗與檔案上限，不再實際跑滿長時間掃描。改取上游版本後在本機 Windows 實跑整個檔案 152 passed，fork 的放寬 helper 與對應分岔列已刪除。 |
| `tools/check_dependency_freshness.py` 對 `pyproject.toml` 的 Python 依賴回報 25 列 `REVIEW UPDATE` | `pyproject.toml` 是上游持有檔，宣告的是相容性下限（`>=`）不是釘選。本 fork 不動它，這些列對本 fork 是**資訊性**的；真正可行動的是 fork 持有的 workflow 裡釘選的 GitHub Action。詳見 [`DECISIONS.md`](DECISIONS.md) |
