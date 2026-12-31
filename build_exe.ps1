# DKmon : build complet de l'installateur Windows.
#   .\build_exe.ps1              -> base allégée + serveur + installateur
#   .\build_exe.ps1 -SkipServer  -> installateur seul (serveur déjà dans dist\dkmon-server)
param([switch]$SkipServer)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

# Lance un programme externe : sous Windows PowerShell 5.1, une simple ligne sur
# stderr (npm, PyInstaller) deviendrait une erreur fatale avec "Stop". On se fie au code de retour.
function Invoke-Step([string]$label, [scriptblock]$block) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & $block 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $previous }
    if ($LASTEXITCODE) { throw "$label a échoué (code $LASTEXITCODE)" }
}

# Temporaires et caches sur C: (D: n'a plus beaucoup de place) ;
# seul l'installateur final est écrit dans desktop\release.
$tmp = Join-Path $env:LOCALAPPDATA "dkmon-build"
New-Item -ItemType Directory -Force $tmp | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$env:npm_config_cache = Join-Path $tmp "npm-cache"
$env:ELECTRON_CACHE = Join-Path $tmp "electron-cache"
$env:ELECTRON_BUILDER_CACHE = Join-Path $tmp "electron-builder-cache"
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue

if (-not $SkipServer) {
    Write-Host "1/3 Base de départ allégée..."
    Invoke-Step "build_seed_db.py" { & "$root\.venv-build\Scripts\python.exe" "$root\scripts\build_seed_db.py" }

    Write-Host "2/3 Serveur Python (PyInstaller)..."
    Push-Location $root
    try { Invoke-Step "PyInstaller" { & "$root\.venv-build\Scripts\pyinstaller.exe" dkmon-server.spec --noconfirm } }
    finally { Pop-Location }
}

if (-not (Test-Path "$root\dist\dkmon-server\dkmon-server.exe")) {
    throw "Serveur introuvable : lance le script sans -SkipServer"
}
# Une base créée par un lancement de test du serveur ne doit pas partir dans l'installateur
Get-ChildItem "$root\dist\dkmon-server\_internal\data" -Filter "dkmon.db*" -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host "Retrait de $($_.Name) (base de test)"; Remove-Item $_.FullName }

Write-Host "Images en WebP (copie du build uniquement)..."
# Python système : il faut Pillow avec WebP (pip install pillow)
Invoke-Step "Conversion WebP" { python "$root\scripts\webp_for_build.py" "$root\dist\dkmon-server\_internal\static" }

Write-Host "3/3 Installateur (electron-builder)..."
Push-Location "$root\desktop"
try { Invoke-Step "electron-builder" { npm run dist } }
finally { Pop-Location }

$version = (Get-Content "$root\desktop\package.json" -Raw | ConvertFrom-Json).version
Write-Host "Installateur : desktop\release\DKmon-Setup-$version.exe"
