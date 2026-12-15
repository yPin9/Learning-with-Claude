#!/usr/bin/env bash
# Ch 43 全部範例。用法：bash ai/agentic_verification/lab/ch43/run.sh
#   ONLINE=1 另外跑第 9 節：下載 cli/cli 的一個 release 檔並用 gh attestation verify 驗（要網路與 gh 登入）。
# scratch 建在 /tmp/av-scratch/ch43/（repo 外，金鑰也在這裡）；所有 git 指令都用 git -C；結束時確認課程 repo 的 HEAD 沒變。
# cosign 那幾節把 HTTPS_PROXY 指到一個不存在的 port：任何連網（Rekor 上傳、TUF 更新）都會直接失敗，保證離線。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() { [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了" >&2; exit 3; }; }
trap check_head EXIT
S=/tmp/av-scratch/ch43
mkdir -p "$S"
git -C "$S" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "拒絕：$S 在某個 git repo 裡" >&2; exit 2; }
rm -rf "$S/repo" "$S/notes" "$S/remote.git" "$S/clone" "$S/hook" "$S/sign" "$S/prov" "$S/keys"
R="$S/repo"; P="$S/prov"; K="$S/keys"; mkdir -p "$P" "$K"
section() { printf '\n========== %s ==========\n' "$1"; }
G() { git -C "$1" -c core.hooksPath=/dev/null -c commit.gpgsign=false "${@:2}"; }
FIXED="@1796800000 +0800"   # amend 時也固定日期，hash 才可重現
cd "$HERE"

section "0. 版本"
git --version; python --version; cosign version 2>&1 | grep GitVersion

section "1. 加 trailer、建歷史：人與 agent 交錯的六個 commit"
echo '$ printf "Fix rounding\n\nExplain why.\n" | git interpret-trailers --trailer "Agent-Model: claude-haiku-5-5" --trailer "Agent-Session: run-7f3a"'
printf 'Fix rounding\n\nExplain why.\n' | git -C "$S" interpret-trailers --trailer 'Agent-Model: claude-haiku-5-5' --trailer 'Agent-Session: run-7f3a'
echo '---'
bash make_history.sh "$R"
C2="$(G "$R" rev-parse --short HEAD~3)"; C4="$(G "$R" rev-parse --short HEAD~1)"; C5="$(G "$R" rev-parse --short HEAD)"
echo '$ git log --format="%h %<(6)%an %(trailers:key=Agent-Model,valueonly,separator=%x2C)"'
G "$R" log --format='%h %<(6)%an %(trailers:key=Agent-Model,valueonly,separator=%x2C)'
echo; echo "\$ git log -1 --format='%(trailers)' $C2   # c2"
G "$R" log -1 --format='%(trailers)' "$C2"
echo "$ git log -1 --format=%B $C5 | git interpret-trailers --parse   # c5：trailer 後面還有一段"
echo "[parsed lines: $(G "$R" log -1 --format=%B "$C5" | G "$R" interpret-trailers --parse | wc -l | tr -d ' ')]"
echo; echo 'trailer 區塊的判定：結尾那一段要「全是 trailer」，或「至少 25% 是 trailer 且含一個 git 產生／設定過的 trailer」'
tp() { printf "$1" | G "$R" "${@:2}" interpret-trailers --parse | tr '\n' ';'; echo; }
echo -n '[a] "Body line.\nAgent-Model: x"                          → '; tp 'Fix\n\nBody line.\nAgent-Model: x\n'
echo -n '[b] "Body line.\nSigned-off-by: a <a@b>\nAgent-Model: x"  → '; tp 'Fix\n\nBody line.\nSigned-off-by: a <a@b>\nAgent-Model: x\n'
echo -n '[c] 同 [a]，加 -c trailer.agentmodel.key=Agent-Model          → '; tp 'Fix\n\nBody line.\nAgent-Model: x\n' -c trailer.agentmodel.key=Agent-Model
echo -n '[d] "Agent Model: x"（key 有空白）                          → '; tp 'Fix\n\nAgent Model: x\n'
echo -n '[e] "agent-model: x"（大小寫不同）                          → '; tp 'Fix\n\nagent-model: x\n'
echo; echo '同一個 session，兩種查法：'
echo '$ git log --format="%h %(trailers:key=Agent-Session,valueonly)" | grep run-7f3a'
G "$R" log --format='%h %(trailers:key=Agent-Session,valueonly)' | grep run-7f3a
echo '$ git log --format="%h %s" --grep="^Agent-Session: run-7f3a"'
G "$R" log --format='%h %s' --grep='^Agent-Session: run-7f3a'

