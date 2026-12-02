param(
    [string]$Port = "",
    [int]$HttpPort = 8765,
    [switch]$Simulator
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

$python = Get-Command python -All -ErrorAction SilentlyContinue |
    Where-Object {
        $candidate = $_.Source
        (Test-Path -LiteralPath $candidate -PathType Leaf) -and ((Get-Item -LiteralPath $candidate).Length -gt 0)
    } |
    Select-Object -First 1 -ExpandProperty Source
if (-not $python) {
    $pyCommand = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCommand) {
        $python = $pyCommand.Source
    }
}
if (-not $python) {
    throw "Python 3.9+ was not found. Install Python and add it to PATH."
}

if (-not $Simulator) {
    $venvRoot = Join-Path $projectRoot ".venv"
    $venvPython = @(
        (Join-Path $venvRoot "Scripts\python.exe"),
        (Join-Path $venvRoot "bin\python.exe")
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
    if (-not $venvPython) {
        Write-Host "Creating local Python environment..."
        & $python -m venv $venvRoot
        if ($LASTEXITCODE -ne 0) {
            throw "Could not create the local Python environment."
        }
        $venvPython = @(
            (Join-Path $venvRoot "Scripts\python.exe"),
            (Join-Path $venvRoot "bin\python.exe")
        ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
            Select-Object -First 1
        if (-not $venvPython) {
            throw "The local Python environment has no python executable."
        }
    }
    $python = $venvPython
    $savedErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $python -c "import serial" 2>$null
    $serialCheckExit = $LASTEXITCODE
    $ErrorActionPreference = $savedErrorAction
    if ($serialCheckExit -ne 0) {
        Write-Host "Installing pyserial..."
        & $python -m pip install --upgrade pip
        if ($LASTEXITCODE -ne 0) {
            throw "pip setup failed."
        }
        & $python -m pip install -r (Join-Path $projectRoot "host\requirements.txt")
        if ($LASTEXITCODE -ne 0) {
            throw "pyserial installation failed."
        }
    }
}

$arguments = @("-m", "host.server", "--http-port", "$HttpPort")
if ($Simulator) {
    $arguments += "--simulator"
} else {
    if (-not $Port) {
        throw "Hardware mode requires -Port COM5. Run python -m host.server --list-ports first."
    }
    $arguments += @("--port", $Port)
}

& $python @arguments
exit $LASTEXITCODE
