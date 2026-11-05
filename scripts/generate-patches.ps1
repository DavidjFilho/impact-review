param(
    [int]$Lote = 0,
    [string]$Id = "",
    [string]$Model = "",
    [switch]$NoValidate
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$ScriptPy = Join-Path $Root "scripts\generate-patches.py"

if (-not (Test-Path $ScriptPy)) {
    Write-Error "Script scripts\generate-patches.py não encontrado."
    exit 1
}

$argsList = @()
if ($Id) {
    $argsList += "-i", $Id
}
if ($Lote -gt 0) {
    $argsList += "-l", $Lote
}
if ($Model) {
    $argsList += "--model", $Model
}
if ($NoValidate) {
    $argsList += "--no-validate"
}

python $ScriptPy @argsList
