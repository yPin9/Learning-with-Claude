# 後續各章追加的工具：安裝紀錄與家目錄陷阱

> [Ch 0](../00-environment-setup.md) 裝的是本課的基礎工具鏈。這份文件記錄後來為 Part 2–7 追加安裝的工具：實際執行過的指令（2026-12-09～10，macOS 26.6 arm64）、版本，以及每一個實測會寫進家目錄的工具怎麼導回課程資料夾。所有指令都假設已經 `source lab/env.sh`。

> **語法速讀（shell）**：`gh release download <tag> --repo <owner/repo> -p <檔名樣式> -O <輸出>` 從 GitHub release 下載單一資產；`tar -xzf a.tgz -C 目錄` 解壓到指定目錄；`--strip-components=1` 去掉壓縮檔最外層資料夾；`ln -sf 目標 連結` 建立（覆寫）符號連結；`cat > 檔案 <<'EOF' … EOF` 把多行文字寫進檔案，引號包住的 `'EOF'` 表示內容裡的 `$` 不展開。

## 1. Python 與 Node 套件（加進共用環境）

`lab/pyproject.toml` 的 `dependencies` 後來加入 `deal`、`pre-commit`、`pip-audit`、`cyclonedx-bom`、`inspect-ai`、`opentelemetry-sdk`、`anthropic`，然後：

```bash
cd ai/agentic_verification/lab && uv sync          # 版本記錄在 uv.lock
npm install --save-dev --no-audit --no-fund \
  typescript @types/node eslint typescript-eslint @eslint/js fast-check vitest \
  @stryker-mutator/core @stryker-mutator/vitest-runner dependency-cruiser promptfoo
```

`package-lock.json` 釘住實際版本（見 Ch 0 版本表）。npm 11 會擋掉套件的 install script；promptfoo 0.127.0 在本課的用法下不受影響（Ch 37 實測）。**注意**：Ch 10 用 OSV-Scanner 掃出這份 lockfile 的開發依賴裡有已知漏洞。2026-12-15 對它跑過一次不帶 `--force` 的 `npm audit fix`：qs、ws 兩個修掉了，直接依賴的版本（Ch 0 版本表）都沒變；cross-spawn 與 minimatch 還留著，因為 promptfoo 帶進來的 `@opencode-ai/sdk` 把 cross-spawn 寫死在舊版、Stryker 宣告的 minimatch 範圍容不下修好的版本；npm 提的解法是 `--force` 升到 promptfoo 0.128.0（會改變 Ch 37 的實際工具版本、需要重跑），minimatch 則回報 No fix available。來龍去脈在 Ch 10「修過一次的 lockfile」一節；在自己的專案裡請照 Ch 10 的流程處理。

## 2. Rust 系：cargo-mutants、cargo-fuzz、Verus

```bash
cargo install --locked cargo-mutants --version 27.1.0
rustup toolchain install nightly --profile minimal          # cargo-fuzz 需要 nightly
cargo install --locked cargo-fuzz --version 0.13.2
rustup toolchain install 1.100.1 --profile minimal           # Verus 指名要這個名稱的工具鏈
cd .toolchain && gh release download release/0.2026.12.06.d8ac11a --repo verus-lang/verus \
  -p 'verus-0.2026.12.06.d8ac11a-arm64-macos.zip' -O /tmp/verus.zip \
  && mkdir -p verus && unzip -q /tmp/verus.zip -d verus
```

`env.sh` 把 `.toolchain/verus/verus-arm64-macos` 加進 PATH。這個資料夾也附了一支 Z3 4.16.0，排在 venv 的 Z3 5.5.0 前面——[Ch 24](../24-smt-symbolic-execution.md) 的踩雷 7 有說明，腳本裡請寫絕對路徑。

## 3. 單一執行檔：OSV-Scanner、actionlint、cosign、CodeQL

```bash
cd ai/agentic_verification/.toolchain && mkdir -p bin
gh release download v2.7.1  --repo google/osv-scanner -p osv-scanner_darwin_arm64 -O bin/osv-scanner && chmod +x bin/osv-scanner
gh release download v1.7.12 --repo rhysd/actionlint -p 'actionlint_1.7.12_darwin_arm64.tar.gz' -O /tmp/al.tgz && tar -xzf /tmp/al.tgz -C bin actionlint
gh release download v3.1.6  --repo sigstore/cosign -p cosign-darwin-arm64 -O bin/cosign && chmod +x bin/cosign
gh release download codeql-bundle-v2.27.6 --repo github/codeql-action -p 'codeql-bundle-osx64.tar.gz' -O /tmp/codeql.tgz \
  && tar -xzf /tmp/codeql.tgz -C . && ln -sf ../codeql/codeql bin/codeql
```

CodeQL 的 macOS bundle 是 x86-64 版，部分元件透過 Rosetta 2 執行。授權條款見 [Ch 9](../09-sast-semgrep-codeql.md)。

## 4. Part 4 的驗證語言：Lean、JDK＋TLA+、.NET＋P

