<#
.SYNOPSIS
Build four deterministic, file-whole, count-balanced pytest shards.

.DESCRIPTION
Reads build/codex-runner/rc3-test-shards/collect/all-node-ids.txt and splits
the tests into four shards grouped by test file (a file is never split), in
first-appearance order, balanced by Node ID count. Writes shard file/node
manifests and shard-manifest.json. Compatible with PowerShell 5.1.
#>

param(
    [string]$BaseDir = "",
    [string]$CollectDir = ""
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

if ($BaseDir) {
    $baseDir = Join-Path $root $BaseDir
} else {
    $baseDir = Join-Path $root "build\codex-runner\rc3-test-shards"
}
if ($CollectDir) {
    $collectDir = Join-Path $root $CollectDir
} else {
    $collectDir = Join-Path $baseDir "collect-r2"
}
$nodeIdsFile = Join-Path $collectDir "all-node-ids.txt"

if (-not (Test-Path $nodeIdsFile)) { throw "inventory missing: $nodeIdsFile" }
$allNodes = @(Get-Content $nodeIdsFile | Where-Object { $_.Trim() -ne "" })

# Group by test file, preserving first-appearance order.
$fileOrder = @()
$fileNodes = @{}
foreach ($n in $allNodes) {
    $file = (($n -split "::")[0] -replace "\\", "/")
    if (-not $fileNodes.ContainsKey($file)) {
        $fileNodes[$file] = @()
        $fileOrder += $file
    }
    $fileNodes[$file] += $n
}

# Greedy balance: assign each file to the shard with the fewest nodes.
$shardFiles = @(@(), @(), @(), @())
$shardNodeCount = @(0, 0, 0, 0)
foreach ($file in $fileOrder) {
    $best = 0
    for ($i = 1; $i -lt 4; $i++) {
        if ($shardNodeCount[$i] -lt $shardNodeCount[$best]) { $best = $i }
    }
    $shardFiles[$best] += $file
    $shardNodeCount[$best] += $fileNodes[$file].Count
}

$manifestShards = @()
$union = @{}
$duplicates = 0
$missing = 0
$unexpected = 0

for ($s = 1; $s -le 4; $s++) {
    $idx = $s - 1
    $shardDir = Join-Path $baseDir "shard-$s"
    New-Item -ItemType Directory -Force -Path $shardDir | Out-Null
    $filesManifest = Join-Path $shardDir "files.txt"
    $nodesManifest = Join-Path $shardDir "expected-node-ids.txt"
    $dashFiles = Join-Path $baseDir "shard-$s-files.txt"
    $dashNodes = Join-Path $baseDir "shard-$s-node-ids.txt"
    $shardFiles[$idx] | Set-Content -Path $filesManifest -Encoding utf8
    $shardFiles[$idx] | Set-Content -Path $dashFiles -Encoding utf8

    $shardNodes = @()
    foreach ($file in $shardFiles[$idx]) {
        foreach ($n in $fileNodes[$file]) {
            $shardNodes += $n
            if ($union.ContainsKey($n)) { $duplicates++ } else { $union[$n] = $true }
        }
    }
    $shardNodes | Set-Content -Path $nodesManifest -Encoding utf8
    $shardNodes | Set-Content -Path $dashNodes -Encoding utf8

    $manifestShards += [ordered]@{
        id                  = $s
        test_file_count     = $shardFiles[$idx].Count
        expected_node_count = $shardNodes.Count
        files_manifest      = ($filesManifest -replace "\\", "/")
        node_manifest       = ($nodesManifest -replace "\\", "/")
        node_ids_sha256     = (Get-FileHash -Algorithm SHA256 -Path $nodesManifest).Hash.ToLower()
        files_sha256        = (Get-FileHash -Algorithm SHA256 -Path $filesManifest).Hash.ToLower()
    }
}

foreach ($n in $allNodes) {
    if (-not $union.ContainsKey($n)) { $missing++ }
}
$unexpected = $union.Count - $allNodes.Count

$manifest = [ordered]@{
    collection_count      = $allNodes.Count
    shard_count           = 4
    shards                = $manifestShards
    duplicate_node_count  = $duplicates
    missing_node_count    = $missing
    unexpected_node_count = $unexpected
}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -Path (Join-Path $baseDir "shard-manifest.json") -Encoding utf8

$ok = ($duplicates -eq 0) -and ($missing -eq 0) -and ($unexpected -eq 0) -and ($union.Count -eq $allNodes.Count)
Write-Output "SHARD_PREPARE status=$([bool]$ok) nodes=$($allNodes.Count) union=$($union.Count) duplicates=$duplicates missing=$missing unexpected=$unexpected"
foreach ($s in 1..4) {
    Write-Output "  shard-$s files=$($shardFiles[$s-1].Count) nodes=$($shardNodeCount[$s-1])"
}
if (-not $ok) { exit 1 }
exit 0
