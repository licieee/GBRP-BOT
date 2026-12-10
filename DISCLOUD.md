# GBRP em Python

O ponto de entrada é `main.py`, com Python 3.12 e discord.py. Os cogs
ficam em `python_bot/cogs/`. A aplicação registra os 33 comandos e
subcomandos slash da versão em uso, incluindo os painéis de administração,
banco, documentos, disciplina e tickets. As opções são sincronizadas
sem apagar grupos do Discord que tenham rotas externas desconhecidas.

Os cartões usam cabeçalho do GBRP, cor por área e campos de protocolo,
situação, responsáveis e provas onde se aplicam. Os painéis financeiros
usam Components V2, com extratos anexados e avisos privados.

## Economia RP

- `/banco consultar` abre a conta do personagem, incluindo PIX, multas, rankings,
  aplicações, BVG, criptomoedas e folha. A administração publica ou atualiza
  o painel de abertura por `/painel banco staff`.
- `/empresa banco` reúne as empresas autorizadas. Proprietários gerenciam
  membros, PIX e pedidos de dividendos. No cadastro, selecione o titular
  pelo perfil do Discord e informe o nome e o setor da empresa. Empresas
  novas usam o limite e a manutenção padrão. `/faccao consultar` usa créditos
  separados, vinculados a eventos RP, com processamento no MySQL. Em
  **Lavagem RP**, escolha pelo nome uma empresa ativa da qual você seja
  titular ou membro e informe o valor da conversão.
- Em `/painel banco staff`, **Pagar assalto RP** aceita um ou mais participantes
  com cargo de facção. No Assalto RP, o painel divide o total entre os
  participantes quando houver mais de um. No Evento RP, cada participante
  recebe o valor informado. A confirmação mostra os valores por personagem
  e o protocolo é gerado automaticamente.
- Em **Adicionar dinheiro**, escolha os perfis ou uma empresa pelo nome.
  Cada personagem recebe o valor informado. Créditos para empresas entram
  diretamente no caixa empresarial.
- `/judicial processos` controla autorizações. A inteligência financeira em `/painel policiais` exige
  autorização vigente, com corporação, conta e período delimitados.
- `/cassino` oferece partidas gratuitas com pontos separados do patrimônio.
  O painel administrativo controla a disponibilidade do cassino e dos jogos.
- A atualização é automática sobre o estado ativo do MySQL e salva um backup
  antes de vincular registros legados às contas atuais. Os ciclos financeiros
  usam horário de Brasília. As cotações operam independentemente de SSU.

### Investimentos

Em `/banco consultar → Investimentos`, o patrimônio inclui o saldo bancário,
as ações, as aplicações atualizadas e as criptomoedas do personagem. O painel
separa resultado realizado da valorização ainda em carteira. Use **Minhas
ordens** para cadastrar ou cancelar ordens limitadas de 1 dia, 7 dias ou até
cancelar. A confirmação reserva saldo ou ações. O processamento usa o preço
e a prioridade do livro e a liquidez existente do caixa BVG. Ordens legadas
mantêm consulta, cancelamento, expiração e as reservas anteriores.

A BVG atualiza a cotação a cada cinco minutos com chances de 55% de alta,
40% de queda e 5% de estabilidade, limitadas pela janela móvel de 30 minutos.
Criptomoedas usam 57% de alta, 38% de queda e 5% de estabilidade. As taxas
já gravadas continuam em uso. A taxa padrão de compra e venda de cripto é
0,50%. Transferências só cobram taxa se a staff configurar `TRANSF`.

Aplicações conservam a taxa contratada. Dividendos de empresas podem ser
agendados em horário de Brasília após aprovação e gravam a posição da data-base.
A configuração de novos dividendos automáticos aceita ciclo diário ou semanal.
Os ciclos semanais existentes conservam seu intervalo.

