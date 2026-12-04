param([Parameter(Mandatory)][string]$Out, [int]$Width = 1456)
# Capture the HOI4 window via cap.ps1, crop the 2560x1440 game frame, save full PNG to $Out and a scaled copy next to it (*_s.png).
& (Join-Path $PSScriptRoot 'cap.ps1') -Out $Out | Out-Null
Add-Type -AssemblyName System.Drawing
$b = [Drawing.Bitmap]::FromFile($Out)
$w = [Math]::Min(2560, $b.Width); $h = [Math]::Min(1440, $b.Height)
$c = $b.Clone((New-Object Drawing.Rectangle 0, 0, $w, $h), $b.PixelFormat); $b.Dispose()
$c.Save($Out, [Drawing.Imaging.ImageFormat]::Png)
$sh = [int]($h * $Width / $w)
$s = New-Object Drawing.Bitmap $c, $Width, $sh
$small = [IO.Path]::ChangeExtension($Out, $null).TrimEnd('.') + '_s.png'
$s.Save($small, [Drawing.Imaging.ImageFormat]::Png)
$c.Dispose(); $s.Dispose()
$small
