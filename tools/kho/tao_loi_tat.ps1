# Tạo lối tắt "Kho Ti Ti" trên Desktop: nháy đúp là mở kho đăng (không hiện terminal). Gọi từ tao_loi_tat.bat.
$r = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$w = New-Object -ComObject WScript.Shell
$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Kho Ti Ti.lnk'
$s = $w.CreateShortcut($lnk)
$s.TargetPath = Join-Path $r '.venv\Scripts\pythonw.exe'
$s.Arguments = '"' + (Join-Path $r 'tools\kho\kho_app.pyw') + '"'
$s.WorkingDirectory = $r
$s.IconLocation = Join-Path $r 'tools\kho\kho.ico'
$s.Description = 'Kho dang Ti Ti Audio'
$s.Save()
Write-Host "Da tao loi tat: $lnk"