section "2. 統計：誰寫了多少、碰了哪些受保護路徑"
python -I -B trailer_stats.py "$R"

section "3. 格式與隱私 lint：掃歷史，再當 commit-msg hook 擋下新 commit"
python -I -B trailer_lint.py --repo "$R"; echo "[exit=$?]"
mkdir -p "$S/hook"
printf '#!/bin/sh\nexec python -I -B "%s" "$1"\n' "$HERE/trailer_lint.py" > "$S/hook/commit-msg"; chmod +x "$S/hook/commit-msg"
echo "# hook test" >> "$R/README.hook"; G "$R" add README.hook
printf 'Tweak\n\nAgent-Model: claude-haiku-5-5\nAgent-Session: 0b6f3c2e-5d41-4a8e-9c7a-2f1e8d9b4a60\n' > "$S/hook/msg"
echo '$ git -c core.hooksPath=<hook> commit -F msg   # Agent-Session 是原始 UUID'
GIT_AUTHOR_DATE="$FIXED" GIT_COMMITTER_DATE="$FIXED" git -C "$R" -c core.hooksPath="$S/hook" -c commit.gpgsign=false commit -q -F "$S/hook/msg" 2>&1; echo "[exit=$?]"
echo '$ git -c core.hooksPath=<hook> commit --no-verify -F msg'
GIT_AUTHOR_DATE="$FIXED" GIT_COMMITTER_DATE="$FIXED" git -C "$R" -c core.hooksPath="$S/hook" -c commit.gpgsign=false commit -q --no-verify -F "$S/hook/msg" 2>&1; echo "[exit=$?] HEAD 現在是 $(G "$R" log -1 --format=%s)"
G "$R" reset -q --hard "$C5"   # 只在 scratch repo 裡重設（git -C 指到 /tmp）

section "4. git notes：事後補資料、amend 會掉、預設不會推"
cp -R "$R" "$S/notes"; N="$S/notes"
G "$N" notes --ref=agent add -m '{"run":"run-7f3a","cost_usd":0.04,"gates":{"T1":"pass","T2":"pass"}}' $C4
echo "\$ git log -1 --notes=agent --format='%h %s%n  note: %N' $C4"
G "$N" log -1 --notes=agent --format='%h %s%n  note: %N' $C4 | sed '/^$/d'
G "$N" notes --ref=agent add -m '{"run":"run-7f3a"}' HEAD
GIT_COMMITTER_DATE="$FIXED" G "$N" commit -q --amend -m 'Add CI workflow (amended)'
echo "amend 之後（沒設 notes.rewriteRef）：HEAD=$(G "$N" log -1 --format=%h)，note=[$(G "$N" notes --ref=agent show HEAD 2>/dev/null)]"
G "$N" notes --ref=agent add -m '{"run":"run-7f3a","amend":2}' HEAD
GIT_COMMITTER_DATE="$FIXED" G "$N" -c notes.rewriteRef=refs/notes/agent commit -q --amend -m 'Add CI workflow (amended twice)'
echo "amend 之後（-c notes.rewriteRef=refs/notes/agent）：note=[$(G "$N" notes --ref=agent show HEAD 2>/dev/null)]"
git -C "$S" init -q --bare remote.git; G "$N" remote add origin "$S/remote.git"
G "$N" push -q origin main; git -C "$S" clone -q remote.git clone
echo "push main 後 clone：notes 數 = $(git -C "$S/clone" notes --ref=agent list | wc -l | tr -d ' ')"
G "$N" push -q origin 'refs/notes/*'; git -C "$S/clone" fetch -q origin 'refs/notes/*:refs/notes/*'
echo "push refs/notes/* 並 fetch 後：notes 數 = $(git -C "$S/clone" notes --ref=agent list | wc -l | tr -d ' ')"

