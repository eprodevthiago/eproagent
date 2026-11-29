# Arquitetura técnica | EproAgent v1.0

## Componentes

Mission Control (FastAPI, HTML/CSS/JS, 8002) recebe objetivo e autorização explícita. Um processo Python separado (mission_worker.py) inicializa Claude Agent SDK com ferramentas MCP específicas, limite de turnos e orçamento estimado. Playwright abre apenas o portal fictício local (8000), autentica e baixa PDFs. Python valida, extrai dados e gera relatório; Telegram envia ao único chat configurado. SQLite registra eventos e histórico. A interface recupera evidências, custos, indicadores e prioridades. O CLI agent.py anterior continua disponível, mas não expõe todas as ferramentas v0.4.

## Ferramentas MCP do Mission Control

| Ferramenta | Resultado |
|---|---|
| listar_pdfs | Lista arquivos na pasta autorizada |
| abrir_portal | Abre login local |
| autenticar | Autentica com credenciais locais |
| inspecionar_portal | Lista relatórios disponíveis |
| baixar_relatorio | Baixa entregas ou estoque |
| validar_pdf | Verifica estrutura, páginas, tamanho, hash e extração |
| analisar_entregas | Calcula atraso e prioridade pelas regras demonstrativas |
| analisar_estoque | Identifica estoque crítico pela regra demonstrativa |
| gerar_relatorio_gerencial | Recalcula e consolida fontes da missão |
| enviar_telegram | Envia PDF ao chat autorizado, se habilitado e aprovado |
| preparar_whatsapp | Simulação, sem envio |
| consultar_auditoria | Consulta eventos da missão atual |

## Controles e limites

- Pasta dedicada; validação de caminho, arquivo, estrutura PDF e tamanho. Hash comprova correspondência de bytes, não autenticidade da fonte.
- Ferramentas permitidas explicitamente, sem shell genérico. Dados do portal/PDF não são instruções para o agente. Isso reduz risco, não prova imunidade a prompt injection.
- Autorização humana, configuração habilitada, chat fixo e no máximo uma tentativa por missão no worker. Ledger registra estado antes da chamada; chave de deduplicação é chat + hash do PDF + legenda. Não é deduplicação semântica de toda mensagem nem garantia de exactly-once. Não altere legenda para contornar bloqueios.
- Falhas incertas não são repetidas automaticamente. Confirme o destino antes de outra missão.
- Loopback, verificações de host/origem e token de requisição. Sem autenticação multiusuário de produção, isolamento por departamento, TLS público ou RBAC.
- Orçamento de 0,50 USD e 20 turnos no exemplo, configuráveis; o orçamento do SDK não é garantia absoluta de faturamento. Sem verificação de saldo Anthropic por preflight.
- PDFs são do formato fictício conhecido. Estoque crítico <=5 unidades é uma hipótese ajustável; atraso de 3+ dias tem prioridade alta. São critérios ilustrativos, sujeitos à validação antes de uso em uma operação real.
- Dados operacionais e texto enviado ao modelo precisam de avaliação de privacidade, retenção e autorização antes de produção. Logs locais não são invioláveis. Exportação JSON usa metadados selecionados; nomes fora do padrão de relatório podem ser omitidos da exportação.

## Dados persistentes locais

Não distribuir .env, bancos SQLite, relatórios pessoais ou .venv. O painel guarda histórico em mission_control.sqlite3, auditoria em audit.sqlite3 e o Telegram usa telegram_delivery.sqlite3. O histórico da instalação original permanece ao atualizar arquivos sem excluir os bancos. Realize backup com servidores encerrados.
