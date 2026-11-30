[CmdletBinding()]
param(
    [string]$Python = 'python',
    [string]$InnoCompiler
)

$ErrorActionPreference = 'Stop'

if (-not $InnoCompiler) {
    $InnoCompiler = Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty Source
}

if (-not $InnoCompiler) {
    $InnoCompiler = @($env:LOCALAPPDATA, $env:ProgramFiles, ${env:ProgramFiles(x86)}) |
        Where-Object { $_ } |
        ForEach-Object {
            Join-Path $_ 'Inno Setup 6\ISCC.exe'
            Join-Path $_ 'Programs\Inno Setup 6\ISCC.exe'
        } |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
}

if (-not $InnoCompiler) {
    throw 'Install Inno Setup 6 or pass the full path to ISCC.exe with -InnoCompiler.'
}

$InnoCompiler = (Resolve-Path -LiteralPath $InnoCompiler).Path
Push-Location -LiteralPath $PSScriptRoot
try {
    & $Python -m PyInstaller --noconfirm transcribbl.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)." }

    & $Python make_installer_images.py
    if ($LASTEXITCODE -ne 0) { throw "Could not generate installer artwork (exit $LASTEXITCODE)." }

    & $InnoCompiler /Qp (Join-Path $PSScriptRoot 'installer.iss')
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed (exit $LASTEXITCODE)." }

    Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'installer_output') -Filter 'Transcribbl_Setup_v*.exe' |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
}
finally {
    Pop-Location
}
