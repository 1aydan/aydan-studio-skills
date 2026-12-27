# Windows PowerShell. Run against a clean white, front/profile/back PNG.
[CmdletBinding()]
param(
    [Parameter(Mandatory,Position=0)][string]$Source,
    [Parameter(Mandatory,Position=1)][string]$Destination,
    [Parameter(Mandatory)][ValidateSet('Left','Right')][string]$Profile,
    [ValidateRange(8,100)][int]$Threshold=34,
    [ValidateRange(0,8)][double]$MaxHeightSpread=3
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Drawing
if (-not ('Turnaround.Panels' -as [type])) {
    Add-Type -Path (Join-Path $PSScriptRoot 'Panels.cs')
}
$inputPath=(Resolve-Path -LiteralPath $Source).ProviderPath
$out=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if (Test-Path -LiteralPath $out) { throw "Choose a fresh export folder. Already exists at $out" }
$sourceImage=[Drawing.Bitmap]::new($inputPath)
$sheet=$null
$sheetGraphics=$null
$temp=$null
try {
    if ($sourceImage.RawFormat.Guid -ne [Drawing.Imaging.ImageFormat]::Png.Guid) { throw 'Expected PNG.' }
    $w=$sourceImage.Width
    $h=$sourceImage.Height
    $data=$sourceImage.LockBits([Drawing.Rectangle]::new(0,0,$w,$h),
        [Drawing.Imaging.ImageLockMode]::ReadOnly,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
    try {
        if ($data.Stride -le 0) { throw 'Unexpected pixel stride.' }
        $pixels=[byte[]]::new($data.Stride*$h)
        [Runtime.InteropServices.Marshal]::Copy($data.Scan0,$pixels,0,$pixels.Length)
        $boxes=[Turnaround.Panels]::Find($pixels,$w,$h,$data.Stride,$Threshold)
    } finally { $sourceImage.UnlockBits($data) }
    $heights=$boxes | ForEach-Object { $_[3] } | Measure-Object -Minimum -Maximum
    $tall=[int]$heights.Maximum
    $spread=100*($tall-$heights.Minimum)/$tall
    if ($spread -gt $MaxHeightSpread) {
        throw ('Height mismatch {0:N2}%. Review pose and master.' -f $spread)
    }
    $wide=[int](($boxes | ForEach-Object { $_[2] } | Measure-Object -Maximum).Maximum)
    $pad=[int][math]::Ceiling($tall*0.055)
    $cw=[int]([math]::Ceiling(($wide+2*$pad)/8)*8)
    $ch=[int]([math]::Ceiling(($tall+2*$pad)/8)*8)
    $baseline=$ch-$pad
    $bleed=[int]([math]::Min(8,[math]::Floor([math]::Min($w,$h)/240)))
    $temp=Join-Path ([IO.Path]::GetDirectoryName($out)) ('.pack-'+[guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($temp)
    $sheet=[Drawing.Bitmap]::new(3*$cw,$ch)
    $sheetGraphics=[Drawing.Graphics]::FromImage($sheet)
    $sheetGraphics.Clear([Drawing.Color]::White)
    $files=@('front.png','side.png','back.png')
    $views=@('front',$Profile.ToLowerInvariant(),'back')
    $panels=@()
    for ($i=0; $i -lt 3; $i++) {
        $l,$t,$bw,$bh=$boxes[$i]
        $x=[int][math]::Floor(($cw-$bw)/2)
        $y=$baseline-$bh
        $sx=[math]::Max(0,$l-$bleed)
        $sy=[math]::Max(0,$t-$bleed)
        $sw=[math]::Min($w,$l+$bw+$bleed)-$sx
        $sh=[math]::Min($h,$t+$bh+$bleed)-$sy
        $rect=[Drawing.Rectangle]::new($sx,$sy,$sw,$sh)
        $tile=$sourceImage.Clone($rect,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
        $page=[Drawing.Bitmap]::new($cw,$ch)
        $g=[Drawing.Graphics]::FromImage($page)
        try {
            $g.Clear([Drawing.Color]::White)
            $g.DrawImageUnscaled($tile,($x-$l+$sx),($y-$t+$sy))
            $page.Save((Join-Path $temp $files[$i]),[Drawing.Imaging.ImageFormat]::Png)
            $sheetGraphics.DrawImageUnscaled($page,($cw*$i),0)
            $panels+=[ordered]@{file=$files[$i];view=$views[$i];source_bounds_xywh=@($l,$t,$bw,$bh);
                source_crop_xywh=@($sx,$sy,$sw,$sh);output_bounds_xywh=@($x,$y,$bw,$bh)}
        } finally { $g.Dispose(); $page.Dispose(); $tile.Dispose() }
    }
    $sheet.Save((Join-Path $temp 'combined.png'),[Drawing.Imaging.ImageFormat]::Png)
    $manifest=[ordered]@{
        source_file=[IO.Path]::GetFileName($inputPath);source_sha256=(Get-FileHash -LiteralPath $inputPath -Algorithm SHA256).Hash
        source_px=@($w,$h);view_px=@($cw,$ch);combined_px=@((3*$cw),$ch)
        background='white';resampled=$false;sole_row_px=($baseline-1);height_spread_percent=[math]::Round($spread,3)
        detection_threshold=$Threshold;profile_facing=('image '+$views[1]);views=$panels
    }
    [IO.File]::WriteAllText((Join-Path $temp 'views.json'),($manifest | ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
    [IO.Directory]::Move($temp,$out)
    Write-Output ("Wrote {0} x {1} views, height spread {2:N2}% in {3}" -f $cw,$ch,$spread,$out)
} finally {
    if ($sheetGraphics) { $sheetGraphics.Dispose() }
    if ($sheet) { $sheet.Dispose() }
    $sourceImage.Dispose()
    if ($temp -and [IO.Directory]::Exists($temp)) { Write-Warning "Incomplete staging files in $temp" }
}
