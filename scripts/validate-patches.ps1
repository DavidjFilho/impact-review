param(
    [int]$Lote = 0,
    [string]$Id = ""
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$JodaDir = Join-Path $Root "data\joda-time"
$PatchesDir = Join-Path $Root "data\patches"
$OraclesDir = Join-Path $Root "data\oracles"

if (-not (Test-Path $JodaDir)) {
    Write-Error "Repositório 'data\joda-time' não encontrado."
    exit 1
}

# 1. Determina a lista de IDs a validar
$targetIds = @()
if ($Id) {
    $targetIds = @($Id)
} elseif ($Lote -gt 0) {
    $start = (($Lote - 1) * 4) + 1
    $end = $start + 3
    for ($i = $start; $i -le $end; $i++) {
        $targetIds += ("PR-{0:D2}" -f $i)
    }
} else {
    for ($i = 1; $i -le 20; $i++) {
        $targetIds += ("PR-{0:D2}" -f $i)
    }
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Validador de Patches e Oráculos (Joda-Time)" -ForegroundColor Cyan
Write-Host " Total de casos a verificar: $($targetIds.Count)" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$results = @()
$allPass = $true

Push-Location $JodaDir
try {
    # Garante que o joda-time está limpo no HEAD
    git reset --hard HEAD --quiet
    git clean -fd --quiet

    foreach ($caseId in $targetIds) {
        $patchFile = Join-Path $PatchesDir "$caseId.patch"
        $oracleFile = Join-Path $OraclesDir "$caseId.json"

        $patchExists = Test-Path $patchFile
        $oracleExists = Test-Path $oracleFile
        $gitApplyClean = $false
        $errorMsg = ""

        # 1. Valida Oráculo JSON
        $oracleValid = $false
        if ($oracleExists) {
            try {
                $oracleJson = Get-Content $oracleFile -Raw -Encoding UTF8 | ConvertFrom-Json
                if ($oracleJson.id -and $oracleJson.changeset -and $oracleJson.oracle) {
                    $oracleValid = $true
                } else {
                    $errorMsg = "JSON incompleto"
                }
            } catch {
                $errorMsg = "JSON inválido"
            }
        } else {
            $errorMsg = "Oráculo ausente"
        }

        # 2. Valida Git Apply
        if ($patchExists) {
            try {
                $patchResolved = (Resolve-Path $patchFile).Path
                $checkOut = git apply --check $patchResolved 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $gitApplyClean = $true
                } else {
                    $errorMsg = "git apply falhou"
                }
            } catch {
                $errorMsg = "git apply erro"
            }
        } else {
            $errorMsg = "Patch ausente"
        }

        $status = if ($patchExists -and $oracleValid -and $gitApplyClean) { "PASS" } else { "FAIL" }
        if ($status -eq "FAIL") { $allPass = $false }

        $results += [PSCustomObject]@{
            Id          = $caseId
            Patch       = if ($patchExists) { "OK" } else { "FALTA" }
            Oracle      = if ($oracleValid) { "OK" } else { "FALTA" }
            GitApply    = if ($gitApplyClean) { "LIMPO" } else { "ERRO" }
            Status      = $status
            Detalhes    = $errorMsg
        }
    }
} finally {
    git reset --hard HEAD --quiet
    git clean -fd --quiet
    Pop-Location
}

Write-Host ""
$results | Format-Table -AutoSize

if ($allPass) {
    Write-Host ">>> TODOS OS CASOS VALIDADOS COM SUCESSO! <<<" -ForegroundColor Green
} else {
    Write-Host ">>> ALGUNS CASOS FALHARAM OU ESTÃO AUSENTES. Verifique a tabela acima. <<<" -ForegroundColor Yellow
}
