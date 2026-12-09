# GBRP em Python

O ponto de entrada é `main.py`, com Python 3.12 e discord.py. Os cogs
ficam em `python_bot/cogs/`. A aplicação registra os 33 comandos e
subcomandos slash da versão em uso, incluindo os painéis de administração,
banco, documentos, disciplina e tickets. As opções são sincronizadas
sem apagar grupos do Discord que tenham rotas externas desconhecidas.

Os cartões usam cabeçalho do GBRP, cor por área e campos de protocolo,
situação, responsáveis e provas onde se aplicam. Funções avançadas da
V46.1, como BVG e investimentos, operações empresariais e de facção,
e alguns controles de tickets, ainda não têm paridade completa. Os
registros históricos continuam no MySQL.

O console da Discloud mostra o estado da conexão MySQL, horário de
Brasília, nível, o carregamento dos cogs e o resumo da conexão ao Discord.
Erros em interações, eventos e tarefas aparecem com o contexto da falha;
as respostas de erro das interações incluem um protocolo. O cliente
usa apenas as permissões de Gateway necessárias para comandos, mensagens,
membros e reações.

## Migração

O importador independente em `migration/` grava o `dados.json` integral
no MySQL. Siga as [instruções de importação](migration/README.md).
O snapshot fica em `gbrp_v46_1_snapshot`. O bot usa `gbrp_estado`,
`gbrp_anexos` e `gbrp_backups` para o estado de execução.

## Hospedagem

No app do bot, mantenha a VLAN no mesmo cluster do MySQL e configure
`DISCORD_TOKEN` e `DATABASE_URL` no painel. No Discord Developer
Portal, habilite Server Members Intent e Message Content Intent.

O ZIP do bot usa `main.py`, `python_bot/`, `requirements.txt` e
`discloud.config`. Não inclua `dados.json`, tokens ou a pasta
`migration/` no pacote do bot.

## Testes locais

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s python_bot/tests -v
```

## Falha de resolução do host MySQL

Se o log indicar `Name or service not known`, abra **Banco de dados →
Visão geral → Conexão privada** e compare o campo **Host** com o hostname
em `DATABASE_URL`. Use o valor exato exibido pelo painel. Em seguida,
confirme que o banco está online, que a VLAN está ativa no aplicativo
e que ambos estão no mesmo cluster. Depois de corrigir a variável,
faça rebuild do app. O importador precisa dessa mesma rede privada.

## Snapshot inicial ausente

Se o MySQL responder que `gbrp_v46_1_snapshot` não existe ou que o
snapshot está ausente, execute primeiro o [importador independente](migration/README.md).
Configure a mesma `DATABASE_URL` do bot no app temporário e coloque
o `dados.json` original na raiz do ZIP privado do importador. Assim que
o log indicar “Importação concluída e confirmada byte a byte no MySQL”,
reinicie o bot. Na inicialização, ele copia o snapshot para o estado
de execução, caso ainda não exista um estado ativo.
