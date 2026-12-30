Add-Type -AssemblyName System.Drawing
$bmp = [System.Drawing.Bitmap]::new(1600,900)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
function ColorValue($hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }
function DrawText($text,$x,$y,$size,$color,$bold=$false) {
    $style = [System.Drawing.FontStyle]::Regular
    if ($bold) { $style = [System.Drawing.FontStyle]::Bold }
    $font = [System.Drawing.Font]::new("Segoe UI",$size,$style,[System.Drawing.GraphicsUnit]::Pixel)
    $brush = [System.Drawing.SolidBrush]::new((ColorValue $color))
    $g.DrawString($text,$font,$brush,[float]$x,[float]$y)
    $brush.Dispose(); $font.Dispose()
}
function RoundBox($x,$y,$w,$h,$r,$fill,$border) {
    $p=[System.Drawing.Drawing2D.GraphicsPath]::new()
    $d=2*$r
    $p.AddArc($x,$y,$d,$d,180,90)
    $p.AddArc(($x+$w-$d),$y,$d,$d,270,90)
    $p.AddArc(($x+$w-$d),($y+$h-$d),$d,$d,0,90)
    $p.AddArc($x,($y+$h-$d),$d,$d,90,90)
    $p.CloseFigure()
    $b=[System.Drawing.SolidBrush]::new((ColorValue $fill))
    $pen=[System.Drawing.Pen]::new((ColorValue $border),2)
    $g.FillPath($b,$p); $g.DrawPath($pen,$p)
    $b.Dispose(); $pen.Dispose(); $p.Dispose()
}
function ArrowLine($x1,$y1,$x2,$y2) {
    $pen=[System.Drawing.Pen]::new((ColorValue "#5472C9"),3)
    $pen.EndCap=[System.Drawing.Drawing2D.LineCap]::ArrowAnchor
    $g.DrawLine($pen,[float]$x1,[float]$y1,[float]$x2,[float]$y2)
    $pen.Dispose()
}
$g.Clear((ColorValue "#F3F6FC"))
DrawText "NIMBUSLAB  /  SYSTEM ARCHITECTURE" 64 36 19 "#315DEA" $true
DrawText "Cloud console architecture" 64 65 47 "#17243A" $true
DrawText "Stateless API  |  Persistent PostgreSQL  |  Simulated IaaS resources" 64 126 23 "#64748B"
RoundBox 64 192 440 295 20 "#FFFFFF" "#D7E2F4"
RoundBox 552 192 440 295 20 "#FFFFFF" "#D7E2F4"
RoundBox 1040 192 496 295 20 "#FFFFFF" "#D7E2F4"
RoundBox 86 214 110 34 10 "#E7EDFF" "#E7EDFF"
RoundBox 574 214 110 34 10 "#E7EDFF" "#E7EDFF"
RoundBox 1062 214 110 34 10 "#EFE9FF" "#EFE9FF"
DrawText "01  /  UI" 99 219 17 "#315DEA" $true
DrawText "02  /  API" 587 219 17 "#315DEA" $true
DrawText "03  /  DATA" 1075 219 17 "#7351CC" $true
DrawText "Vercel frontend" 86 263 31 "#17243A" $true
DrawText "Render backend" 574 263 31 "#17243A" $true
DrawText "Neon PostgreSQL" 1062 263 31 "#17243A" $true
DrawText "PaaS · Static web hosting" 86 307 20 "#315DEA" $true
DrawText "PaaS · Python / Gunicorn" 574 307 20 "#315DEA" $true
DrawText "PaaS · Managed database" 1062 307 20 "#7351CC" $true
DrawText "Browser console and sign-in" 86 354 21 "#425674"
DrawText "HTTPS requests with bearer token" 86 386 20 "#425674"
DrawText "Placement and lifecycle rules" 574 354 21 "#425674"
DrawText "Auth, metering and automation" 574 386 21 "#425674"
DrawText "Hosts, VMs, tenants and users" 1062 354 21 "#425674"
DrawText "Events, settings and snapshots" 1062 386 21 "#425674"
DrawText "Static files" 86 437 17 "#64748B"
DrawText "No durable local state" 574 437 17 "#64748B"
DrawText "TLS connection · transactional writes" 1062 437 17 "#64748B"
ArrowLine 510 340 545 340
ArrowLine 998 340 1033 340
ArrowLine 772 491 772 553
RoundBox 64 562 1472 257 20 "#E8EFFF" "#C9D8FB"
DrawText "SIMULATED IaaS POOL" 88 580 19 "#315DEA" $true
DrawText "Virtual hosts managed by the placement engine" 88 608 26 "#17243A" $true
for ($i=0;$i -lt 4;$i++) {
    $x=88+($i*358)
    RoundBox $x 662 336 128 14 "#FFFFFF" "#CEDBFA"
    DrawText ("Compute 0"+($i+1)) ($x+17) 675 24 "#17243A" $true
    DrawText "16 physical cores · 32 GB RAM" ($x+17) 711 18 "#425674"
    DrawText "24 vCPU capacity" ($x+17) 739 18 "#315DEA" $true
}
DrawText "All VM operations and charges are simulated. No real hypervisor or payments are involved." 64 848 19 "#64748B"
$g.Dispose()
$target=Join-Path $PSScriptRoot "architecture.png"
$bmp.Save($target,[System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
Write-Output $target
