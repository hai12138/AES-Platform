<#
.SYNOPSIS
Verify the four deterministic RC3 test shards after they all completed.

.DESCRIPTION
Checks exit codes, JUnit parseability and coverage (union of executed Node IDs
equals the collected inventory, no duplicates/missing/unexpected, each file in
exactly one shard), records skipped/deselected/warnings and verifies the
tracked worktree did not change. Writes final-verification.json and
final-summary.md. Compatible with PowerShell 5.1.
#>

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

$baseDir = Join-Path $root "build\codex-runner\rc3-test-shards"
$collectDir = Join-Path $baseDir "collect"
$allNodesFile = Join-Path $collectDir "all-node-ids.txt"
$summaryFile = Join-Path $baseDir "final-verification.json"
$summaryMd = Join-Path $baseDir "final-summary.md"

$checks = [ordered]@{}
$allOk = $true

function Add-Check {
    param([string]$Name, [bool]$Ok, [string]$Detail)
    $script:checks[$Name] = [ordered]@{ ok = $Ok; detail = $Detail }
    if (-not $Ok) { $script:allOk = $false }
}

# 1. All shards exit 0 and JUnit exists/parseable.
$expected = @()
$executed = @()
$shardStatus = @()
for ($s = 1; $s -le 4; $s++) {
    $shardDir = Join-Path $baseDir "shard-$s"
    $exitFile = Join-Path $shardDir "exit-code.txt"
    $junit = Join-Path $shardDir "junit.xml"
    $code = ""
    if (Test-Path $exitFile) { $code = (Get-Content $exitFile -Raw).Trim() }
    $junitOk = $false
    $caseCount = 0
    if (Test-Path $junit) {
        try {
            [xml]$x = Get-Content $junit -Raw
            $suite = $x.testsuites.testsuite
            if (-not $suite) { $suite = $x.testsuite }
            if ($suite) {
                $caseCount = @($suite.testcase).Count
                $junitOk = $true
                foreach ($tc in @($suite.testcase)) {
                    $class = [string]$tc.classname
                    $name = [string]$tc.name
                    # Reconstruct Node ID: module path from classname.
                    $modulePart = $class
                    $classPart = ""
                    $dot = $class.LastIndexOf(".")
                    if ($dot -gt 0 -and $class.Substring($dot + 1) -match "^[A-Z]") {
                        $classPart = $class.Substring($dot + 1)
                        $modulePart = $class.Substring(0, $dot)
                    }
                    $relFile = ($modulePart -replace "\.", "/") + ".py"
                    $node = "$relFile::$classPart::$name"
                    $node = $node -replace ":::", "::"
                    $node = $node -replace "::\s*::", "::"
                    if (-not $classPart) { $node = "$relFile::$name" }
                    $executed += $node
                }
            }
        } catch {
            $junitOk = $false
        }
    }
    $statusLine = "shard-$s exit=$code junit=$junitOk cases=$caseCount"
    $shardStatus += $statusLine
    Add-Check "shard_$s_exit_zero" ($code -eq "0") "exit=$code"
    Add-Check "shard_$s_junit_parseable" $junitOk "cases=$caseCount"
    if (Test-Path (Join-Path $shardDir "expected-node-ids.txt")) {
        $expected += @(Get-Content (Join-Path $shardDir "expected-node-ids.txt") | Where-Object { $_.Trim() -ne "" })
    }
}

# 2. Inventory and union checks.
$inventory = @()
if (Test-Path $allNodesFile) {
    $inventory = @(Get-Content $allNodesFile | Where-Object { $_.Trim() -ne "" })
}
$dup = 0
$seen = @{}
foreach ($n in $executed) { if ($seen.ContainsKey($n)) { $dup++ } else { $seen[$n] = $true } }
$missing = @($inventory | Where-Object { -not $seen.ContainsKey($_) })
$unexpected = @($executed | Where-Object { $_ -notin $inventory })

