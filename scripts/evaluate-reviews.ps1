param(
    [string]$Id = "",
    [string]$BenchmarkDir = "output/benchmark",
    [string]$OraclesDir = "data/oracles",
    [string]$Model = "",
    [Alias("Simular")]
    [switch]$DryRun,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$ScriptPy = Join-Path $Root "scripts\evaluate-reviews.py"

if (-not (Test-Path $ScriptPy)) {
    Write-Error "Script scripts\evaluate-reviews.py não encontrado."
    exit 1
}

$argsList = @()
if ($Id) {
    $argsList += "-i", $Id
}
if ($BenchmarkDir) {
    $argsList += "--benchmark-dir", $BenchmarkDir
}
if ($OraclesDir) {
    $argsList += "--oracles-dir", $OraclesDir
}
if ($Model) {
    $argsList += "--model", $Model
}
if ($DryRun) {
    $argsList += "--dry-run"
}
if ($Force) {
    $argsList += "--force"
}

python $ScriptPy @argsList
