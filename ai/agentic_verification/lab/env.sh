# 用法：source ai/agentic_verification/lab/env.sh   （bash 與 zsh 都可以）
# 本課所有工具鏈都裝在課程資料夾內的 .toolchain/，不動系統與家目錄。

# 找出本檔所在目錄的上一層 = 課程根目錄。bash 用 BASH_SOURCE，zsh 用 ${(%):-%x}。
AV_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/.." && pwd)"
export AV_ROOT
export AV_TC="$AV_ROOT/.toolchain"

# Python：uv 管理的直譯器、快取、全域工具、課程共用 venv
export UV_PYTHON_INSTALL_DIR="$AV_TC/uv-python"
export UV_CACHE_DIR="$AV_TC/uv-cache"
export UV_TOOL_DIR="$AV_TC/uv-tools"
export UV_TOOL_BIN_DIR="$AV_TC/bin"
export UV_PYTHON_BIN_DIR="$AV_TC/bin"           # 否則 uv python install 會在 ~/.local/bin 放 python3.13 捷徑
export UV_PROJECT_ENVIRONMENT="$AV_TC/venv"
export PYRIGHT_PYTHON_CACHE_DIR="$AV_TC/pyright-cache"
export HYPOTHESIS_STORAGE_DIRECTORY="$AV_TC/hypothesis"   # 否則 Hypothesis 會在目前目錄寫 .hypothesis/（含 database=None 時的 patches/）

# Rust：rustup 與 cargo 的家；Kani 的工具包（含 CBMC）
export RUSTUP_HOME="$AV_TC/rustup"
export CARGO_HOME="$AV_TC/cargo"
export KANI_HOME="$AV_TC/kani"

# Go：官方 tarball 解壓在這裡；GOTOOLCHAIN=local 禁止它自動下載別的版本
export GOROOT="$AV_TC/go"
export GOPATH="$AV_TC/gopath"
export GOCACHE="$AV_TC/gocache"
export GOMODCACHE="$AV_TC/gopath/pkg/mod"
export GOTOOLCHAIN=local

# Node：沿用系統的 node，但 npm 快取放進課程資料夾
export npm_config_cache="$AV_TC/npm-cache"

# Semgrep：預設會寫 ~/.semgrep 與 ~/.cache，這裡全部導回課程資料夾，並關掉遙測與版本檢查
export SEMGREP_SETTINGS_FILE="$AV_TC/semgrep/settings.yml"
export SEMGREP_VERSION_CACHE_PATH="$AV_TC/semgrep/semgrep_version"
export SEMGREP_LOG_FILE="$AV_TC/semgrep/semgrep.log"
export SEMGREP_SEND_METRICS=off
export SEMGREP_ENABLE_VERSION_CHECK=0

export PATH="$AV_TC/venv/bin:$AV_TC/bin:$CARGO_HOME/bin:$KANI_HOME/kani-0.68.0/bin:$GOROOT/bin:$GOPATH/bin:$AV_TC/dafny:$PATH"

# Part 4 的驗證語言：Lean（elan）、Java（TLA+）、.NET（P 語言）、Verus
export ELAN_HOME="$AV_TC/elan"
export JAVA_HOME="$AV_TC/jdk/Contents/Home"
export TLA2TOOLS_JAR="$AV_TC/tla2tools.jar"
export DOTNET_ROOT="$AV_TC/dotnet"
export DOTNET_CLI_HOME="$AV_TC/dotnet-home"
export DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1
export NUGET_PACKAGES="$AV_TC/nuget"
export PATH="$ELAN_HOME/bin:$JAVA_HOME/bin:$DOTNET_ROOT:$AV_TC/dotnet-tools:$AV_TC/verus/verus-arm64-macos:$PATH"
export DOTNET_GENERATE_ASPNET_CERTIFICATE=false
export PATH="$AV_TC/wrap:$PATH"   # dotnet / p 的隔離包裝，必須排在最前面
export PROMPTFOO_CONFIG_DIR="$AV_TC/promptfoo"
export PROMPTFOO_DISABLE_TELEMETRY=1
export PROMPTFOO_DISABLE_UPDATE=1
