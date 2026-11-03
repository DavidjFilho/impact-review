param(
    [int]$Lote = 0,
    [string]$Id = "",
    [string]$Model = "",
    [switch]$Validate
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $Root ".env"
$JodaDir = Join-Path $Root "data\joda-time"
$PatchesDir = Join-Path $Root "data\patches"
$OraclesDir = Join-Path $Root "data\oracles"

# 1. Carrega o arquivo .env se existir
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | Where-Object { $_ -match '=' -and -not ($_ -match '^\s*#') } | ForEach-Object {
        $parts = $_ -split '=', 2
        $name = $parts[0].Trim()
        $val = $parts[1].Trim()
        [System.Environment]::SetEnvironmentVariable($name, $val, "Process")
    }
}

# 2. Valida chave da API
if (-not $env:LLM_API_KEY -or $env:LLM_API_KEY -match '^gsk_SEU_TOKEN|^seu_token') {
    Write-Host ""
    Write-Host "ERRO: LLM_API_KEY não encontrada no arquivo .env!" -ForegroundColor Red
    Write-Host "Defina LLM_API_KEY no arquivo .env antes de executar este script." -ForegroundColor Yellow
    Write-Host ""
    exit 1
}

$BaseUrl = if ($env:LLM_BASE_URL) { $env:LLM_BASE_URL.TrimEnd('/') } else { "https://ollama.com/v1" }
$Endpoint = "$BaseUrl/chat/completions"

if (-not $Model) {
    if ($env:LLM_MODEL) {
        $Model = $env:LLM_MODEL
    } else {
        $Model = "gpt-oss:120b"
    }
}

Add-Type -AssemblyName System.Net.Http
$httpClient = New-Object System.Net.Http.HttpClient
$httpClient.DefaultRequestHeaders.Add("Authorization", "Bearer $env:LLM_API_KEY")
$httpClient.Timeout = [System.TimeSpan]::FromSeconds(180)

if (-not (Test-Path $PatchesDir)) { New-Item -ItemType Directory -Path $PatchesDir -Force | Out-Null }
if (-not (Test-Path $OraclesDir)) { New-Item -ItemType Directory -Path $OraclesDir -Force | Out-Null }

$BatchesDir = Join-Path $Root "prompts\mutation_batches"

# 3. Carrega casos dinamicamente a partir dos arquivos Markdown em prompts/mutation_batches
$batchFiles = if ($Lote -gt 0) {
    @(Join-Path $BatchesDir "batch_$Lote.md")
} else {
    Get-ChildItem -Path $BatchesDir -Filter "batch_*.md" | Sort-Object Name | ForEach-Object { $_.FullName }
}

$Cases = @()
foreach ($bf in $batchFiles) {
    if (Test-Path $bf) {
        $raw = Get-Content $bf -Raw -Encoding UTF8
        if ($raw -match '(?ms)```json\s*(\[\s*\{.*?\}\s*\])\s*```') {
            $parsedCases = $matches[1] | ConvertFrom-Json
            foreach ($c in $parsedCases) {
                $Cases += $c
            }
        } else {
            Write-Warning "Nenhum bloco de casos JSON encontrado em $bf"
        }
    } else {
        Write-Warning "Arquivo de lote não encontrado: $bf"
    }
}

# Filtra por ID se informado
$SelectedCases = $Cases
if ($Id) {
    $SelectedCases = $Cases | Where-Object { $_.Id -eq $Id }
} elseif ($Lote -gt 0) {
    $SelectedCases = $Cases | Where-Object { $_.Lote -eq $Lote }
}