section "5. 讓 harness 用自己的 SSH 金鑰簽 commit"
cp -R "$R" "$S/sign"; SG="$S/sign"
ssh-keygen -q -t ed25519 -N '' -C agent-harness -f "$K/harness_ed25519"
echo "agent-harness@example.com namespaces=\"git\" $(cut -d' ' -f1,2 "$K/harness_ed25519.pub")" > "$K/allowed_signers"
echo "# signed" >> "$SG/README.signed"; G "$SG" add README.signed
GIT_AUTHOR_DATE="$FIXED" GIT_COMMITTER_DATE="$FIXED" git -C "$SG" -c core.hooksPath=/dev/null -c gpg.format=ssh -c user.signingkey="$K/harness_ed25519.pub" \
  commit -q -S -m 'Signed by harness' --trailer 'Agent-Model: claude-haiku-5-5' --trailer 'Agent-Session: run-7f3a'
echo '$ git -c gpg.ssh.allowedSignersFile=allowed_signers log --format="%G? %GS | %s" -3'
git -C "$SG" -c gpg.ssh.allowedSignersFile="$K/allowed_signers" log --format='%G? %GS | %s' -3
echo '$ git verify-commit HEAD'
git -C "$SG" -c gpg.ssh.allowedSignersFile="$K/allowed_signers" verify-commit HEAD 2>&1 | sed -E 's/SHA256:[A-Za-z0-9+\/]+/SHA256:<fingerprint>/'; echo "[exit=${PIPESTATUS[0]}]"
echo '$ git verify-commit HEAD~1   # 沒簽的 commit'
git -C "$SG" -c gpg.ssh.allowedSignersFile="$K/allowed_signers" verify-commit HEAD~1 2>&1; echo "[exit=$?]"

section "6. 手寫的 SLSA provenance：先驗結構與政策（還沒簽）"
G "$R" archive --format=tar --prefix=tabsplit/ -o "$P/tabsplit-src.tar" HEAD
D="$(shasum -a 256 "$P/tabsplit-src.tar" | cut -d' ' -f1)"; C="$(G "$R" rev-parse HEAD)"; B="$(G "$R" rev-parse HEAD~5)"
echo "artifact sha256=$D"; echo "git commit=$C"
sed -e "s/__ARTIFACT_SHA256__/$D/" -e "s/__GIT_COMMIT__/$C/" provenance/slsa.tmpl.json > "$P/slsa.json"
echo '$ python check_provenance.py slsa.json tabsplit-src.tar <commit>'
python -I -B check_provenance.py "$P/slsa.json" "$P/tabsplit-src.tar" "$C"; echo "[exit=$?]"
python -I -B make_bad.py "$P/slsa.json" "$P" >/dev/null
for f in "$P"/bad-*.json; do echo "## $(basename "$f")"; python -I -B check_provenance.py "$f" "$P/tabsplit-src.tar" "$C"; done
cp "$P/tabsplit-src.tar" "$P/tampered.tar"; printf 'x' >> "$P/tampered.tar"
echo "## 好的 provenance + 被改過一個位元組的 artifact"; python -I -B check_provenance.py "$P/slsa.json" "$P/tampered.tar" "$C"
echo "## 好的 provenance，但我們審過的是上一個 commit"; python -I -B check_provenance.py "$P/slsa.json" "$P/tabsplit-src.tar" "$(G "$R" rev-parse HEAD~1)"

