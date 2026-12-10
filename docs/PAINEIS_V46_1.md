# Matriz de cobertura dos painéis GBRP V46.1

As linhas de referência indicam o `bot.js` do ZIP original. A validação compara a estrutura serializada em Python. O Discord controla fonte, tema e renderização. O arquivo separado com os 164 trechos não estava nos anexos disponíveis.

| Comando | Painéis e telas | Referência no `bot.js` | Implementação Python | Testes locais relacionados |
| --- | --- | --- | --- | --- |
| `/banco consultar` | Personagem, conta, PIX pessoal e empresarial, extrato, multas e comprovantes | 2900–3135 | `bank_personal.py`, `bank_hub.py`, `bank_ui.py` | `test_bank_v46.py`, `test_bank_rg_binding.py`, `test_finance.py` |
| `/banco consultar` → Investimentos | Central, BVG, carteira, ordens, dividendos, aplicações, resgates, cripto, histórico e salários | 3400–3515, 4530–4768 | `bank_personal.py`, `bank_markets.py`, `bank_ui.py` | `test_bank_v46.py` |
| `/empresa banco` | Empresas, conta, PIX, membros, extratos e dividendos | 3160–3194, 3329–3350, 3516–3529 | `bank_organizations.py`, `bank_operations.py` | `test_bank_v46.py` |
| `/faccao consultar` | Visão particular, conversão RP, histórico e administração separada | 3195–3240 e o modelo solicitado na especificação | `bank_organizations.py`, `bank_admin.py` | `test_bank_v46.py`, `test_police_factions.py` |
| `/banco consultar` → Ranking | Saldo e patrimônio, com seletor de critério, paginação e posição própria | 2931–2947 | `bank_personal.py` | `test_bank_v46.py` |
| `/cassino` | Jogos, regras, partidas e histórico | 4770–4846 | `casino.py`, `bank_ui.py` | `test_bank_v46.py`, `test_police_factions.py` |
| `/painel banco staff` | Conta, empresa, créditos, remoção, investimentos, salários, comunicados econômicos e cassino | 3136–3159, 3516–3558, 4717–4733, 4790 | `bank_admin.py`, `bank_organizations.py` | `test_bank_v46.py`, `test_finance.py` |
| `/painel policiais` | Cidadão e personagem, antecedentes, ocorrências, multas, procurados, documentos, edição, exclusão, sincronização e inteligência financeira | 1490–1890, 2677–2765 | `police.py`, `police_views.py`, `economy.py` | `test_police_factions.py`, `test_main.py` |
| `/judicial processos`, `bloquear-conta`, `desbloquear-conta` | Mandados, histórico, bloqueio, desbloqueio e autorizações | 2636–2676, 3531–3570 | `economy.py`, `bank_ui.py` | `test_finance.py`, `test_police_factions.py` |
| `/painel-rg`, `/rg`, `/rg-editar`, `/rg-apagar`, `/rg-verificar`, `/atualizar rg` | Cadastro, consulta, análise, fotos por DM e dois personagens | 765–1490 | `rg.py`, `rg_photo.py` | `test_rg_views.py`, `test_rg_mobile.py`, `test_rg_reminders.py` |
| `/funcional`, `/painel documentos` | Identidade funcional, vínculo do titular, consulta de terceiros, emissão de porte, cadastro e gestão | 5530–5601 | `documents.py`, `functional_publications.py` | `test_documents_dashboard.py`, `test_staff_functional.py`, `test_functional_publications.py` |
| `/painel punicao`, `/historico` | Aplicação, histórico, revogação, arquivo e provas recebidas em DM | 4890–5307 | `discipline.py`, `discipline_evidence.py` | `test_penalty_forms.py`, `test_records.py` |
| `/painel ticket` | Painel público, confirmação, atendimento, administração, avaliação, ranking e transcrição | 5688–5740 | `tickets.py` | `test_tickets.py`, `test_ticket_closure.py` |
| `/comunicado criar` | Editor clássico, prévia e publicação em V2, banner, seções, divisores, links, cor e menções | 5320–5507 | `announcements.py` | `test_announcements.py` |
| `/painel whitelist`, `/painel adm`, `/sessao` | Entrada, análise e cargos, administração, votação, abertura e fechamento | 470–740, 1900–2215, 2221–2270 e o fluxo atual de `/sessao` | `whitelist.py`, `panels.py`, `session.py`, `session_cards.py` | `test_whitelist_roles.py`, `test_main.py`, `test_session.py`, `test_panel_ui.py` |

## Diferenças de fluxo e validação

- Identidades civis e avisos públicos de sessão usam os cartões clássicos do projeto atual. Os comandos de sessão usam o painel privado V2. O RG continua recebendo fotos por DM.
- O cassino segue gratuito, com pontos separados do Banrisul. O encerramento de tickets arquiva a transcrição em TXT e remove o canal após cinco segundos. A avaliação segue com a nota e o comentário. O ranking usa avaliações registradas no fluxo Python.
- A audiência de documentos, autorizações financeiras e punições usa as permissões atuais. A emissão de funcional continua ligada aos cargos e ao personagem. Os formulários administrativos de documentos e disciplina continuam aceitando protocolos.
- A matriz registra cobertura por módulo. A comparação automatizada exata se restringe aos payloads testados. A conferência visual de cada subtela e dos avisos em um servidor Discord está pendente.
