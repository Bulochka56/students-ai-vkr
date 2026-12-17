param(
    [int]$Limit = 50,
    [string]$Split = 'val'
)

# Запускается из корня проекта. Оба движка получают один и тот же
# детерминированный набор notebooks_pages (seed=42) и одинаковые варианты.
$root = Split-Path -Parent $PSScriptRoot
$python = if ($env:OCR_PYTHON) { $env:OCR_PYTHON } else { 'python' }

$common = @('--dataset', 'notebooks_pages', '--limit', "$Limit", '--preprocessing', 'none', 'clahe', 'otsu', 'deskew', '--split', $Split, '--no-resume')

# Для TrOCR используется CUDA-окружение, для PaddleOCR — окружение Paddle.
# Перед запуском активируйте соответствующее окружение или задайте OCR_PYTHON.
& $python (Join-Path $PSScriptRoot 'run_benchmark.py') '--engine' 'trocr_det' @common
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python (Join-Path $PSScriptRoot 'run_benchmark.py') '--engine' 'paddleocr' @common
exit $LASTEXITCODE