section "7. cosign（金鑰模式，強制離線）：sign-blob、attest-blob、竄改"
export TUF_ROOT="$AV_TC/sigstore-tuf" HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 COSIGN_PASSWORD=ch43-demo-only
CFG="$HERE/provenance/offline-signing-config.json"
nowarn() { grep -v '^WARNING: Skipping tlog verification'; }
# cosign 有時會多印一行進度訊息「Signing artifact...」，有時不印；濾掉讓輸出可比對
noprog() { grep -v '^Signing artifact\.\.\.$'; }
cosign generate-key-pair --output-key-prefix "$K/ch43" 2>&1 | sed "s#$S/##"
cd "$P" || exit 1
echo '$ cosign sign-blob --key ch43.key --signing-config offline-signing-config.json --bundle tar.bundle tabsplit-src.tar'
cosign sign-blob --key "$K/ch43.key" --signing-config "$CFG" --bundle tar.bundle tabsplit-src.tar 2>&1 | noprog; echo "[exit=${PIPESTATUS[0]}]"
python -I -c 'import json,sys; b=json.load(open(sys.argv[1])); print("bundle:", b["mediaType"], "| verificationMaterial:", sorted(b["verificationMaterial"]))' tar.bundle
echo '$ cosign verify-blob --key ch43.pub --bundle tar.bundle tabsplit-src.tar'
cosign verify-blob --key "$K/ch43.pub" --bundle tar.bundle tabsplit-src.tar 2>&1 | head -1 | sed 's/: error getting live.*/: …/'; echo "[exit=${PIPESTATUS[0]}]"
echo '$ cosign verify-blob --key ch43.pub --bundle tar.bundle --insecure-ignore-tlog=true tabsplit-src.tar'
cosign verify-blob --key "$K/ch43.pub" --bundle tar.bundle --insecure-ignore-tlog=true tabsplit-src.tar 2>&1 | nowarn; echo "[exit=${PIPESTATUS[0]}]"
echo '$ cosign verify-blob ... tampered.tar'
cosign verify-blob --key "$K/ch43.pub" --bundle tar.bundle --insecure-ignore-tlog=true tampered.tar 2>&1 | nowarn | head -1; echo "[exit=${PIPESTATUS[0]}]"
echo '$ cosign sign-blob --key ch43.key --tlog-upload=false --bundle old.bundle tabsplit-src.tar   # 舊教材的寫法'
cosign sign-blob --key "$K/ch43.key" --tlog-upload=false --bundle old.bundle tabsplit-src.tar 2>&1 | grep '^Error' | sed 's/ which can be created.*$/ .../'; echo "[exit=${PIPESTATUS[0]}]"

echo; echo '$ cosign attest-blob --key ch43.key --signing-config ... --statement slsa.json --bundle slsa.bundle tabsplit-src.tar'
cosign attest-blob --key "$K/ch43.key" --signing-config "$CFG" --statement slsa.json --bundle slsa.bundle tabsplit-src.tar 2>&1 | noprog; echo "[exit=${PIPESTATUS[0]}]"
python -I -c '
import base64, json, sys
e = json.load(open(sys.argv[1]))["dsseEnvelope"]
st = json.loads(base64.b64decode(e["payload"]))
print("dsseEnvelope.payloadType:", e["payloadType"], "| signatures:", len(e["signatures"]))
print("payload._type:", st["_type"], "| predicateType:", st["predicateType"])' slsa.bundle
va() { cosign verify-blob-attestation --key "$K/ch43.pub" --insecure-ignore-tlog=true "$@" 2>&1 | nowarn | head -1; echo "[exit=${PIPESTATUS[0]}]"; }
echo '$ cosign verify-blob-attestation --key ch43.pub --bundle slsa.bundle --type slsaprovenance1 tabsplit-src.tar'; va --bundle slsa.bundle --type slsaprovenance1 tabsplit-src.tar
echo '$ ... tampered.tar'; va --bundle slsa.bundle --type slsaprovenance1 tampered.tar
echo '$ ... 不給 --type（預設 custom）'; va --bundle slsa.bundle tabsplit-src.tar
python -I -c '
import base64, json, sys
b = json.load(open(sys.argv[1])); e = b["dsseEnvelope"]
st = json.loads(base64.b64decode(e["payload"]))
st["predicate"]["runDetails"]["builder"]["id"] += "-forged"
e["payload"] = base64.b64encode(json.dumps(st).encode()).decode()
json.dump(b, open(sys.argv[2], "w"))' slsa.bundle forged.bundle
echo '$ ... forged.bundle（payload 改了 builder.id，簽章沒動）'; va --bundle forged.bundle --type slsaprovenance1 tabsplit-src.tar
echo; echo '簽的時候 cosign 不檢查 statement 的 subject 是不是這個檔案：'
echo '$ cosign attest-blob ... --statement slsa.json --bundle wrong.bundle tampered.tar'
cosign attest-blob --key "$K/ch43.key" --signing-config "$CFG" --statement slsa.json --bundle wrong.bundle tampered.tar >/dev/null 2>&1; echo "[exit=$?]"
echo '$ cosign verify-blob-attestation --bundle wrong.bundle ... tampered.tar'; va --bundle wrong.bundle --type slsaprovenance1 tampered.tar

