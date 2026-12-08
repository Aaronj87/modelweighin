# ModelWeighIn: one-command start (Windows PowerShell).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv")) {
    python -m venv .venv
    & .venv\Scripts\python.exe -m pip install -q -r requirements.txt
}
Write-Host "ModelWeighIn running at http://127.0.0.1:5003"
& .venv\Scripts\python.exe app.py