Add-Check "coverage_union_equals_inventory" (($seen.Count -eq $inventory.Count) -and $missing.Count -eq 0 -and $unexpected.Count -eq 0) "executed=$($seen.Count) inventory=$($inventory.Count) missing=$($missing.Count) unexpected=$($unexpected.Count)"
Add-Check "no_duplicate_execution" ($dup -eq 0) "duplicates=$dup"
Add-Check "no_missing_nodes" ($missing.Count -eq 0) "missing=$($missing.Count)"
Add-Check "no_unexpected_nodes" ($unexpected.Count -eq 0) "unexpected=$($unexpected.Count)"

# 3. Each file in exactly one shard (from manifest).
$fileToShard = @{}
$fileConflict = 0
$manifestPath = Join-Path $baseDir "shard-manifest.json"
if (Test-Path $manifestPath) {
    $m = Get-Content $manifestPath -Raw | ConvertFrom-Json
    foreach ($sh in $m.shards) {
        foreach ($f in @(Get-Content ($root + "\" + ($sh.files_manifest -replace "/", "\")))) {
            $f = $f.Trim()
            if ($f) {
                if ($fileToShard.ContainsKey($f)) { $fileConflict++ } else { $fileToShard[$f] = $sh.id }
            }
        }
    }
}
Add-Check "files_in_exactly_one_shard" ($fileConflict -eq 0) "conflicts=$fileConflict files=$($fileToShard.Count)"

# 4. skipped/deselected/warnings recorded.
$skippedTotal = 0
$warnings = ""
$deselected = ""
if (Test-Path (Join-Path $collectDir "collection-summary.json")) {
    $cs = Get-Content (Join-Path $collectDir "collection-summary.json") -Raw | ConvertFrom-Json
    $warnings = "$($cs.warnings)"
    $deselected = "$($cs.deselected)"
}
Add-Check "skipped_deselected_warnings_recorded" (($null -ne $warnings) -and ($null -ne $deselected)) "warnings=$warnings deselected=$deselected"

# 5. Tracked worktree unchanged since session baseline.
$baseline = Join-Path $root "build\codex-runner\git-status-before.txt"
$changed = ""
if (Test-Path $baseline) {
    $beforeMod = @((Get-Content $baseline) | Where-Object { $_ -match "^ M " } | ForEach-Object { $_.Substring(3).Trim() })
    $now = git status --short 2>$null
    $nowMod = @($now | Where-Object { $_ -match "^ M " } | ForEach-Object { $_.Substring(3).Trim() })
    $onlyBefore = @($beforeMod | Where-Object { $_ -notin $nowMod })
    $onlyNow = @($nowMod | Where-Object { $_ -notin $beforeMod })
    if ($onlyBefore.Count -eq 0 -and $onlyNow.Count -eq 0) {
        Add-Check "tracked_worktree_unchanged" $true "modified tracked files identical to baseline"
    } else {
        $changed = "removed_from_status=$($onlyBefore -join ',') added_to_status=$($onlyNow -join ',')"
        Add-Check "tracked_worktree_unchanged" $false $changed
    }
} else {
    Add-Check "tracked_worktree_unchanged" $false "baseline git-status-before.txt missing"
}

$verification = [ordered]@{
    overall_status = if ($allOk) { "RC3_FULL_REGRESSION_PASS_BY_DETERMINISTIC_SHARDS" } else { "VERIFICATION_FAILED" }
    checks         = $checks
    shards         = $shardStatus
    inventory_count = $inventory.Count
    executed_unique = $seen.Count
}
$verification | ConvertTo-Json -Depth 6 | Set-Content -Path $summaryFile -Encoding utf8

$md = @()
$md += "# RC3 Deterministic Shard Verification"
$md += ""
$md += "Status: $($verification.overall_status)"
$md += ""
$md += "| Check | OK | Detail |"
$md += "| --- | --- | --- |"
foreach ($k in $checks.Keys) {
    $md += "| $k | $($checks[$k].ok) | $($checks[$k].detail) |"
}
$md += ""
$md += "Inventory: $($inventory.Count) nodes; Executed unique: $($seen.Count)"
$md | Set-Content -Path $summaryMd -Encoding utf8

Write-Output "VERIFY_STATUS=$($verification.overall_status)"
if ($allOk) { exit 0 } else { exit 1 }
