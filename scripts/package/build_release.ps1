param(
    [string]$Commit = "HEAD",
    [switch]$SkipWeb,
    [switch]$SkipInstaller,
    [switch]$RuntimeVerified,
    [string]$Version = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root
$env:UV_CACHE_DIR = Join-Path $env:TEMP "aes-uv-cache"

if (-not $Version) {
    $versionLine = Select-String -Path "packages/aes-api/src/aes_api/version.py" -Pattern '^PRODUCT_VERSION\s*=\s*"([^"]+)"' | Select-Object -First 1
    if (-not $versionLine) { throw "cannot resolve PRODUCT_VERSION" }
    $Version = $versionLine.Matches[0].Groups[1].Value
}
$version = $Version
$env:AES_PACKAGE_VERSION = $version
$bundleDir = "dist/standalone/AES-Lab-$version-win-x64"
$setupName = "AES-Lab-$version-win-x64-setup.exe"
$portableName = "AES-Lab-$version-win-x64-portable.zip"

Write-Output "== [1/6] web assets =="
if (-not $SkipWeb) {
    Push-Location web
    node node_modules/typescript/bin/tsc --noEmit
    if ($LASTEXITCODE -ne 0) { throw "tsc failed" }
    node node_modules/vite/bin/vite.js build
    if ($LASTEXITCODE -ne 0) { throw "vite build failed" }
    Pop-Location
} else {
    Write-Output "skipped (web/dist exists)"
}

Write-Output "== [2/6] PyInstaller standalone build =="
uv run pyinstaller --noconfirm --clean --distpath dist/standalone --workpath build/pyinstaller scripts/package/aes-lab.spec 2>&1 | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed" }

Write-Output "== [3/6] release manifests =="
$manifestArgs = @("$bundleDir", "--commit", $Commit)
if ($RuntimeVerified) { $manifestArgs += "--runtime-verified" }
uv run python scripts/package/emit_standalone_manifest.py @manifestArgs
if ($LASTEXITCODE -ne 0) { throw "manifest emission failed" }

Write-Output "== [4/6] portable zip =="
Set-Content -Path (Join-Path $bundleDir "PORTABLE") -Value $version -Encoding ascii
if (Test-Path "dist/$portableName") { Remove-Item -LiteralPath "dist/$portableName" -Force }
Compress-Archive -Path (Join-Path $bundleDir "*") -DestinationPath "dist/$portableName" -CompressionLevel Optimal
Remove-Item -LiteralPath (Join-Path $bundleDir "PORTABLE") -Force

Write-Output "== [5/6] installer =="
if (-not $SkipInstaller) {
    $sourceDir = "..\dist\standalone\AES-Lab-$version-win-x64"
    & ".tools/innosetup/ISCC.exe" "/DAppVersion=$version" "/DSourceDir=$sourceDir" "/DOutputBaseFilename=AES-Lab-$version-win-x64-setup" "installer/aes-lab-1.0.0.iss" 2>&1 | Select-Object -Last 3
    if ($LASTEXITCODE -ne 0) { throw "ISCC failed" }
} else {
    Write-Output "skipped"
}

Write-Output "== [6/6] artifact checksums =="
$sums = @()
foreach ($artifact in @("dist/$setupName", "dist/$portableName")) {
    if (Test-Path $artifact) {
        $hash = (Get-FileHash -Algorithm SHA256 -Path $artifact).Hash.ToLower()
        $sums += "$hash  $artifact"
    }
}
$sums | Set-Content -Path "dist/SHA256SUMS.txt" -Encoding ascii
$sums
Write-Output "build complete"
