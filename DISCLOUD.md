# GBRP em Python

O ponto de entrada é `main.py`, com Python 3.12 e discord.py. Os cogs
ficam em `python_bot/cogs/`. Esta versão inclui os comandos de RG, `/atualizar rg`,
`/ssu`, `/votacao`, `/painel whitelist`, `/historico`, `/funcional`
e os subcomandos policiais de consulta, registro, edição, exclusão,
publicação e procurados.

O log de inicialização mostra o carregamento de cada cog, erros com
rastreamento e a lista final de cogs ativos. Como o bot não usa voz,
um aviso sobre PyNaCl pode aparecer sem impedir a inicialização.

A conversão ainda está incompleta. A inicialização sincroniza cada
comando Python nos grupos totalmente implementados. Os comandos antigos
e os grupos com subcomandos ainda pendentes ficam registrados como estão.
Ao executar um comando ainda sem implementação, o Discord exibe uma
mensagem privada explicando a indisponibilidade. A troca de produção
depende da conversão dos demais módulos.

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
