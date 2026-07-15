<#
.SYNOPSIS
Batch upload "货币崛起" videos to YouTube.
#>
param(
    [Parameter(Mandatory=$true, Position=0)]
    [string]$Episodes,
    [ValidateSet("public","unlisted","private")]
    [string]$Privacy = "unlisted",
    [string]$PlaylistID = "",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $MyInvocation.MyCommand.Path -Parent
$Uploader = "G:\tools\youtubeuploader\youtubeuploader.exe"
$Secrets = "G:\tools\youtubeuploader\client_secrets.json"

function Parse-Nums($s) {
    $nums = @()
    foreach ($p in $s -split ',') {
        if ($p -match '^(\d+)-(\d+)$') {
            $nums += [int]$matches[1]..[int]$matches[2]
        } elseif ($p -match '^\d+$') {
            $nums += [int]$p
        }
    }
    return $nums | Sort-Object -Unique
}

function Find-EpDir($n) {
    $pat = "ep{0:d2}-*" -f $n
    $dirs = Get-ChildItem "$Root\episodes" -Recurse -Directory | Where-Object { $_.Name -like $pat }
    if ($dirs.Count -eq 1) { return $dirs[0].FullName }
    return $null
}

function Find-Outro($d) {
    $od = "$d\output"
    $files = Get-ChildItem $od -File -Filter "*with-outro*" -ErrorAction SilentlyContinue
    if ($files) { return $files[0].FullName }
    $epn = [regex]::Match((Split-Path $d -Leaf), 'ep(\d+)').Groups[1].Value
    $f = "$od\EP{0}.zh-with-outro.mp4" -f $epn
    if (Test-Path $f) { return $f }
    return $null
}

function Find-SRT($d) {
    $cands = @(
        "$d\narration-zh.srt",
        "$d\media\audio\narration-zh.srt",
        "$d\subtitles\narration-zh.srt",
        "$d\audio\narration-zh.srt"
    )
    foreach ($c in $cands) { if (Test-Path $c) { return $c } }
    return $null
}

function Find-Cover($d) {
    $od = "$d\output"
    $epn = [regex]::Match((Split-Path $d -Leaf), 'ep(\d+)').Groups[1].Value
    $cands = @(
        "$od\cover_ep{0}.png" -f $epn,
        "$od\ep{0:d2}_cover.png" -f [int]$epn,
        "$od\cover_ep{0}.jpg" -f $epn,
        "$od\cover_ep{0}.webp" -f $epn
    )
    foreach ($c in $cands) { if (Test-Path $c) { return $c } }
    return $null
}

function Get-Meta($n) {
    $mf = "$Root\episodes\upload-meta.md"
    if (-not (Test-Path $mf)) { return $null }
    $c = Get-Content $mf -Raw -Encoding UTF8
    $pat = "## EP{0:d2} - .+?\n(.*?)(?=\n## EP|\n---|\Z)" -f $n
    $m = [regex]::Match($c, $pat, [System.Text.RegularExpressions.RegexOptions]::Singleline)
    if (-not $m.Success) { return $null }
    $b = $m.Groups[1].Value
    $meta = @{}
    if ($b -match '\*\*title:\*\*\s*`(.+?)`') { $meta.title = $matches[1].Trim() }
    if ($b -match '\*\*tags:\*\*\s*(.+)') { $meta.tags = $matches[1].Trim() }
    if ($b -match '\*\*desc:\*\*\s*\n([\s\S]+?)(?=\n\*\*)') { $meta.desc = $matches[1].Trim() }
    return $meta
}

$epNums = Parse-Nums $Episodes
if (-not $epNums) { throw "Invalid episode number" }

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Batch Upload - {0} episodes" -f $epNums.Count -ForegroundColor Yellow
if ($DryRun) { Write-Host "  *** DRY RUN ***" -ForegroundColor Magenta }
Write-Host "============================================" -ForegroundColor Cyan

$results = @()
$done = 0

foreach ($n in $epNums) {
    $done++
    $lab = "EP{0:d2}" -f $n
    Write-Host "[{0}/{1}] {2} ..." -f $done, $epNums.Count, $lab -ForegroundColor White

    $d = Find-EpDir $n
    if (-not $d) { $results += "$lab : NO DIR"; Write-Host "  FAIL: directory not found" -ForegroundColor Red; continue }

    $video = Find-Outro $d
    $srt = Find-SRT $d
    $cover = Find-Cover $d
    $meta = Get-Meta $n

    $errs = @()
    if (-not $video) { $errs += "no-outro-video" }
    if (-not $srt) { $errs += "no-srt" }
    if (-not $meta) { $errs += "no-meta" }
    if (-not $meta.title) { $errs += "no-title" }

    if ($errs) {
        $results += "$lab : SKIP ($($errs -join '/'))"
        Write-Host "  SKIP: $($errs -join ', ')" -ForegroundColor Yellow
        continue
    }

    Write-Host "  video: $(Split-Path $video -Leaf)" -ForegroundColor Gray
    Write-Host "  srt:   $(Split-Path $srt -Leaf)" -ForegroundColor Gray
    if ($cover) { Write-Host "  cover: $(Split-Path $cover -Leaf)" -ForegroundColor Gray }

    $uploadArgs = @(
        "-filename", $video,
        "-title", $meta.title,
        "-description", $meta.desc,
        "-tags", $meta.tags,
        "-caption", $srt,
        "-language", "zh",
        "-privacy", $Privacy,
        "-secrets", $Secrets,
        "-quiet"
    )
    if ($PlaylistID) { $uploadArgs += "-playlistID", $PlaylistID }
    if ($cover) { $uploadArgs += "-thumbnail", $cover }

    if ($DryRun) {
        Write-Host "  [DRY RUN]" -ForegroundColor Yellow
        $results += "$lab : DRY RUN"
    } else {
        try {
            $out = & $Uploader @uploadArgs 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  OK" -ForegroundColor Green
                $results += "$lab : OK"
            } else {
                Write-Host "  FAIL: $out" -ForegroundColor Red
                $results += "$lab : FAIL"
            }
        } catch {
            Write-Host "  ERROR: $_" -ForegroundColor Red
            $results += "$lab : ERROR"
        }
    }
}

Write-Host ""
Write-Host "==== Summary ====" -ForegroundColor Cyan
$results | ForEach-Object { Write-Host "  $_" }
