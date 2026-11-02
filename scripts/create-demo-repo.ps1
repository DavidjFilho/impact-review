$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $ScriptDir
$Template = Join-Path $Root "samples\ecommerce-template"
$Demo = Join-Path $Root "demo-repo"

if (Test-Path $Demo) {
    Remove-Item -Recurse -Force $Demo
}
Copy-Item -Path $Template -Destination $Demo -Recurse

Push-Location $Demo
try {
    git init
    git config user.name "ImpactReview Demo"
    git config user.email "demo@impactreview.local"
    git add .
    git commit -m "BASE: calculateFee returns reais"

    $shipping = Join-Path $Demo "src\main\java\com\example\ShippingService.java"
    $cents = @'
package com.example;

public class ShippingService {
    public int calculateFee(double weightKg, double distanceKm) {
        return (int) (((weightKg * 1.5) + (distanceKm * 0.1)) * 100);
    }
}
'@
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($shipping, ($cents + "`n"), $utf8)

    git add .
    git commit -m "HEAD: calculateFee returns cents and callers stay unchanged"

    $base = git rev-parse "HEAD~1"
    $head = git rev-parse HEAD
    Write-Host "BASE $base"
    Write-Host "HEAD $head"
    Write-Host ""
    Write-Host "java -jar target/impact-review.jar review --repo `"$Demo`" --base HEAD~1 --head HEAD --mode both --depth 1 --dry-run"
}
finally {
    Pop-Location
}
