# GBRP na Discloud

O pacote do bot usa Node.js 22, a V46.1 e o MySQL gerenciado. Para a
primeira execução, importe o `dados.json` usando o aplicativo separado
em `migration/`. Guarde o arquivo e as credenciais no ambiente privado.

No aplicativo do bot, ative a VLAN no mesmo cluster do banco e configure
`DATABASE_URL` e `DISCORD_TOKEN` nas variáveis da Discloud. O usuário MySQL
precisa de acesso para criar as tabelas e ler e gravar nelas. Na primeira
execução, o bot confere o hash do snapshot importado e cria `gbrp_estado`
a partir dele. Nas próximas execuções, usa o estado atualizado. Mantenha
uma única instância do bot em operação durante a troca de host.

Inclua na raiz do ZIP do bot `bot.js`, `mysql-runtime.js`,
`rg-photo-campaign.js`, `package.json`, `package-lock.json` e
`discloud.config`. O ZIP do bot e o ZIP do importador são aplicativos
separados.

## Atualização dos RGs

- Qualquer membro pode usar `/atualizar rg` com a foto de um RG próprio
  existente no início da campanha. Quando houver dois RGs, selecione o
  personagem. O envio aceita PNG, JPG, GIF e WEBP de até 8 MB.
- O pedido é enviado ao canal privado de revisão de RG já configurado.
  O cargo `1580085792506904596` precisa conseguir ver o canal. Só esse cargo
  pode aprovar ou declinar, com motivo obrigatório em ambas as decisões.
- O prazo para aprovação é 20/12/2026 às 17h de Brasília (20h UTC).
  No prazo, o bot faz um backup no MySQL e exclui da tabela de estado
  somente os RGs da campanha que ainda não foram aprovados, inclusive os
  pedidos pendentes. A exclusão também roda na próxima inicialização se
  o bot estava offline. RGs novos, punições, contas, tickets e mensagens
  do Discord ficam fora da exclusão.
- A campanha começa apenas se o bot subir antes do prazo. A primeira
  execução após o prazo não cria uma campanha retroativa. Uma campanha já
  iniciada encerra normalmente mesmo após reinicialização.

Fotos de RG, arquivos novos de provas e banners de comunicados ficam em
`gbrp_anexos`. Punições e comunicados legados continuam acessíveis sem
os arquivos que faltam. As mensagens antigas podem continuar a exibir
anexos já hospedados pelo Discord.
