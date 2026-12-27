# Windows PowerShell or PowerShell on Windows. One row per planned PNG.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Manifest,
    [Parameter(Mandatory)][string]$Board,
    [ValidateRange(1,12)][int]$Columns = 5
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$csv = (Resolve-Path -LiteralPath $Manifest).ProviderPath
$base = [IO.Path]::GetDirectoryName($csv)
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Board)
if ([IO.Path]::GetExtension($out) -ne '.png') { throw 'The combined board needs a .png filename.' }
if (Test-Path -LiteralPath $out) { throw "Use a fresh board path. Already exists at $out" }
$rows = @(Import-Csv -LiteralPath $csv -Encoding UTF8)
if (!$rows.Count) { throw 'No planned states in the CSV.' }
$fields = $rows[0].PSObject.Properties.Name
$ids = @{}
$files = @{}
$states = @{}
foreach ($row in $rows) {
    foreach ($key in 'id','png','family','state') {
        if ($key -notin $fields -or [string]::IsNullOrWhiteSpace($row.$key)) { throw "Missing CSV value for $key" }
    }
    $id = $row.id.Trim()
    $row.family = $row.family.Trim()
    $row.state = $row.state.Trim()
    $pair = $row.family + [char]0 + $row.state
    if ($ids.ContainsKey($id) -or $states.ContainsKey($pair)) { throw "Duplicate ID or state at $id" }
    $file = (Resolve-Path -LiteralPath (Join-Path $base $row.png)).ProviderPath
    if ([IO.Path]::GetExtension($file) -ne '.png') { throw "Expected a PNG for $id" }
    if ($files.ContainsKey($file)) { throw "Two states share a file at $file" }
    $states[$pair] = $files[$file] = $true
    $ids[$id] = $file
}

# Only percentage families require both endpoints. An empty inventory can be a single state.
$groups = @($rows | Group-Object -Property family)
$tiles = 0
foreach ($group in $groups) {
    $tiles += [int][math]::Ceiling($group.Count / $Columns)
    if ('percent' -in $fields -and @($group.Group | Where-Object { $_.percent -ne '' }).Count) {
        foreach ($endpoint in 'empty','full') {
            $wanted = if ($endpoint -eq 'empty') { 0 } else { 100 }
            $match = @($group.Group | Where-Object { $_.state -eq $endpoint -and $_.percent -ne '' -and [double]$_.percent -eq $wanted })
            if ($match.Count -ne 1) { throw "Missing $endpoint endpoint for $($group.Name)" }
        }
    }
}

function Test-VisiblePixel([Drawing.Bitmap]$Image) {
    # Check a sparse grid first so that large transparent margins are inexpensive.
    foreach ($step in 13,1) {
        for ($y=0; $y -lt $Image.Height; $y+=$step) {
            for ($x=0; $x -lt $Image.Width; $x+=$step) {
                if ($Image.GetPixel($x,$y).A -gt 0) { return $true }
            }
        }
    }
    return $false
}
function Write-BoardLabel($Text,$Font,$Brush,$X,$Y,$Width) {
    $size = $graphics.MeasureString($Text,$Font)
    $scale = [math]::Min(1.0,$Width / $size.Width)
    $saved = $graphics.Save()
    try {
        $graphics.TranslateTransform($X,$Y)
        $graphics.ScaleTransform($scale,$scale)
        $graphics.DrawString($Text,$Font,$Brush,[single]0,[single]0)
    } finally { $graphics.Restore($saved) }
}

$cell = 400
$line = 186
$width = 64 + $Columns*$cell
$height = 146 + 67*$groups.Count + $line*$tiles
$sheet = [Drawing.Bitmap]::new($width,$height)
$graphics = [Drawing.Graphics]::FromImage($sheet)
$title = [Drawing.Font]::new('Segoe UI',36,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
$heading = [Drawing.Font]::new('Segoe UI',26,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
$label = [Drawing.Font]::new('Segoe UI',20,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
$accent = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255,196,57))
$tile = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(42,47,54))
$temp = Join-Path ([IO.Path]::GetDirectoryName($out)) ('.board-' + [guid]::NewGuid().ToString('N') + '.png')
$placed = 0
try {
    $graphics.Clear([Drawing.Color]::FromArgb(20,23,28))
    $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    Write-BoardLabel 'UI TOOLKIT    /    STATE INDEX' $title ([Drawing.Brushes]::White) 32 22 ($width-64)
    Write-BoardLabel ("{0} COMPONENT GROUPS     /     {1} PNG FILES" -f $groups.Count,$rows.Count) $label $accent 34 78 ($width-68)
    $top = 118
    foreach ($group in $groups) {
        Write-BoardLabel $group.Name $heading $accent 32 ($top+12) ($width-64)
        $top += 67
        $column = 0
        $rangeSize = $null
        foreach ($row in $group.Group) {
            $image = [Drawing.Bitmap]::new($ids[$row.id.Trim()])
            try {
                $w = $image.Width
                $h = $image.Height
                if ($image.RawFormat.Guid -ne [Drawing.Imaging.ImageFormat]::Png.Guid -or
                    ![Drawing.Image]::IsAlphaPixelFormat($image.PixelFormat) -or !(Test-VisiblePixel $image)) {
                    throw "Expected visible PNG artwork with an alpha channel at $($row.png)"
                }
                if (('width' -in $fields -and $row.width -and [int]$row.width -ne $w) -or
                    ('height' -in $fields -and $row.height -and [int]$row.height -ne $h)) {
                    throw "Unexpected pixel size at $($row.png)"
                }
                if ('percent' -in $fields -and $row.percent -ne '') {
                    if ($rangeSize -and $rangeSize -ne "$w x $h") { throw "Mismatched range size at $($row.png)" }
                    $rangeSize = "$w x $h"
                }
                $left = 32 + $column*$cell
                $graphics.FillRectangle($tile,$left,$top,($cell-10),($line-10))
                $scale = [math]::Min(1.0,[math]::Min(($cell-36)/$w,116.0/$h))
                $dw = [math]::Max(1,[int]($w*$scale))
                $dh = [math]::Max(1,[int]($h*$scale))
                $rect = [Drawing.Rectangle]::new(($left+($cell-10-$dw)/2),($top+(136-$dh)/2),$dw,$dh)
                $graphics.DrawImage($image,$rect)
                Write-BoardLabel $row.state $label ([Drawing.Brushes]::White) ($left+12) ($top+137) ($cell-38)
                $placed++
            } finally { $image.Dispose() }
            $column++
            if ($column -eq $Columns) { $top += $line; $column = 0 }
        }
        if ($column) { $top += $line }
    }
    if ($placed -ne $rows.Count) { throw 'Incomplete board.' }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($out))
    $sheet.Save($temp,[Drawing.Imaging.ImageFormat]::Png)
    [IO.File]::Move($temp,$out)
    Write-Output "Placed $placed individual PNGs on $width x $height board at $out"
} finally {
    foreach ($item in $tile,$accent,$label,$heading,$title,$graphics,$sheet) { $item.Dispose() }
    if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
}
