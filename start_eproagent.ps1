$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { throw 'Ambiente .venv nao encontrado.' }
& $py -X utf8 qa_check.py --startup
if ($LASTEXITCODE -ne 0) { throw 'Preflight reprovado. Corrija os itens FAIL antes de iniciar.' }
# Two independent console windows. No background service or automatic restart.
Start-Process -FilePath $py -WorkingDirectory $PSScriptRoot -ArgumentList '-X','utf8','-m','uvicorn','portal:app','--host','127.0.0.1','--port','8000'
Start-Process -FilePath $py -WorkingDirectory $PSScriptRoot -ArgumentList '-X','utf8','-m','uvicorn','mission_control:app','--host','127.0.0.1','--port','8002','--no-access-log'
Write-Host 'Servidores solicitados. Verifique os dois consoles e execute qa_check.py --live.'
Write-Host 'Abra http://127.0.0.1:8002 apos confirmar a inicializacao.'
