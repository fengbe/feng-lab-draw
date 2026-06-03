param(
    [string]$ShortcutName = "FitMasterApp",
    [string]$TargetPath,
    [string]$DesktopPath
)

$projectRoot = $PSScriptRoot
$distDir = Join-Path $projectRoot "dist"

if (-not $TargetPath) {
    $exeTarget = Get-ChildItem -Path $distDir -Filter *.exe -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
    $vbsTarget = Get-ChildItem -Path $projectRoot -Filter *.vbs -File -ErrorAction SilentlyContinue |
        Sort-Object Name |
        Select-Object -First 1 -ExpandProperty FullName
    $batTarget = Get-ChildItem -Path $projectRoot -Filter *.bat -File -ErrorAction SilentlyContinue |
        Sort-Object Name |
        Select-Object -First 1 -ExpandProperty FullName

    if ($exeTarget) {
        $TargetPath = $exeTarget
    }
    elseif ($vbsTarget) {
        $TargetPath = $vbsTarget
    }
    elseif ($batTarget) {
        $TargetPath = $batTarget
    }
    else {
        throw "No launch entry was found."
    }
}

if (-not $DesktopPath) {
    $desktopCandidates = @(
        [Environment]::GetFolderPath("Desktop"),
        [Environment]::GetFolderPath("DesktopDirectory")
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique

    $DesktopPath = $desktopCandidates | Select-Object -First 1
    if (-not $DesktopPath) {
        throw "No desktop path was found."
    }
}

$shortcutPath = Join-Path $DesktopPath ($ShortcutName + ".lnk")

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $TargetPath
$shortcut.WorkingDirectory = $projectRoot
$shortcut.Description = "FitMasterApp launcher"
$shortcut.IconLocation = "$env:SystemRoot\System32\SHELL32.dll,220"
$shortcut.Save()

Write-Host "Shortcut created: $shortcutPath"
Write-Host "Target path: $TargetPath"
