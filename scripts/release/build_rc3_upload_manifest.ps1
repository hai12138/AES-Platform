param(
    [string]$Version = "1.0.0-rc.3",
    [string]$SourceBaseline = "HEAD",
    [string]$OutFile = "dist/rc3-upload-manifest.json"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

if ($SourceBaseline -eq "HEAD") {
    $SourceBaseline = (git rev-parse HEAD).Trim()
}

$assets = [ordered]@{
    "AES-Lab-1.0.0-rc.3-win-x64-setup.exe"    = "dist/AES-Lab-1.0.0-rc.3-win-x64-setup.exe"
    "AES-Lab-1.0.0-rc.3-win-x64-portable.zip" = "dist/AES-Lab-1.0.0-rc.3-win-x64-portable.zip"
    "release-manifest.json"                   = "dist/standalone/AES-Lab-1.0.0-rc.3-win-x64/release-manifest.json"
    "compatibility-manifest.json"             = "dist/standalone/AES-Lab-1.0.0-rc.3-win-x64/compatibility-manifest.json"
    "sbom.json"                               = "dist/standalone/AES-Lab-1.0.0-rc.3-win-x64/sbom.json"
    "SHA256SUMS.txt"                          = "dist/SHA256SUMS.txt"
    "THIRD_PARTY_NOTICES.md"                  = "dist/standalone/AES-Lab-1.0.0-rc.3-win-x64/THIRD_PARTY_NOTICES.md"
    "V1.0.0-RC3-RELEASE-NOTES.md"             = "reports/releases/V1.0.0-RC3-RELEASE-NOTES.md"
    "V1.0.0-RC3-DOCUMENTATION-ACCEPTANCE.md"  = "reports/releases/V1.0.0-RC3-DOCUMENTATION-ACCEPTANCE.md"
    "V1.0.0-CLEAN-WINDOWS-GATE-WAIVER.md"     = "reports/releases/V1.0.0-CLEAN-WINDOWS-GATE-WAIVER.md"
}

$files = [ordered]@{}
foreach ($entry in $assets.GetEnumerator()) {
    $path = Join-Path $root $entry.Value
    if (-not (Test-Path $path)) { throw "asset not ready: $($entry.Value)" }
    $hash = (Get-FileHash -Algorithm SHA256 -Path $path).Hash.ToLower()
    $files[$entry.Key] = [ordered]@{
        path   = ($entry.Value -replace '\\', '/')
        sha256 = $hash
        size   = (Get-Item $path).Length
    }
}

$manifest = [ordered]@{
    release_id       = "REL-RC3"
    version          = $Version
    source_baseline  = $SourceBaseline
    channel          = "pre-release"
    signature_status = "FIXTURE_TEST_SIGNATURE"
    prerelease       = $true
    latest           = $false
    release_notes    = "reports/releases/V1.0.0-RC3-RELEASE-NOTES.md"
    files            = $files
}

$manifest | ConvertTo-Json -Depth 6 | Set-Content -Path $OutFile -Encoding utf8
Write-Output "upload manifest written: $OutFile ($($files.Count) assets)"