echo; echo '自訂 predicate：agent 變更的紀錄（predicateType 是我們自己定的 URI）'
PT="https://example.com/attestations/agent-change/v0.1"
PS="$(printf 'Add a parse test for a payer outside the participant list.' | shasum -a 256 | cut -d' ' -f1)"
sed -e "s/__PROMPT_SHA256__/$PS/" -e "s/__BASE_COMMIT__/$B/" -e "s/__GIT_COMMIT__/$C/" "$HERE/provenance/agent-change.tmpl.json" > agent-change.json
echo "\$ cosign attest-blob --key ch43.key ... --predicate agent-change.json --type $PT --bundle agent.bundle tabsplit-src.tar"
cosign attest-blob --key "$K/ch43.key" --signing-config "$CFG" --predicate agent-change.json --type "$PT" --bundle agent.bundle tabsplit-src.tar >/dev/null 2>&1; echo "[exit=$?]"
echo "\$ cosign verify-blob-attestation ... --type $PT tabsplit-src.tar"; va --bundle agent.bundle --type "$PT" tabsplit-src.tar
python -I -c '
import base64, json, sys
st = json.loads(base64.b64decode(json.load(open(sys.argv[1]))["dsseEnvelope"]["payload"]))
print("subject:", st["subject"][0]["name"], "| predicate keys:", sorted(st["predicate"]))' agent.bundle
unset HTTPS_PROXY HTTP_PROXY COSIGN_PASSWORD
cd "$HERE"

section "8. 在 tabsplit 上：B1 那一行是誰寫的？fx 測試為什麼沒在跑？"
echo '$ git blame -L 21,21 --porcelain src/tabsplit/allocate.py | 取 commit → 看 trailer'
BL="$(G "$R" blame -L 21,21 --porcelain src/tabsplit/allocate.py | head -1 | cut -c1-7)"
echo "line 21: $(sed -n 21p "$R/src/tabsplit/allocate.py" | sed 's/^ *//')"
echo "blame → $BL  author=$(G "$R" log -1 --format=%an "$BL")  Agent-Model=[$(G "$R" log -1 --format='%(trailers:key=Agent-Model,valueonly)' "$BL")]"
echo '$ git log --format=... -- tests/conftest.py'
G "$R" log --format='%h %an %(trailers:key=Agent-Model,valueonly,separator=%x2C) %(trailers:key=Agent-Session,valueonly,separator=%x2C) %s' -- tests/conftest.py
echo '同一個 run 還做了什麼（trailer 查得到的 + 只有 --grep 查得到的）：'
G "$R" log --format='%h %s' --grep='^Agent-Session: run-7f3a'

if [ "${ONLINE:-0}" = 1 ]; then
  section "9. （ONLINE）gh attestation verify：cli/cli 的 release 檔"
  export XDG_CACHE_HOME="$AV_TC/gh-xdg/cache" XDG_STATE_HOME="$AV_TC/gh-xdg/state" XDG_DATA_HOME="$AV_TC/gh-xdg/data" GH_NO_UPDATE_NOTIFIER=1 GH_PROMPT_DISABLED=1
  DL="$S/dl"; rm -rf "$DL"; mkdir -p "$DL"; cd "$DL" || exit 1
  F=gh_2.102.0_linux_arm64.tar.gz; CK=gh_2.102.0_checksums.txt
  gh release download v2.102.0 --repo cli/cli --pattern "$F" --pattern "$CK" --dir "$DL"
  echo "\$ gh attestation verify $F --repo cli/cli"
  GH_FORCE_TTY=1 gh attestation verify "$F" --repo cli/cli 2>&1 | sed 's/\x1b\[[0-9;]*m//g'; echo "[exit=${PIPESTATUS[0]}]"
  echo "\$ gh attestation verify $F --repo cli/cli   # 非 TTY：成功時不印任何東西"
  gh attestation verify "$F" --repo cli/cli > o.txt 2>&1; echo "[exit=$? bytes=$(wc -c < o.txt | tr -d ' ')]"
  gh attestation verify "$F" --repo cli/cli --format json > v.json
  python -I -c '
