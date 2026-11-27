param([Parameter(Mandatory=$true)][ValidateSet('Inspect','CheckPackage','Install')][string]$Mode)
$ErrorActionPreference = 'Stop'
$uuid = 'com.insta360.webcam.privacy.mode'
$version = '1.1.3.0'
$folder = $uuid + '.sdPlugin'
$pluginRoot = Join-Path $env:APPDATA 'Elgato\StreamDeck\Plugins'
$source = $env:PLUGIN
$package = $env:PACKAGE
$required = @('manifest.json','bin/plugin.js','bin/core.js','bin/browse.ps1','ui/settings.html','ui/settings.js','ui/sdpi-components.js','imgs/camera-on.png','imgs/camera-off.png')
function Get-Entry([string]$id) {
    if (-not (Test-Path -LiteralPath $pluginRoot -PathType Container)) { return }
    Get-ChildItem -LiteralPath $pluginRoot -Force | Where-Object { $_.Name -eq ($id+'.sdPlugin') } | Select-Object -First 1
}
function Test-Reparse($entry) {
    return [bool]($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)
}
function Test-Installed {
    try {
        $entry = Get-Entry $uuid
        if (-not $entry -or (Test-Reparse $entry) -or -not $entry.PSIsContainer) { return $false }
        $m = Get-Content -LiteralPath (Join-Path $entry.FullName 'manifest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($m.UUID -ne $uuid -or $m.Version -ne $version) { return $false }
        foreach ($relative in $required) {
            $dest = Join-Path $entry.FullName $relative
            if (-not (Test-Path -LiteralPath $dest -PathType Leaf)) { return $false }
            if ($relative -ne 'manifest.json') {
                if ((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath (Join-Path $source $relative) -Algorithm SHA256).Hash) { return $false }
            }
        }
        return $true
    } catch { return $false }
}
try {
    if ($Mode -eq 'Inspect') {
        if ($env:CHECK_UUID -notin @($uuid,'com.ipm.insta360')) { throw 'Unexpected plugin UUID' }
        $entry = Get-Entry $env:CHECK_UUID
        if (-not $entry) { Write-Output 'Plugin entry absent.'; exit 1 }
        $entry | Format-List FullName,Attributes,LinkType,Target | Out-String | Write-Output
        if (Test-Reparse $entry) { exit 0 }
        Write-Output 'Regular installed directory: left untouched by unlink.'
        exit 2
    }
    if ($Mode -eq 'CheckPackage') {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $archive = [IO.Compression.ZipFile]::OpenRead($package)
        try {
            foreach ($relative in $required) {
                $name = "$folder/$relative"
                $entries = @($archive.Entries | Where-Object { $_.FullName.Replace('\','/') -ceq $name })
                if ($entries.Count -ne 1) { throw "Missing or duplicate package entry: $name" }
                if ($relative -eq 'manifest.json') {
                    $reader = [IO.StreamReader]::new($entries[0].Open())
                    try { $m = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
                    if ($m.UUID -ne $uuid -or $m.Version -ne $version) { throw 'Unexpected package UUID or version' }
                }
            }
        } finally { $archive.Dispose() }
        Write-Output 'Package verified: UUID, version and required files.'
        exit 0
    }
    $entry = Get-Entry $uuid
    if ($entry -and (Test-Reparse $entry)) { throw 'Old developer link still exists. Installation stopped.' }
    if (Test-Installed) { Write-Output 'Exact package already installed as ordinary directory.'; exit 0 }
    $stage = Join-Path ([IO.Path]::GetTempPath()) ('Insta360SD-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage | Out-Null
    $staged = Join-Path $stage ($uuid+'.streamDeckPlugin')
    Copy-Item -LiteralPath $package -Destination $staged
    Write-Output "Opening official package: $staged"
    Start-Process -FilePath $staged
    $deadline = [DateTime]::UtcNow.AddMinutes(3)
    do {
        Start-Sleep -Seconds 1
        if (Test-Installed) {
            Write-Output "Installed and verified: $(Join-Path $pluginRoot $folder)"
            exit 0
        }
    } while ([DateTime]::UtcNow -lt $deadline)
    throw "Installation not confirmed within 180 seconds. Check Stream Deck notification. Installer remains at $staged"
} catch {
    Write-Output ('ERROR: '+$_.Exception.Message)
    exit 3
}