```bash
# Lean：elan 安裝在 ELAN_HOME（env.sh 指到 .toolchain/elan）
gh release download v4.5.0 --repo leanprover/elan -p 'elan-aarch64-apple-darwin.tar.gz' -O /tmp/elan.tgz
tar -xzf /tmp/elan.tgz -C /tmp && /tmp/elan-init -y --no-modify-path --default-toolchain leanprover/lean4:v4.36.0

# JDK 21 與 TLA+ tools
gh release download --repo adoptium/temurin21-binaries \
  -p 'OpenJDK21U-jdk_aarch64_mac_hotspot_21.0.13.1_2.tar.gz' -O /tmp/jdk.tgz
mkdir -p .toolchain/jdk && tar -xzf /tmp/jdk.tgz -C .toolchain/jdk --strip-components=1
gh release download v1.8.0 --repo tlaplus/tlaplus -p tla2tools.jar -O .toolchain/tla2tools.jar

# .NET SDK 8 與 P 語言
curl -sSL https://dot.net/v1/dotnet-install.sh -o /tmp/dotnet-install.sh
bash /tmp/dotnet-install.sh --version 8.0.428 --install-dir "$DOTNET_ROOT" --no-path
dotnet tool install P --version 3.1.0 --tool-path "$AV_TC/dotnet-tools"
```

實際安裝時 elan 用的是 `--default-toolchain stable`（當天解析成 4.36.0），.NET 用的是 `--channel 8.0`（解析成 8.0.428）；上面寫的是釘死版本的等價寫法。`tla2tools.jar` 取自 v1.8.0 這個 release tag，但 jar 本身自報 `2.0 2026-12-06`（滾動更新的建置），[Ch 28](../28-design-level-verification.md) 的輸出以實際這份 jar 為準。

**.NET 一定要包一層**：第一次執行 `dotnet` 時，它在 `~/.aspnet` 建了開發用 HTTPS 憑證**並加進 macOS 的 login 鑰匙圈**，還建了 `~/.local/share/NuGet`。本課事後把這三樣都移除，改用 `.toolchain/wrap/` 底下兩支包裝腳本，讓 .NET 以為家目錄在課程資料夾內：

```bash
mkdir -p .toolchain/wrap .toolchain/dotnet-home
cat > .toolchain/wrap/dotnet <<'EOF'
#!/bin/bash
export HOME="$AV_TC/dotnet-home"
export XDG_DATA_HOME="$AV_TC/dotnet-home/.local/share"
export DOTNET_GENERATE_ASPNET_CERTIFICATE=false
export DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
exec "$DOTNET_ROOT/dotnet" "$@"
EOF
# .toolchain/wrap/p 內容相同，最後一行改成 exec "$AV_TC/dotnet-tools/p" "$@"
chmod +x .toolchain/wrap/dotnet .toolchain/wrap/p
```

`env.sh` 把 `.toolchain/wrap` 放在 PATH 最前面，所以 `dotnet`、`p` 永遠先經過包裝。

## 5. 家目錄陷阱總表（全部實測過）

| 工具 | 沒處理時會寫哪裡 | 本課的處理 | 在哪一章發現 |
|---|---|---|---|
| uv | `~/.local/bin/python3.13` 捷徑 | `UV_PYTHON_BIN_DIR` | Ch 0 |
| Semgrep | `~/.semgrep/`、`~/.cache/semgrep_version` | `SEMGREP_SETTINGS_FILE` 等三個變數 | Ch 0 |
| .NET | `~/.aspnet`、login 鑰匙圈的 localhost 憑證、`~/.local/share/NuGet` | 上面的包裝腳本 | 本文件 §4 |
| CodeQL | `~/.codeql/compile-cache`、`~/.config/jgit` | `--common-caches=$AV_TC/codeql-home`，只在 codeql 那一行設 `XDG_CONFIG_HOME` | Ch 9 |
| Hypothesis | 目前目錄的 `.hypothesis/`（`database=None` 也會寫 `patches/`） | `HYPOTHESIS_STORAGE_DIRECTORY` | Ch 21 |
| pre-commit | `~/.cache/pre-commit` | `PRE_COMMIT_HOME` | Ch 12 |
| Inspect AI | `~/Library/Application Support/inspect_ai` | `XDG_DATA_HOME`／`XDG_CACHE_HOME` 指到短路徑（指進 .toolchain 會觸發 AF_UNIX path too long） | Ch 37 |
| promptfoo | `~/.promptfoo` | `PROMPTFOO_CONFIG_DIR` | 本文件 §1 |
| cosign 3.x | **公開的 Sigstore Rekor 透明日誌（永久、不可刪）**；TUF 快取 | 一律用空的 `--signing-config` 並斷網；不准加 `-y`；`TUF_ROOT` | Ch 43 |
| gh | `~/.cache/gh` 等 | `XDG_CACHE_HOME`／`XDG_STATE_HOME` | Ch 43 |
| Claude Code（sandbox 功能） | `~/.config/git/ignore`（git 的全域 excludes 檔）、`~/.config/anthropic` | 受測 agent 不開 sandbox | Ch 33 |
| Claude Code（`claude -p`） | `~/.claude/projects/-private-tmp-...`（即使 `--no-session-persistence`） | 實驗結束後刪除 | Ch 4 起 |
| Codex CLI | `~/.codex/`（日誌、快取，與桌面 app 共用） | 無法隔離（登入狀態在那裡）；只記錄不刪除 | Ch 30 |
| Claude Code OTel 遙測 | 不寫家目錄，但每個 span 都帶 email、組織 ID、帳號 UUID | 凍結前跑 `lab/ch38/otel_redact.py` | Ch 38 |

檢查方法：裝新工具或跑實驗前 `bash lab/tools/home-diff.sh mark`，之後 `bash lab/tools/home-diff.sh check`（它刻意排除 `~/.claude`、`~/.codex`、`~/Library` 這些系統與工具本身的狀態目錄，那幾個要另外看）。
