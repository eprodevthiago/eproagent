# Demonstração executiva | EproAgent

## Mensagem central

Uma instrução em linguagem natural pode acionar ferramentas específicas para operar sistemas, consolidar dados e produzir evidências, sob autorização humana. O objetivo é discutir um piloto de logística, não vender uma implantação pronta nem prometer automação universal.

## Roteiro de reunião (8–10 minutos)

1. 0:00–1:00 — Problema: tarefas repetitivas de consulta, conferência, consolidação e comunicação. Validar com os responsáveis pela operação quais são realmente prioritárias.
2. 1:00–2:00 — Mostrar arquitetura: Claude Agent SDK seleciona ferramentas MCP Python, Playwright opera sistema autorizado, regras determinísticas calculam indicadores, auditoria registra resultados.
3. 2:00–4:00 — Mostrar execução consolidada ao vivo ou histórico identificado como replay. Comando livre, navegador, dois downloads, validação, análise, relatório e Telegram autorizado. Se falhar, mostrar evidência e usar histórico sem alegar nova execução.
4. 4:00–5:30 — Abrir o PDF gerencial e prioridades; mostrar hashes e regra ilustrativa. Confirmar o recebimento no Telegram se visível.
5. 5:30–6:30 — Mostrar QA-01: bloqueio de envio sem autorização. Explicar que autonomia não é autoridade irrestrita. Mostrar exceção de relatório inexistente.
6. 6:30–7:30 — Visão executiva: custo SDK e duração medidos; simulador com premissas hipotéticas e sem prometer ROI.
7. 7:30–10:00 — Propor piloto com processo real mapeado, métricas de referência, autorização, homologação e plano de expansão.

## Evidências já observadas na instalação do usuário

| Cenário | Evidência |
|---|---|
| Entregas pelo CLI | 6 operações; US$ 0,040003; documento recebido (print) |
| Estoque pelo painel | 6 operações; 36 s; US$ 0,044197; API aceitou ID 9 |
| Exceção | 3 operações; 24 s; US$ 0,026052; nenhum download ou envio |
| Consolidada v0.4 | 12 operações, zero ressalvas; 48 s; US$ 0,083579; API aceitou ID 10 |
| QA-01 | 4 operações, 1 ressalva esperada: NAO_AUTORIZADO |
| QA-02 | 4 operações, zero ressalvas; API aceitou ID 11; sem acesso ao portal |

Dados fictícios: 6 pedidos, 2 atrasados (3 dias e 1 dia), 2 registros de estoque e 1 crítico pelo limite ilustrativo <=5. A confirmação no dispositivo para IDs 9, 10 e 11 não foi fornecida na conversa; verificar antes de afirmar entrega. Uma execução anterior no painel teve ENVIO_INCERTO; foi diagnosticada e o fluxo posterior funcionou. Custos não incluem infraestrutura ou supervisão. Não generalizar latência/custo de uma execução.

## Fechamento sugerido

“Este protótipo mostra a arquitetura em funcionamento. Com o processo logístico real mapeado, podemos escolher um fluxo de baixo risco, integrar as ferramentas necessárias, validar as regras com os responsáveis e mensurar o ganho antes de expandir para outros departamentos.”
