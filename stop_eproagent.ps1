$ErrorActionPreference = 'Stop'
# Deliberately do not kill processes by name or port. Operator closes known consoles.
try {
    $missions = Invoke-RestMethod -Uri 'http://127.0.0.1:8002/api/missions' -TimeoutSec 5
} catch {
    throw 'Nao foi possivel consultar as missoes. Verifique os consoles; nenhum processo foi encerrado.'
}
if (@($missions | Where-Object { $_.state -eq 'running' }).Count -gt 0) {
    throw 'Missao ativa. Aguarde a conclusao e nao inicie outra.'
}
Write-Host 'Nenhuma missao ativa no historico consultado. Nao inicie outra.'
Write-Host 'Feche a aba do Mission Control e pressione Ctrl+C primeiro no console da porta 8002 e depois no da porta 8000.'
Write-Host 'Este script nao encerra processos. O fechamento e manual e deve ser feito imediatamente apos a verificacao.'
