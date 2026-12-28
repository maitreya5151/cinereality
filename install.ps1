<#
.SYNOPSIS
Installs CineReality as a Google Antigravity Plugin + Skill (Global or Workspace scope).
#>
param(
    [ValidateSet("global", "workspace")]
    [string]$Scope = "global"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

if ($Scope -eq "global") {
    $PluginDst = Join-Path $env:USERPROFILE ".gemini\config\plugins\cinereality"
    $SkillDst  = Join-Path $env:USERPROFILE ".gemini\config\skills\cinereality"
} else {
    $PluginDst = Join-Path (Get-Location) ".agents\plugins\cinereality"
    $SkillDst  = Join-Path (Get-Location) ".agents\skills\cinereality"
}

Write-Host "[CineReality] Installing ($Scope scope)..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path (Split-Path $PluginDst) | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $SkillDst)  | Out-Null

if (Test-Path $PluginDst) { Remove-Item -Recurse -Force $PluginDst }
if (Test-Path $SkillDst)  { Remove-Item -Recurse -Force $SkillDst }

Copy-Item -Recurse -Force $RepoRoot $PluginDst
Copy-Item -Recurse -Force (Join-Path $RepoRoot "skills\cinereality") $SkillDst

Write-Host "[CineReality] Plugin installed to: $PluginDst" -ForegroundColor Green
Write-Host "[CineReality] Skill  installed to: $SkillDst" -ForegroundColor Green

if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Host "[CineReality] Syncing Python dependencies with uv..." -ForegroundColor Cyan
    Push-Location $PluginDst
    uv sync
    Pop-Location
} else {
    Write-Host "[CineReality] Install uv (https://docs.astral.sh/uv/) then run 'uv sync' in $PluginDst." -ForegroundColor Yellow
}

Write-Host "`nDone! Open a NEW Google Antigravity session and type: /cinereality a glass falling from a table and breaking" -ForegroundColor Green