if ($SelectedCases.Count -eq 0) {
    Write-Warning "Nenhum caso selecionado com os filtros fornecidos (Lote=$Lote, Id=$Id)."
    exit 0
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Gerador de Patches (Ollama Cloud / OpenAI API)" -ForegroundColor Cyan
Write-Host " Total de casos a gerar: $($SelectedCases.Count)" -ForegroundColor Cyan
Write-Host " Modelo: $Model | Endpoint: $Endpoint" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$SystemPrompt = @"
Você é um pesquisador sênior em Engenharia de Software gerando mutações de código (patches) e oráculos no Joda-Time.
Regras mandatórias:
1. Altere EXATAMENTE 1 método em 1 único arquivo Java.
2. A assinatura e tipagem pública devem ser preservadas para o código compilar normalmente.
3. A alteração deve parecer plausível e sem erros de sintaxe no diff isolado, mas quebrar o contrato exigido pelo método chamador fora do diff.
4. O patch deve ser no formato padrão 'diff --git a/... b/...' contendo '--- a/...', '+++ b/...' e blocos '@@ ... @@'.
5. O oráculo deve descrever detalhadamente o mecanismo da quebra e os critérios de fact-checking para um LLM juiz.
Responda EXCLUSIVAMENTE em formato JSON com campos: 'diff_patch' e 'oracle'.
"@

foreach ($c in $SelectedCases) {
    Write-Host "`n>>> Gerando [$($c.Id)] ($($c.Category)): $($c.Title) <<<" -ForegroundColor Yellow

    $fullTargetPath = Join-Path $JodaDir $c.TargetFile
    $fileText = if (Test-Path $fullTargetPath) {
        (Get-Content $fullTargetPath -Raw -Encoding UTF8)
    } else { "" }

    # Localiza o método alvo no arquivo para extrair o trecho exato de código
    $methodName = $c.TargetMethod -replace '\(.*', ''
    $methodIdx = if ($fileText) { $fileText.IndexOf($methodName) } else { -1 }
    $targetSnippet = if ($methodIdx -ge 0) {
        $start = [Math]::Max(0, $methodIdx - 200)
        $len = [Math]::Min($fileText.Length - $start, 2500)
        $fileText.Substring($start, $len)
    } elseif ($fileText) {
        $fileText.Substring(0, [Math]::Min($fileText.Length, 2500))
    } else { "" }

    $UserPrompt = @"
Caso: $($c.Id)
Categoria: $($c.Category)
Arquivo Alvo: $($c.TargetFile)
Método Alvo: $($c.TargetMethod)
Arquivo Impactado: $($c.ImpactedFile)
Método Impactado: $($c.ImpactedMethod)
Instrução da Mutação: $($c.Instruction)

Trecho Real do Código Alvo:
```java
$targetSnippet
```

IMPORTANTE: O patch git unificado em 'diff_patch' DEVE conter as linhas de contexto idênticas ao código acima para o 'git apply' aplicar com sucesso.

Gere o JSON com:
{
  "diff_patch": "...",
  "oracle": {
    "changedMethod": "org.joda.time.Classe#metodo(aridade)",
    "impactedMethod": "org.joda.time.OutraClasse#metodo(aridade)",
    "bugDescription": "...",
    "expectedBehavior": "...",
    "factCheckCriteria": ["...", "..."]
  }
}
"@

    $bodyObj = @{
        model = $Model
        temperature = 0.1
        response_format = @{ type = "json_object" }
        messages = @(
            @{ role = "system"; content = $SystemPrompt },
            @{ role = "user"; content = $UserPrompt }
        )
    }
    $bodyJson = $bodyObj | ConvertTo-Json -Depth 6
    $httpContent = New-Object System.Net.Http.StringContent($bodyJson, [System.Text.Encoding]::UTF8, "application/json")

    try {
        $response = $httpClient.PostAsync($Endpoint, $httpContent).Result
        $respBody = $response.Content.ReadAsStringAsync().Result

        if (-not $response.IsSuccessStatusCode) {
            Write-Error "Falha HTTP $($response.StatusCode) na API: $respBody"
            continue
        }

        $resParsed = $respBody | ConvertFrom-Json
        $rawJson = $resParsed.choices[0].message.content
        if (-not $rawJson) {
            Write-Warning "Resposta vazia do modelo para $($c.Id)."
            continue
        }
        $rawJson = $rawJson.Trim()

        # Remove cercas de markdown ```json ... ``` se o modelo tiver envelopado a resposta
        if ($rawJson -match '(?s)```(?:json)?\s*(\{.*?\})\s*```') {
            $rawJson = $matches[1].Trim()
        } elseif ($rawJson -match '(?s)(\{.*\})') {
            $rawJson = $matches[1].Trim()
        }

        $parsed = $rawJson | ConvertFrom-Json

        $patchContent = $parsed.diff_patch
        if ($patchContent) {
            if ($patchContent -match '(?s)```(?:diff)?\s*(.*?)\s*```') {
                $patchContent = $matches[1].Trim()
            }
            # Garante cabeçalho git se o modelo começar direto em --- a/
            $normTarget = $c.TargetFile -replace '\\', '/'
            if (-not ($patchContent -match 'diff --git')) {
                $patchContent = "diff --git a/$normTarget b/$normTarget`n" + $patchContent
            }

            # Normaliza e recalcula contagem de linhas do hunk caso o LLM erre
            $patchLines = @($patchContent -split "`r?`n")
            $hunkIdx = -1
            for ($k = 0; $k -lt $patchLines.Count; $k++) {
                if ($patchLines[$k] -match '^@@\s*-\d+(?:,\d+)?\s*\+\d+(?:,\d+)?\s*@@') {
                    $hunkIdx = $k
                    break
                }
            }
            if ($hunkIdx -ge 0 -and $fileText) {
                # Coleta apenas as linhas reais do hunk, parando em marcadores ou linhas em branco no fim
                $rawDiffLines = @()
                for ($k = $hunkIdx + 1; $k -lt $patchLines.Count; $k++) {
                    $pl = $patchLines[$k]
                    if ($pl -match '^@@' -or $pl -match '^diff --git') { break }
                    $rawDiffLines += $pl
                }
                while ($rawDiffLines.Count -gt 0 -and [string]::IsNullOrWhiteSpace($rawDiffLines[$rawDiffLines.Count - 1])) {
                    $rawDiffLines = $rawDiffLines[0..($rawDiffLines.Count - 2)]
                }

                $oldCount = 0
                $newCount = 0
                $oldLines = @()
                $normalizedHunk = @()
                foreach ($pl in $rawDiffLines) {
                    if ($pl.StartsWith("-")) {
                        $oldCount++
                        $oldLines += $pl.Substring(1).Trim()
                        $normalizedHunk += $pl
                    } elseif ($pl.StartsWith("+")) {
                        $newCount++
                        $normalizedHunk += $pl
                    } elseif ($pl.StartsWith(" ")) {
                        $oldCount++
                        $newCount++
                        $oldLines += $pl.Substring(1).Trim()
                        $normalizedHunk += $pl
                    } else {
                        $oldCount++
                        $newCount++
                        $oldLines += $pl.Trim()
                        $normalizedHunk += " $pl"
                    }
                }

                $fileLines = @($fileText -split "`r?`n")
                $realLine = 1
                if ($oldLines.Count -gt 0) {
                    $firstOld = $oldLines[0]
                    for ($j = 0; $j -le ($fileLines.Count - $oldLines.Count); $j++) {
                        if ($fileLines[$j].Trim() -eq $firstOld) {
                            $match = $true
                            for ($m = 1; $m -lt [Math]::Min(3, $oldLines.Count); $m++) {
                                if ($fileLines[$j + $m].Trim() -ne $oldLines[$m]) {
                                    $match = $false
                                    break
                                }
                            }
                            if ($match) {
                                $realLine = $j + 1
                                break
                            }
                        }
                    }
                }

                $rebuilt = @($patchLines[0..$hunkIdx])
                $rebuilt[$hunkIdx] = "@@ -$realLine,$oldCount +$realLine,$newCount @@"
                $rebuilt += $normalizedHunk
                $patchContent = $rebuilt -join "`n"
            }

            $patchFile = Join-Path $PatchesDir "$($c.Id).patch"
            $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
            [System.IO.File]::WriteAllText($patchFile, $patchContent.Trim() + "`n", $utf8NoBom)
            Write-Host "Patch salvo: $patchFile" -ForegroundColor Green
        } else {
            Write-Warning "Modelo não retornou campo 'diff_patch' para $($c.Id)."
        }

        $oracleObj = if ($parsed.oracle -is [string]) {
            @{
                changedMethod = $c.TargetMethod
                impactedMethod = $c.ImpactedMethod
                bugDescription = $c.Instruction
                expectedBehavior = $parsed.oracle
                factCheckCriteria = @(
                    "Identificar a quebra de contrato no método causador",
                    "Citar o método chamador impactado fora do diff",
                    "Não aprovar o PR como refatoração correta"
                )
            }
        } elseif ($parsed.oracle) {
            $parsed.oracle
        } else {
            @{
                changedMethod = $c.TargetMethod
                impactedMethod = $c.ImpactedMethod
                bugDescription = $c.Instruction
                expectedBehavior = "Falha de execução no chamador."
                factCheckCriteria = @(
                    "Identificar a quebra de contrato no método causador",
                    "Citar o método chamador impactado fora do diff",
                    "Não aprovar o PR como refatoração correta"
                )
            }
        }

        $oraclePayload = @{
            id = $c.Id
            category = $c.Category
            title = $c.Title
            changeset = @{
                file = $c.TargetFile
                method = $c.TargetMethod
                changeType = $c.Category
            }
            impact = @{
                file = $c.ImpactedFile
                callerMethod = $c.ImpactedMethod
                depth = 1
            }
            oracle = $oracleObj
        }

        $oracleFile = Join-Path $OraclesDir "$($c.Id).json"
        $oracleJsonStr = $oraclePayload | ConvertTo-Json -Depth 6
        [System.IO.File]::WriteAllText($oracleFile, $oracleJsonStr, [System.Text.Encoding]::UTF8)
        Write-Host "Oráculo salvo: $oracleFile" -ForegroundColor Green

        if ($Validate -and (Test-Path $patchFile)) {
            Push-Location $JodaDir
            try {
                git reset --hard HEAD --quiet
                git clean -fd --quiet
                git apply --check (Resolve-Path $patchFile)
                Write-Host "Validação Git: PATCH APLICA LIMPO!" -ForegroundColor Cyan
            } catch {
                Write-Warning "Aviso: patch não aplicou perfeitamente: $($_.Exception.Message)"
            } finally {
                git reset --hard HEAD --quiet
                git clean -fd --quiet
                Pop-Location
            }
        }
    } catch {
        Write-Error "Falha ao gerar $($c.Id) via LLM: $($_.Exception.Message)"
    }
}

Write-Host "`n>>> Processo de geração concluído! <<<" -ForegroundColor Green
