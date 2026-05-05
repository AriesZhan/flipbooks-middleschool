#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
README_PATH="$ROOT_DIR/README.md"

required_sections=(
  "# flipbooks-middleschool"
  "## 项目介绍"
  "## 快速开始"
  "## 使用手册"
  "## 开发指南"
)

required_commands=(
  'python3 scripts/generate_flipbooks.py'
  'python3 scripts/prepare_app_bundle.py'
  'bash test/verify/scripts/verify_generator_build.sh'
  'npm run sync:android'
  './android/gradlew assembleDebug -p android'
)

echo "EXPECTED_README_PATH=$README_PATH"
if [[ -f "$README_PATH" ]]; then
  echo "ACTUAL_README_PATH=$README_PATH"
else
  echo "ACTUAL_README_PATH=missing"
  exit 1
fi

missing_count=0

for section in "${required_sections[@]}"; do
  echo "EXPECTED_SECTION=$section"
  if grep -Fq "$section" "$README_PATH"; then
    echo "ACTUAL_SECTION=$section"
  else
    echo "ACTUAL_SECTION=missing:$section"
    missing_count=$((missing_count + 1))
  fi
done

for command in "${required_commands[@]}"; do
  echo "EXPECTED_COMMAND=$command"
  if grep -Fq "$command" "$README_PATH"; then
    echo "ACTUAL_COMMAND=$command"
  else
    echo "ACTUAL_COMMAND=missing:$command"
    missing_count=$((missing_count + 1))
  fi
done

echo "EXPECTED_MISSING_COUNT=0"
echo "ACTUAL_MISSING_COUNT=$missing_count"

if [[ "$missing_count" -ne 0 ]]; then
  exit 1
fi
