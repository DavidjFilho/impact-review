param(
    [string]$Id = "",
    [string]$Mode = "both",
    [int]$Depth = 1,
    [string]$Model = "",
    [string]$Provider = "ollama",
    [string]$OutputDir = "output\benchmark",
    [Alias("Simular")]
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $Root ".env"
$JodaDir = Join-Path $Root "data\joda-time"
$PatchesDir = Join-Path $Root "data\patches"
$OraclesDir = Join-Path $Root "data\oracles"
$JarPath = Join-Path $Root "target\impact-review.jar"

# 1. Carrega variáveis do arquivo .env automaticamente
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | Where-Object { $_ -match '=' -and -not ($_ -match '^\s*#') } | ForEach-Object {
        $parts = $_ -split '=', 2
        $name = $parts[0].Trim()
        $val = $parts[1].Trim()
        [System.Environment]::SetEnvironmentVariable($name, $val, "Process")
    }
}

# 2. Validações preliminares do ambiente
if (-not (Test-Path $JarPath)) {
    Write-Error "target\impact-review.jar não encontrado. Execute 'mvn clean package' primeiro."
    exit 1
}

if (-not (Test-Path $JodaDir)) {
    Write-Error "Repositório 'data\joda-time' não encontrado."
    exit 1
}

if (-not (Test-Path $OraclesDir)) {
    Write-Error "Diretório 'data\oracles' não encontrado."
    exit 1
}

# 3. Configura credenciais e modelo se NÃO for DryRun
if (-not $DryRun) {
    if ($Provider -eq "gemini") {
        $apiKey = if ($env:GEMINI_API_KEY) {
            $env:GEMINI_API_KEY
        } elseif ($env:GOOGLE_API_KEY) {
            $env:GOOGLE_API_KEY
        } elseif ($env:OLLAMA_API_KEY -and ($env:OLLAMA_API_KEY -match '^AIzaSy')) {
            $env:OLLAMA_API_KEY
        } else { "" }

        if (-not $apiKey -or $apiKey -match '^AIzaSy_SEU_TOKEN|^seu_token') {
            Write-Host ""
            Write-Host "ERRO: GEMINI_API_KEY não encontrada no arquivo .env!" -ForegroundColor Red
            Write-Host "Adicione sua chave do Google AI Studio no arquivo .env:" -ForegroundColor Yellow
            Write-Host "GEMINI_API_KEY=AIzaSy..." -ForegroundColor White
            Write-Host "Obtenha uma chave gratuita em: https://aistudio.google.com/apikey" -ForegroundColor Cyan
            Write-Host ""
            exit 1
        }

        $env:LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
        $env:OLLAMA_API_KEY = $apiKey

        if (-not $Model) {
            $Model = if ($env:GEMINI_MODEL) { $env:GEMINI_MODEL } else { "gemini-3.1-pro-preview" }
        }
        $env:LLM_TEMPERATURE = "0.1"
    } else {
        # Provedor Revisor: Ollama Cloud (https://ollama.com/v1)
        $baseUrl = if ($env:REVIEWER_BASE_URL) { $env:REVIEWER_BASE_URL } elseif ($env:LLM_BASE_URL) { $env:LLM_BASE_URL } else { "https://ollama.com/v1" }
        $apiKey = if ($env:REVIEWER_API_KEY) { $env:REVIEWER_API_KEY } elseif ($env:LLM_API_KEY) { $env:LLM_API_KEY } elseif ($env:OLLAMA_API_KEY) { $env:OLLAMA_API_KEY } else { "" }

        if (-not $apiKey -or $apiKey -match '^seu_token|^gsk_') {
            Write-Host ""
            Write-Host "ERRO: Token do Ollama Cloud não encontrado no arquivo .env!" -ForegroundColor Red
            Write-Host "Defina LLM_API_KEY ou REVIEWER_API_KEY no arquivo .env." -ForegroundColor Yellow
            Write-Host ""
            exit 1
        }

        $env:LLM_BASE_URL = $baseUrl
        $env:LLM_API_KEY = $apiKey
        $env:OLLAMA_API_KEY = $apiKey
        $env:REVIEWER_BASE_URL = $baseUrl
        $env:REVIEWER_API_KEY = $apiKey

        if (-not $Model) {
            $Model = if ($env:REVIEWER_MODEL) { $env:REVIEWER_MODEL } elseif ($env:LLM_MODEL) { $env:LLM_MODEL } else { "gpt-oss:120b" }
        }
        $env:LLM_TEMPERATURE = if ($env:REVIEWER_TEMPERATURE) { $env:REVIEWER_TEMPERATURE } elseif ($env:LLM_TEMPERATURE) { $env:LLM_TEMPERATURE } else { "0.1" }
        $env:REVIEWER_TEMPERATURE = $env:LLM_TEMPERATURE
    }

    $env:LLM_MODEL = $Model
    $env:REVIEWER_MODEL = $Model
}

