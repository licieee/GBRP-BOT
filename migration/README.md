# Importação do dados.json na Discloud

Este aplicativo executa somente a importação. O bot V46.1 continua no
projeto principal. Use um aplicativo temporário separado para a migração.

A tabela InnoDB `gbrp_v46_1_snapshot` guarda, em `payload`, o JSON integral
como bytes e, em `sha256`, o hash do arquivo. Personagens, punições, tickets,
saldos, IDs, histórico e campos desconhecidos são preservados sem conversão.
Depois do commit, o importador reconecta ao MySQL e confere o arquivo byte a
byte. Repetir a operação com o mesmo arquivo é seguro. Se já houver um backup
diferente, a importação é interrompida e o registro existente é preservado.

## Executar

1. No painel da Discloud, confirme que MySQL está online. Na aplicação
   temporária, ative a VLAN e escolha o mesmo cluster do banco. Configure
   `DATABASE_URL` nas variáveis da aplicação com a URL do painel e a credencial
   atual. A conta MySQL precisa de `CREATE`, `INSERT` e `SELECT` para a migração.
2. Monte um ZIP privado com `discloud.config`, `requirements.txt`, `migrar.py`,
   `mysql_store.py`, `snapshot.py` e o seu `dados.json` na raiz. Guarde esse
   ZIP fora do repositório público.
3. Faça o upload na aplicação temporária. Verifique nos logs a mensagem
   “Importação concluída e confirmada byte a byte no MySQL”. O processo encerra
   após executar a verificação. A aplicação fica com reinício automático
   desativado.
4. Se precisar conferir novamente sem gravar, execute
   `python migrar.py --verificar` dentro da VLAN. O comando
   `python migrar.py --validar --arquivo caminho/dados.json` valida o arquivo
   localmente e dispensa o MySQL.

O backup corresponde ao momento em que o arquivo foi exportado. Se o bot
atual continuar ativo, faça uma exportação final no momento da troca. Para
transferir os anexos, copie também as pastas `rg_fotos/`,
`punicoes_provas/` e `comunicados_midias/` do host anterior. O JSON guarda
as referências e os arquivos binários precisam ser copiados separadamente.

[Acesso ao MySQL pela rede privada](https://docs.discloud.com/platform-features/databases.md)
