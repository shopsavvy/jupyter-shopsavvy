#!/bin/bash
set -e
echo "ShopSavvy Jupyter Magic Tests"
echo "=============================="
echo "Running structural checks..."
echo ""
echo "Checking required files..."
REQUIRED="src/jupyter_shopsavvy/__init__.py src/jupyter_shopsavvy/magic.py pyproject.toml README.md"
MISSING=0
for f in $REQUIRED; do
  if [ ! -f "$f" ]; then echo "  Missing: $f"; MISSING=$((MISSING + 1)); fi
done
if [ $MISSING -eq 0 ]; then echo "  All required files present"; else echo "  $MISSING missing"; exit 1; fi

echo "Checking Python syntax..."
if command -v python3 &> /dev/null; then
  ERRORS=0
  for f in src/jupyter_shopsavvy/*.py; do
    if ! python3 -c "import ast; ast.parse(open('$f').read())" 2>/dev/null; then
      echo "  Syntax error: $f"; ERRORS=$((ERRORS + 1))
    fi
  done
  if [ $ERRORS -eq 0 ]; then echo "  All Python files pass syntax check"; else exit 1; fi
fi
echo ""
echo "All unit checks passed"
