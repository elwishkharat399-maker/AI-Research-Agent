$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$localPython = Join-Path $projectRoot '.venv-local\Scripts\python.exe'
$standardPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $localPython) {
    & $localPython (Join-Path $projectRoot 'run.py')
} elseif (Test-Path -LiteralPath $standardPython) {
    & $standardPython (Join-Path $projectRoot 'run.py')
} else {
    Write-Error 'Create a virtual environment and install requirements.txt first. See README.md.'
    exit 1
}
exit $LASTEXITCODE
