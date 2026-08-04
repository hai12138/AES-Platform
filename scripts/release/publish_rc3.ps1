param(
    [string]$Version = "1.0.0-rc.3",
    [string]$Repo = "hai12138/AES-Platform",
    [string]$UploadManifest = "dist/rc3-upload-manifest.json",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

# ---------------------------------------------------------------------------
# 1. Resolve the GitHub credential from the system credential manager without
#    printing it.
# ---------------------------------------------------------------------------
$credentialInput = "protocol=https`nhost=github.com`n"
$credentialOutput = $credentialInput | git credential fill 2>$null
$token = ($credentialOutput -split "`n" | Where-Object { $_ -like "password=*" }) -replace "^password=", ""
if (-not $token) {
    throw "GitHub credential not found in the system credential manager"
}

$headers = @{
    Authorization = "Bearer $token"
    Accept        = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
}
$token = $null  # drop the token from the variable as soon as possible

$api = "https://api.github.com/repos/$Repo"

# ---------------------------------------------------------------------------
# 2. Load the upload manifest (assets + hashes + sizes).
# ---------------------------------------------------------------------------
if (-not (Test-Path $UploadManifest)) { throw "upload manifest not found: $UploadManifest" }
$manifest = Get-Content $UploadManifest -Raw | ConvertFrom-Json
$tag = "v$($manifest.version)"

if ($DryRun) {
    Write-Output "DRY-RUN: would create release tag=$tag prerelease=true latest=false"
    $manifest.files.PSObject.Properties | ForEach-Object {
        Write-Output "DRY-RUN: asset $($_.Name) sha256=$($_.Value.sha256) size=$($_.Value.size)"
    }
    return
}

# ---------------------------------------------------------------------------
# 3. Create the GitHub Pre-release.
# ---------------------------------------------------------------------------
$releaseNotes = Get-Content $manifest.release_notes -Raw -ErrorAction Stop
$releaseBody = @{
    tag_name         = $tag
    name             = "AES Lab $($manifest.version)"
    body             = $releaseNotes
    draft            = $false
    prerelease       = $true
    make_latest      = "false"
    target_commitish = $manifest.source_baseline
} | ConvertTo-Json -Depth 4

$release = Invoke-RestMethod -Method Post -Uri "$api/releases" -Headers $headers -Body $releaseBody -ContentType "application/json"
Write-Output "release created: $($release.html_url) id=$($release.id) prerelease=$($release.prerelease) latest=$($release.make_latest)"

# ---------------------------------------------------------------------------
# 4. Upload assets.
# ---------------------------------------------------------------------------
$uploadBase = $release.upload_url -replace "\{.*\}", ""
foreach ($asset in $manifest.files.PSObject.Properties) {
    $name = $asset.Name
    $path = Join-Path $root $asset.Value.path
    if (-not (Test-Path $path)) { throw "asset missing: $path" }
    $hash = (Get-FileHash -Algorithm SHA256 -Path $path).Hash.ToLower()
    if ($hash -ne $asset.Value.sha256) { throw "asset hash mismatch: $name" }
    $uri = "$uploadBase`?name=$([uri]::EscapeDataString($name))"
    Invoke-RestMethod -Method Post -Uri $uri -Headers $headers -InFile $path -ContentType "application/octet-stream" | Out-Null
    Write-Output "uploaded: $name"
}

# ---------------------------------------------------------------------------
# 5. Verify the release and assets.
# ---------------------------------------------------------------------------
$created = Invoke-RestMethod -Method Get -Uri "$api/releases/tags/$tag" -Headers $headers
$assetNames = @($created.assets | ForEach-Object { $_.name })
foreach ($asset in $manifest.files.PSObject.Properties) {
    if ($asset.Name -notin $assetNames) { throw "asset missing after publish: $($asset.Name)" }
}
Write-Output "verified: $($assetNames.Count) assets on $($created.html_url)"
Write-Output "PUBLISH_OK"
