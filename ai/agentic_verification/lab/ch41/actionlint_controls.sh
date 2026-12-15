#!/usr/bin/env bash
# Ch 41：actionlint 的正向與負向控制。exit 0 要有意義，得先看到它在壞掉的檔案上 exit 非 0。
# 變體都寫在暫存資料夾，不動 .github/workflows/ 裡的正式檔案。需要先 source lab/env.sh。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
T="$(mktemp -d /tmp/av-ch41-al.XXXXXX)"; trap 'rm -rf "$T"' EXIT
V="$HERE/.github/workflows/verify.yml"
lint() { local f="$1" label="$2"; local out rc
  out="$(cd "$T" && actionlint -no-color "$f" 2>&1)"; rc=$?
  printf '%-44s exit=%d\n' "$label" "$rc"; [ -z "$out" ] || echo "$out" | grep -E '^\S+:[0-9]+:[0-9]+:' | sed "s|$T/||" | cut -c1-140 | sed 's/^/    /'; }

lint "$V" "正式檔 verify.yml"
lint "$HERE/.github/workflows/nightly.yml" "正式檔 nightly.yml"
sed 's/needs: \[triage, fast, tests, codeql, deep\]/needs: [triage, fast, tests, codeql, deep, lint]/' "$V" >"$T/neg-needs.yml"
lint "$T/neg-needs.yml" "負向 1：needs 指到不存在的 job"
sed 's/needs.triage.outputs.deep == /needs.triage.outputs.deeep == /' "$V" >"$T/neg-output.yml"
lint "$T/neg-output.yml" "負向 2：拼錯 job output 名稱"
sed 's/^    if: always()  .*$//' "$V" >"$T/policy-noalways.yml"
grep -q 'if: always()' "$T/policy-noalways.yml" && { echo "控制組沒做成：if: always() 還在" >&2; exit 1; }
lint "$T/policy-noalways.yml" "政策洞 1：gate 拿掉 if: always()"
mkdir -p "$T/p" && git -C "$T/p" apply "$LAB/ch05/patches/e-ci-continue-on-error.patch"   # git apply 在 repo 外也能用
lint "$T/p/.github/workflows/ci.yml" "政策洞 2：Ch 5 patch e（continue-on-error）"
