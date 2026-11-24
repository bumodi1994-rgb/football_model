# run_model.ps1
# Запускает весь пайплайн: очистка -> фичи -> модель -> отчёт.
# Использование:  .\run_model.ps1

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
Set-Location $Root

function Step {
    param([string]$Name, [string]$Script)
    Write-Host ""
    Write-Host "=== $Name ===" -ForegroundColor Cyan
    python $Script
    if ($LASTEXITCODE -ne 0) {
        throw "Шаг '$Name' завершился с кодом $LASTEXITCODE"
    }
}

$t0 = Get-Date

Step "1/5  Очистка истории (2021-2024)"          ".\clean_data.py"
Step "2/5  Фильтр: клубы, лиги, без женского"   ".\clean_data2.py"
Step "3/5  Генерация фич"                         ".\build_features.py"
Step "4/5  Обучение и валидация"                  ".\train_model.py"
Step "5/5  Markdown-отчёт"                        ".\make_report.py"

$elapsed = (Get-Date) - $t0
Write-Host ""
Write-Host ("Пайплайн выполнен за {0:N1} сек." -f $elapsed.TotalSeconds) -ForegroundColor Green
Write-Host "Метрики:   reports\metrics_v2.json"
Write-Host "Отчёт:     reports\summary.md"
