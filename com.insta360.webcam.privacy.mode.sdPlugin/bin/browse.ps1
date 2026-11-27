$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$dialog = New-Object System.Windows.Forms.OpenFileDialog
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.ShowInTaskbar = $false
$owner.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::None
$owner.Opacity = 0.01
$owner.Size = New-Object System.Drawing.Size(1,1)
$owner.StartPosition = 'CenterScreen'
$dialog.Title = 'Select Insta360CLI.exe'
$dialog.Filter = 'Insta360CLI.exe|Insta360CLI.exe'
$dialog.FileName = 'Insta360CLI.exe'
$dialog.CheckFileExists = $true
$dialog.Multiselect = $false
$dialog.RestoreDirectory = $true
$initial = $env:IPM_BROWSE_INITIAL
if ($initial) {
    if (Test-Path -LiteralPath $initial -PathType Container) { $dialog.InitialDirectory = $initial }
    elseif (Test-Path -LiteralPath $initial -PathType Leaf) { $dialog.InitialDirectory = Split-Path -LiteralPath $initial }
}
try {
    $owner.Show()
    $owner.Activate()
    if ($dialog.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) {
        @{path=$dialog.FileName} | ConvertTo-Json -Compress
    } else { @{cancelled=$true} | ConvertTo-Json -Compress }
} finally { $dialog.Dispose(); $owner.Dispose() }
