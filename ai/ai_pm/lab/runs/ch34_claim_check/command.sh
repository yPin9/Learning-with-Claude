#!/bin/sh
# 配方 P（BIBLE 第 4 節）。在一個乾淨的工作目錄裡跑；工作目錄裡只有下面複製進去的檔案與 prompt.md。
# 作者實跑的工作目錄：/tmp/lab/aipm/part08/work/ch34_claim_check
mkdir -p "$(dirname case-study.md)" && cp ai/ai_pm/lab/runs/ch34_claim_check/case-study_r0.txt case-study.md
mkdir -p "$(dirname evidence-index.md)" && cp ai/ai_pm/lab/runs/ch34_claim_check/evidence-index_r0.txt evidence-index.md
mkdir -p "$(dirname KEY_NUMBERS.md)" && cp ai/ai_pm/lab/KEY_NUMBERS.md KEY_NUMBERS.md
mkdir -p "$(dirname README.md)" && cp ai/ai_pm/lab/README.md README.md
mkdir -p "$(dirname artifacts/baseline_numbers.json)" && cp ai/ai_pm/lab/artifacts/baseline_numbers.json artifacts/baseline_numbers.json
mkdir -p "$(dirname artifacts/data-classification.md)" && cp ai/ai_pm/lab/artifacts/data-classification.md artifacts/data-classification.md
mkdir -p "$(dirname artifacts/insights.md)" && cp ai/ai_pm/lab/artifacts/insights.md artifacts/insights.md
mkdir -p "$(dirname artifacts/launch-decision.md)" && cp ai/ai_pm/lab/artifacts/launch-decision.md artifacts/launch-decision.md
mkdir -p "$(dirname artifacts/launch-gates.md)" && cp ai/ai_pm/lab/artifacts/launch-gates.md artifacts/launch-gates.md
mkdir -p "$(dirname artifacts/options-review.md)" && cp ai/ai_pm/lab/artifacts/options-review.md artifacts/options-review.md
mkdir -p "$(dirname artifacts/options.md)" && cp ai/ai_pm/lab/artifacts/options.md artifacts/options.md
mkdir -p "$(dirname artifacts/pilot-plan.md)" && cp ai/ai_pm/lab/artifacts/pilot-plan.md artifacts/pilot-plan.md
mkdir -p "$(dirname artifacts/prd-v1.1-revision.md)" && cp ai/ai_pm/lab/artifacts/prd-v1.1-revision.md artifacts/prd-v1.1-revision.md
mkdir -p "$(dirname artifacts/problem-statement.md)" && cp ai/ai_pm/lab/artifacts/problem-statement.md artifacts/problem-statement.md
mkdir -p "$(dirname artifacts/proposal.md)" && cp ai/ai_pm/lab/artifacts/proposal.md artifacts/proposal.md
mkdir -p "$(dirname artifacts/taxonomy.md)" && cp ai/ai_pm/lab/artifacts/taxonomy.md artifacts/taxonomy.md
mkdir -p "$(dirname artifacts/testset-design.md)" && cp ai/ai_pm/lab/artifacts/testset-design.md artifacts/testset-design.md
mkdir -p "$(dirname artifacts/themes.md)" && cp ai/ai_pm/lab/artifacts/themes.md artifacts/themes.md
mkdir -p "$(dirname artifacts/version-comparison.md)" && cp ai/ai_pm/lab/artifacts/version-comparison.md artifacts/version-comparison.md
mkdir -p "$(dirname runs/ch13_options/result.md)" && cp ai/ai_pm/lab/runs/ch13_options/result.md runs/ch13_options/result.md
mkdir -p "$(dirname runs/ch26_proposal_numbers/proposal_numbers.txt)" && cp ai/ai_pm/lab/runs/ch26_proposal_numbers/proposal_numbers.txt runs/ch26_proposal_numbers/proposal_numbers.txt
mkdir -p "$(dirname runs/ch27_pilot_queries/sample_size.txt)" && cp ai/ai_pm/lab/runs/ch27_pilot_queries/sample_size.txt runs/ch27_pilot_queries/sample_size.txt
mkdir -p "$(dirname runs/ch32_compare/g01_compare.txt)" && cp ai/ai_pm/lab/runs/ch32_compare/g01_compare.txt runs/ch32_compare/g01_compare.txt
mkdir -p "$(dirname runs/ch32_compare/g02_name_leak_v1.txt)" && cp ai/ai_pm/lab/runs/ch32_compare/g02_name_leak_v1.txt runs/ch32_compare/g02_name_leak_v1.txt
mkdir -p "$(dirname runs/ch32_compare/g02_name_leak_v2.txt)" && cp ai/ai_pm/lab/runs/ch32_compare/g02_name_leak_v2.txt runs/ch32_compare/g02_name_leak_v2.txt
mkdir -p "$(dirname runs/ch32_compare/p00_gate_check.txt)" && cp ai/ai_pm/lab/runs/ch32_compare/p00_gate_check.txt runs/ch32_compare/p00_gate_check.txt
mkdir -p "$(dirname runs/ch32_compare/x_breakdown.txt)" && cp ai/ai_pm/lab/runs/ch32_compare/x_breakdown.txt runs/ch32_compare/x_breakdown.txt
mkdir -p "$(dirname runs/ch34_upstream/cite_insights.txt)" && cp ai/ai_pm/lab/runs/ch34_upstream/cite_insights.txt runs/ch34_upstream/cite_insights.txt
mkdir -p "$(dirname runs/ch34_upstream/cite_themes.txt)" && cp ai/ai_pm/lab/runs/ch34_upstream/cite_themes.txt runs/ch34_upstream/cite_themes.txt
mkdir -p "$(dirname runs/ch38_queries/met15_mobile_conversion.txt)" && cp ai/ai_pm/lab/runs/ch38_queries/met15_mobile_conversion.txt runs/ch38_queries/met15_mobile_conversion.txt
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 80 --output-format json --tools "Read" < /dev/null > output.json
