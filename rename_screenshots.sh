#!/bin/bash
# Semems 印花参考图批量重命名脚本
# 用法: bash rename_screenshots.sh <目录路径> [起始编号]
# 示例: bash rename_screenshots.sh "D:/Semems/2印花/5.27"

DIR="${1:-.}"
START="${2:-1}"

if [ ! -d "$DIR" ]; then
  echo "目录不存在: $DIR"
  exit 1
fi

cd "$DIR" || exit 1

n=$START
count=0
for f in $(ls -1 Snipaste_*.png 2>/dev/null | sort); do
  mv "$f" "${n}.png"
  echo "  $f → ${n}.png"
  n=$((n+1))
  count=$((count+1))
done

echo ""
echo "完成: $count 个文件已重命名"
if [ $count -eq 0 ]; then
  echo "提示: 未找到 Snipaste_*.png 文件"
fi