O painel administrativo permite configurar os canais de abertura, bolsa,
auditoria e inteligência. Mantenha auditoria e inteligência restritos aos
cargos autorizados. Confirme as permissões de visualização e publicação
do bot nesses canais e as permissões do comando `/painel` nas integrações
do servidor. Use `.env.example` como referência para as variáveis da
Discloud.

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

O comando `$ler`, exclusivo do DEV, usa o Tesseract para transcrever
imagens anexadas ou enviadas em mensagens respondidas. O rebuild instala
o motor pelo pacote Python binário `tesserocr` de `requirements.txt`.
Mantenha os modelos
em português e inglês dentro de `python_bot/ocr_data/`.
Os arquivos vêm do [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0),
sob a licença Apache 2.0 incluída nessa pasta.

## Testes locais

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s python_bot/tests -v
```

## Falha de resolução do host MySQL

Na inicialização, o bot faz até cinco tentativas de conexão com o MySQL
se houver falha de rede. As próximas tentativas aparecem no log.

Se o log continuar indicando `Não foi possível resolver o host MySQL`,
abra **Banco de dados → Visão geral → Conexão privada** e compare o campo **Host** com o hostname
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

## Polícia e carteiras de facção

Use `/painel policiais` para abrir a central privada em Components V2.
O painel reúne histórico, registro, edição, exclusão, sincronização de
publicações, procurados e inteligência financeira. Nas operações por
cidadão, selecione o membro e o RG. Os seletores mostram o tipo, a data
e o motivo do registro.
A exclusão exige justificativa e confirmação. As permissões policiais
e autorizações financeiras permanecem vinculadas aos cargos configurados.

Em `/faccao consultar`, cada membro autorizado acessa suas próprias
carteiras. O histórico e o acompanhamento das operações pertencem ao
personagem selecionado. A listagem administrativa fica em
**/painel banco staff → Carteiras de facção**.

Os painéis usam o MySQL ativo da Discloud. A atualização preserva os
IDs internos e os vínculos existentes de publicação, sem exigir nova
importação do snapshot.

## Sessão e votação

Use `/sessao` para abrir e apurar a votação, iniciar ou fechar a sessão.
Ao abrir a votação ou iniciar a sessão, o aviso público usa o cargo
**Server Start Up** (`1529664318591865042`). O encerramento sai sem menções.

No início do bot, procure `[SESSÃO] Notificações de votação e abertura configuradas`
para identificar esta versão. Se o cargo não puder ser mencionado no canal, o bot
registra o motivo no console da Discloud. Um membro com esse cargo pode receber a
notificação mesmo quando a menção é somente ao cargo.

## Central de Documentos

A Central de Documentos é publicada no canal `1580073283049492572`
após a atualização. Em fórum, ela fica em um tópico próprio. Em canal
de texto, o bot fixa a mensagem. Se houver uma publicação anterior, o
bot aponta a mensagem antiga para o novo painel.
`/painel documentos` abre ou atualiza a mesma publicação.

O fórum de portes (`1530972670764777582`) recebe os registros RP novos
e antigos. Os tópicos individuais de portes e funcionais usam o nome
do personagem. O cartão conserva o protocolo, e mudanças de situação
atualizam a publicação vinculada. O bot mantém um índice separado para
portes e reconhece os próprios tópicos antigos pelo protocolo.
Em canais compartilhados, o nome do canal permanece como está.

Somente o cargo **Alto Comando** (`1531391318914240664`) pode usar o
comando, os botões e os formulários da Central. A visibilidade da
mensagem principal acompanha as permissões do canal. Os dados do
personagem aparecem nas respostas privadas. O botão **Instruções**
explica todas as etapas.

- **Emitir porte** seleciona o titular e o RG aprovado e pede validade,
  fundamentação RP e os modelos autorizados. Escolha Colt M1911, Beretta M9
  ou os dois no mesmo porte. Os modelos selecionados aparecem no fórum de portes.
- **Cadastrar** registra o vínculo entre a instituição e o personagem.
  **Emitir funcional** confirma a emissão pelo painel. A emissão automática
  já existente continua disponível quando o bot sincroniza o vínculo.
- **Gerenciar documentos** oferece as ações válidas para cada documento.
  **Consultar cadastros** mostra os documentos e os vínculos do membro.
  **Atualizar** recarrega a mensagem fixa.

## Comunicados oficiais

Use `/comunicado criar canal:#comunicados` e, se quiser, anexe um banner
PNG, JPG, GIF ou WEBP de até 8 MB. O editor privado permite configurar
título, texto, seções, divisores, botões, banner, cor e rodapé. Use
**Pré-visualizar** para conferir a mensagem sem disparar menções. A
publicação exige confirmação e só dispara a menção escolhida no editor.