# 4. Seleciona os casos a processar
$filter = if ($Id) { "$Id.json" } else { "*.json" }
$oracleFiles = Get-ChildItem -Path $OraclesDir -Filter $filter | Sort-Object Name

if ($oracleFiles.Count -eq 0) {
    Write-Warning "Nenhum oráculo encontrado em $OraclesDir correspondente ao filtro '$filter'."
    exit 0
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " ImpactReview: Revisão de Código" -ForegroundColor Cyan
Write-Host " Total de casos: $($oracleFiles.Count) | Modo: $Mode | Profundidade: $Depth" -ForegroundColor Green
if ($DryRun) {
    Write-Host " Modo: DRY-RUN (simulação local sem chamadas ao LLM)" -ForegroundColor Yellow
} else {
    Write-Host " Provedor: $Provider | Endpoint: $env:LLM_BASE_URL" -ForegroundColor Green
    Write-Host " Modelo: $env:LLM_MODEL | Temp: $env:LLM_TEMPERATURE" -ForegroundColor Green
}
if ($Id) {
    Write-Host " Filtrando apenas o caso: $Id" -ForegroundColor Yellow
}
Write-Host "==========================================================" -ForegroundColor Cyan

# 5. Itera sobre cada caso aplicando o patch e executando o Java CLI
foreach ($file in $oracleFiles) {
    $oracle = Get-Content $file.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    $caseId = $oracle.id
    $patchFile = Join-Path $PatchesDir "$caseId.patch"

    Write-Host "`n>>> Processando [$caseId]: $($oracle.title) <<<" -ForegroundColor Yellow

    if (-not (Test-Path $patchFile)) {
        Write-Warning "Patch não encontrado: $patchFile. Pulando..."
        continue
    }

    Push-Location $JodaDir
    $base = ""
    try {
        git reset --hard HEAD --quiet
        git clean -fd --quiet
        $base = git rev-parse HEAD

        git apply (Resolve-Path $patchFile)
        git add -u
        git commit -m "HEAD: Mutation for $caseId" --quiet
        $head = git rev-parse HEAD

        $outputDir = Join-Path (Join-Path $Root $OutputDir) $caseId

        $cmdArgs = @(
            "-jar", $JarPath,
            "review",
            "--repo", $JodaDir,
            "--base", $base,
            "--head", $head,
            "--mode", $Mode,
            "--depth", $Depth,
            "--output", $outputDir
        )
        if ($DryRun) {
            $cmdArgs += "--dry-run"
        }

        & java $cmdArgs

        # Copia o oráculo para a pasta de saída para referência do avaliador
        Copy-Item -Path $file.FullName -Destination (Join-Path $outputDir "oracle.json") -Force
        Write-Host "Concluído $caseId -> $outputDir" -ForegroundColor Green
    } finally {
        if ($base) { git reset --hard $base --quiet }
        git clean -fd --quiet
        Pop-Location
    }
}

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host " Execução concluída com sucesso!" -ForegroundColor Green
Write-Host " Resultados em: $OutputDir\" -ForegroundColor Green
if (-not $DryRun) {
    Write-Host " - review-c1.json (Comentários da condição diff-only)" -ForegroundColor White
    Write-Host " - review-c2.json (Comentários da condição diff + CIA)" -ForegroundColor White
    Write-Host " - report.md      (Relatório comparativo consolidado)" -ForegroundColor White
} else {
    Write-Host " - prompt-c1.txt  (Prompt diff-only gerado)" -ForegroundColor White
    Write-Host " - prompt-c2.txt  (Prompt diff + CIA gerado com chamadores)" -ForegroundColor White
    Write-Host " - report.md      (Relatório da análise estática)" -ForegroundColor White
}
Write-Host "==========================================================" -ForegroundColor Green
