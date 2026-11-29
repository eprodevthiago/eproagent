# EproAgent v1.0 | Executive Demo

Release consolidada da prova de conceito local da eprodev. Portal fictício, Claude Agent SDK, 12 ferramentas MCP no Mission Control, análise de PDFs, relatório gerencial, Telegram autorizado e auditoria SQLite. A distribuição utiliza dados fictícios; credenciais, históricos e documentos pessoais permanecem na instalação local e não fazem parte do pacote. WhatsApp permanece simulado. Não é uma versão certificada para produção.

## Atualização da instalação existente (recomendada)

1. Aguarde qualquer missão terminar. Execute `stop_eproagent.ps1` se disponível e feche os consoles conhecidos com Ctrl+C. Não encerre durante um envio.
2. Faça backup local da pasta existente, incluindo `.env` e bancos SQLite; proteja esse backup. Extraia o ZIP em uma pasta temporária. Verifique a distribuição extraída com `python verify_release.py` antes da cópia.
3. Copie o conteúdo da pasta EproAgent extraída para o projeto existente, autorizando substituição dos arquivos distribuídos. Não apague `.env`, `.venv`, bancos, relatórios ou outros arquivos locais. `.env.example` não é `.env`. O motor v0.4 e os controles v0.3.1/v0.9 foram preservados; a interface e os testes de interface receberam ajustes. Se tiver modificações locais no código, compare antes de substituir.
4. No projeto existente, execute os comandos abaixo. Não é preciso reinstalar dependências se os testes passarem.

```powershell
.\.venv\Scripts\python.exe verify_release.py
.\.venv\Scripts\python.exe qa_run.py --browser
.\.venv\Scripts\python.exe qa_check.py --browser --startup
.\start_eproagent.ps1
```

Se o PowerShell bloquear o script não assinado, confira o conteúdo e a integridade e use `Unblock-File -Path .\start_eproagent.ps1` (e o script de encerramento, se necessário). Respeite políticas da organização. Alternativamente, execute os dois comandos Uvicorn abaixo em terminais separados.

## Instalação limpa (Windows / PowerShell)

Python 3.13 foi utilizado na máquina da demonstração. Instale Python e Git for Windows se o SDK exigir Git Bash. Abra a pasta EproAgent extraída. Dependências não estão congeladas em versões exatas porque o ambiente Windows não foi exportado; confirme compatibilidade com os testes antes de usar.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
Copy-Item .env.example .env
notepad .env
```

Defina uma senha própria e um segredo de sessão aleatório (`.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"`). Configure ANTHROPIC_API_KEY localmente. Para envio real, configure TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID de chat privado autorizado e altere TELEGRAM_SEND_ENABLED para true. O bot deve ter recebido /start do destinatário. Não compartilhe segredos. O padrão é envio desabilitado. Se necessário, configure DEMO_DOWNLOAD_DIR para uma pasta dedicada. Execute os testes e preflight como na atualização. A chave é necessária para iniciar pelo script; os testes offline não precisam dela.

## Operação

```powershell
# Alternativa ao script: dois terminais separados
.\.venv\Scripts\python.exe -m uvicorn portal:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m uvicorn mission_control:app --host 127.0.0.1 --port 8002 --no-access-log
```

Portal: http://127.0.0.1:8000. Painel: http://127.0.0.1:8002 (Ctrl+F5 após atualização). Diagnóstico: `qa_check.py --live --telegram` consulta Telegram sem envio. Para parar, `stop_eproagent.ps1` verifica missões ativas; depois feche os consoles manualmente. Não exponha portas via ngrok, rede ou proxy público. Não execute o agente CLI simultaneamente ao painel.

## Documentação

- `docs/01_Arquitetura.md`: motor, ferramentas, limites e segurança.
- `docs/02_Operacao_QA.md`: ensaio, testes, interpretação dos estados e aceite.
- `docs/03_Demonstracao_Executiva.md`: roteiro de apresentação para gestores e evidências da demonstração.
- `docs/04_Video.md`: roteiro de gravação e narração.
- `docs/05_Piloto_Empresarial.md`: proposta de implantação e critérios.

O manifesto verifica consistência dos arquivos distribuídos, não é uma assinatura digital. Arquivos locais extras não são verificados. Os custos exibidos são estimativas finais do SDK, não faturas. A API aceitar envio não comprova entrega ou leitura. O histórico não acompanha o ZIP; os registros anteriores são mantidos apenas ao atualizar a instalação existente.
