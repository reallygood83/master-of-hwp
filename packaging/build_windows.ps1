[CmdletBinding()]
param(
    [switch]$Verify
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$Python = $env:PYTHON
if ([string]::IsNullOrWhiteSpace($Python)) {
    $Python = Join-Path $RootDir ".venv\Scripts\python.exe"
}
if (-not (Test-Path -LiteralPath $Python)) {
    $PythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($null -eq $PythonCommand) {
        throw "Python was not found. Set PYTHON or create .venv\Scripts\python.exe."
    }
    $Python = $PythonCommand.Source
}

$DistDir = Join-Path $RootDir "dist"
$BuildDir = Join-Path $RootDir "build\pyinstaller-windows"
$AppDir = Join-Path $DistDir "MasterOfHwp"
$InstallerPath = Join-Path $DistDir "MasterOfHwp-Setup.exe"
$WebDir = Join-Path $RootDir "studio\master_of_hwp_studio\web"
$EditorDir = Join-Path $RootDir "studio\master_of_hwp_studio\rhwp_editor"
$EntryPoint = Join-Path $RootDir "studio\master_of_hwp_studio\desktop.py"
$IssPath = Join-Path $RootDir "packaging\windows\MasterOfHwp.iss"

foreach ($Path in @($EntryPoint, (Join-Path $WebDir "index.html"), (Join-Path $EditorDir "index.html"), $IssPath)) {
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Packaging input is missing: $Path"
    }
}

& $Python -c "import PyInstaller, webview"
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller and pywebview are required in $Python. Install studio[desktop] and pyinstaller."
}

New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
Remove-Item -LiteralPath $AppDir, $BuildDir, $InstallerPath -Recurse -Force -ErrorAction SilentlyContinue

$PyInstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onedir",
    "--windowed",
    "--name", "MasterOfHwp",
    "--distpath", $DistDir,
    "--workpath", $BuildDir,
    "--specpath", $BuildDir,
    "--paths", (Join-Path $RootDir "studio"),
    "--add-data", "$WebDir;master_of_hwp_studio/web",
    "--add-data", "$EditorDir;master_of_hwp_studio/rhwp_editor",
    "--collect-all", "webview",
    "--hidden-import", "master_of_hwp_studio.desktop",
    "--hidden-import", "master_of_hwp_studio.server",
    $EntryPoint
)
& $Python @PyInstallerArgs
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

$ExePath = Join-Path $AppDir "MasterOfHwp.exe"
if (-not (Test-Path -LiteralPath $ExePath)) {
    throw "PyInstaller output is missing: $ExePath"
}
if (-not (Test-Path -LiteralPath (Join-Path $AppDir "_internal\master_of_hwp_studio\rhwp_editor\index.html"))) {
    throw "Bundled rhwp editor output is missing."
}

$InnoCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
$InnoPath = $null
if ($null -ne $InnoCommand) {
    $InnoPath = $InnoCommand.Source
}
if ($null -eq $InnoPath) {
    foreach ($ProgramFilesDir in @(${env:ProgramFiles(x86)}, ${env:ProgramFiles})) {
        if ([string]::IsNullOrWhiteSpace($ProgramFilesDir)) {
            continue
        }
        $Candidate = Join-Path $ProgramFilesDir "Inno Setup 6\ISCC.exe"
        if (Test-Path -LiteralPath $Candidate) {
            $InnoPath = $Candidate
            break
        }
    }
}
if ($null -eq $InnoPath) {
    throw "Inno Setup 6 ISCC.exe was not found. Install it before packaging."
}

& $InnoPath "/Qp" $IssPath
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE."
}
if (-not (Test-Path -LiteralPath $InstallerPath)) {
    throw "Installer output is missing: $InstallerPath"
}

if ($Verify) {
    $VerifyDir = Join-Path $env:TEMP ("MasterOfHwp-Verify-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $VerifyDir | Out-Null
    try {
        $InstallProcess = Start-Process -FilePath $InstallerPath -ArgumentList @(
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            "/DIR=$VerifyDir"
        ) -Wait -PassThru
        if ($InstallProcess.ExitCode -ne 0) {
            throw "Installer smoke test failed with exit code $($InstallProcess.ExitCode)."
        }
        $InstalledExePath = Join-Path $VerifyDir "MasterOfHwp.exe"
        if (-not (Test-Path -LiteralPath $InstalledExePath)) {
            throw "Installer smoke test did not install $InstalledExePath."
        }
        $HelpProcess = Start-Process -FilePath $InstalledExePath -ArgumentList "--help" -Wait -PassThru
        if ($HelpProcess.ExitCode -ne 0) {
            throw "Installed executable smoke test failed with exit code $($HelpProcess.ExitCode)."
        }
    }
    finally {
        Remove-Item -LiteralPath $VerifyDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Output $InstallerPath