O rascunho expira após 30 minutos sem atividade ou ao reiniciar o bot.
Os comunicados publicados e seus banners anexados ficam no MySQL.
O Discord limita a URL de cada botão a 512 caracteres. O campo de URL
HTTPS do banner aceita até 1.900 caracteres.

## Cartões de RG

O cadastro, as consultas, a revisão e as publicações de RG usam embeds
tradicionais. Ao editar um RG publicado em Components V2 ou aprovar sua
nova foto, o bot publica a ficha clássica no mesmo canal e atualiza o
vínculo do cadastro. A mensagem anterior aponta para a ficha atual.

Execute `/atualizar rg` no servidor e selecione o personagem. O comando
confirma em uma resposta privada e envia as instruções na DM. Envie uma
única foto anexada na DM do bot, sem texto, em até 10 minutos. Se a DM
estiver fechada, libere as mensagens diretas do servidor e repita o comando.
Se estiver enviando provas de punição na mesma DM, use **Responder** na
mensagem de atualização do RG. A foto vai para o canal privado de revisão.
Os eventos de envio e falhas de validação aparecem com o prefixo
`[RG FOTO]` no console da Discloud.

Os cargos de administração e moderação informados para o GBRP podem
usar as ações de painel, edição, verificação e revisão do módulo.
A revisão continua no canal privado configurado. A exclusão mantém
os cargos já autorizados. Se os comandos de staff ficarem ocultos,
confira suas permissões em **Configurações do servidor → Integrações**.

## Provas de punições

Em `/painel punicao`, escolha o membro e o tipo de punição e preencha o
formulário. O bot abre uma DM para receber links e anexos em uma ou mais
mensagens. A staff tem 10 minutos para usar **Revisar provas** e
**Confirmar e publicar**. Cada registro aceita até oito provas. O envio pode
incluir fotos, vídeos, áudios e documentos nos tamanhos que o Discord aceita na DM.

O bot confere o cargo da staff ao confirmar e salva os anexos no MySQL
junto com o registro. Se os arquivos excederem o limite de publicação no canal,
a staff pode acessar a prova por **Baixar prova do MySQL** no histórico
disciplinar. Quando um arquivo não cabe em uma resposta, o botão de download
envia as partes numeradas em mensagens privadas. Junte as partes em modo binário,
na ordem numérica, para recuperar o arquivo original. Se as mensagens diretas
estiverem desativadas, habilite-as para o servidor e abra a punição novamente.

## Fechamento de tickets

A staff pode fechar pelo próprio ticket. O comando `/painel ticket`
permite aos fundadores e ao DEV escolher qualquer ticket aberto e
informar o motivo. Se houver permissões personalizadas para o comando
`/painel` nas integrações do servidor, permita também o acesso ao DEV e
ao cargo dos fundadores no Discord.

A contagem de 5 segundos começa quando o aviso é enviado. O bot salva
a transcrição no canal privado `1579370630804017212` antes de excluir o
canal. Se o arquivamento falhar, o canal fica preservado e a fila tenta
novamente. O histórico do ticket continua no MySQL, incluindo o motivo
e o responsável.