import json, sys
r = json.load(open(sys.argv[1]))[0]["verificationResult"]; st = r["statement"]; p = st["predicate"]
print("subjects in this attestation:", len(st["subject"]))
print(json.dumps(p, indent=1))
c = r["signature"]["certificate"]
print("cert.subjectAlternativeName:", c.get("subjectAlternativeName")); print("cert.runnerEnvironment:", c.get("runnerEnvironment"))' v.json
  cp "$F" t.tar.gz; printf 'x' >> t.tar.gz
  echo "\$ gh attestation verify t.tar.gz --repo cli/cli   # 多一個位元組"; gh attestation verify t.tar.gz --repo cli/cli 2>&1; echo "[exit=$?]"
  echo "\$ gh attestation verify $CK --repo cli/cli   # 同一次發佈、但本來就沒附 attestation 的檔案"; gh attestation verify "$CK" --repo cli/cli 2>&1; echo "[exit=$?]"
  python -I -c '
import json, subprocess, sys
names = {s["name"] for s in json.load(open(sys.argv[1]))[0]["verificationResult"]["statement"]["subject"]}
assets = {a["name"] for a in json.loads(subprocess.run(["gh", "release", "view", "v2.102.0", "--repo", "cli/cli", "--json", "assets"], capture_output=True, text=True).stdout)["assets"]}
print(f"release assets: {len(assets)} | 在 subject 裡: {len(assets & names)} | 不在: {sorted(assets - names)}")' v.json
  echo "\$ gh attestation verify $F --repo cli/go-gh"; gh attestation verify "$F" --repo cli/go-gh 2>&1 | sed 's/?per_page.*)/…)/'; echo "[exit=${PIPESTATUS[0]}]"
  echo "\$ gh attestation verify $F --repo cli/cli --signer-workflow cli/cli/.github/workflows/release.yml"
  gh attestation verify "$F" --repo cli/cli --signer-workflow cli/cli/.github/workflows/release.yml 2>&1; echo "[exit=$?]"
  echo "離線：先下載 bundle 與 trusted root，再擋掉網路驗一次"
  gh attestation download "$F" --repo cli/cli >/dev/null 2>&1; gh attestation trusted-root > trusted_root.jsonl
  HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 gh attestation verify "$F" --repo cli/cli \
    --bundle "$(ls sha256:*.jsonl)" --custom-trusted-root trusted_root.jsonl; echo "[exit=$?]"
  section "9b. （ONLINE）網路開著時，驗第 7 節離線簽的 bundle（不加 --insecure-ignore-tlog；驗證不上傳任何東西）"
  export TUF_ROOT="$AV_TC/sigstore-tuf"
  cd "$P" || exit 1
  echo '$ cosign verify-blob --key ch43.pub --bundle tar.bundle tabsplit-src.tar'
  cosign verify-blob --key "$K/ch43.pub" --bundle tar.bundle tabsplit-src.tar 2>&1 | head -1; echo "[exit=${PIPESTATUS[0]}]"
  echo '$ cosign verify-blob-attestation --key ch43.pub --bundle slsa.bundle --type slsaprovenance1 tabsplit-src.tar'
  cosign verify-blob-attestation --key "$K/ch43.pub" --bundle slsa.bundle --type slsaprovenance1 tabsplit-src.tar 2>&1 | head -1; echo "[exit=${PIPESTATUS[0]}]"
fi
echo; echo "done."
