/**
 * GRAMADO BRASIL ROLEPLAY • NODE.JS 22
 * Conversão de bot.py (Python discord.py) para discord.js 14.
 * Sistemas: whitelist, RG/CPF do RP, polícia, SSU, votações, painel admin.
 * NÃO cole o token aqui! Configure DISCORD_TOKEN no painel ou .env privado.
 * Para rodar: npm install && node bot.js
 * Persiste estado, anexos e backups no MySQL (DATABASE_URL).
 * As seções abaixo substituem os antigos módulos src/*.js.
 */
'use strict';
const __externalRequire = require;
const G41='1517613922054701208';
const INST41=Object.freeze({PC:['1529990606506692678','Polícia Civil (PCRS)'],BM:['1529988637956112574','Brigada Militar (BMRS)'],PRF:['1529990696256405656','Polícia Rodoviária Federal'],PF:['1529990770491392091','Polícia Federal'],SAMU:['1531419369781985290','SAMU'],CBMRS:['1531418087805550723','Corpo de Bombeiros Militar (CBMRS)'],DC:['1531489479615840337','Defesa Civil'],MP:['1529990806918795394','Ministério Público Estadual'],MPF:['1532089609121566791','Ministério Público Federal'],GOV:["1531423803408912405", "Governo Estadual — Governador", "Governador"],VGOV:["1531424864072761364", "Governo Estadual — Vice-governador", "Vice-governador"],MGOV:["1531426372583559208", "Governo Estadual — Membro do Governo", "Membro do Governo"],PREF:["1531424418436354048", "Prefeitura Municipal — Prefeito", "Prefeito"],VPREF:["1531425933729337364", "Prefeitura Municipal — Vice-prefeito", "Vice-prefeito"],MPREF:["1531426831817900162", "Prefeitura Municipal — Membro da Prefeitura", "Membro da Prefeitura"],DEPEST:["1531417189729435758", "Assembleia Legislativa — Deputado Estadual", "Deputado Estadual"],PTJ:["1531420294474891264", "Tribunal de Justiça — Presidente do Tribunal de Justiça", "Presidente do Tribunal de Justiça"],VTJ:["1531420673233260686", "Tribunal de Justiça — Vice-presidente do Tribunal de Justiça", "Vice-presidente do Tribunal de Justiça"],DESEMB:["1531421767950930041", "Tribunal de Justiça — Desembargador", "Desembargador"],JUIZ:["1531421996473385091", "Tribunal de Justiça — Juiz", "Juiz"],POAB:["1531422462976463078", "OAB — Presidente da OAB", "Presidente da OAB"],VOAB:["1531422798147223562", "OAB — Vice-presidente da OAB", "Vice-presidente da OAB"],ADV:["1531421181964451951", "OAB — Advogado", "Advogado"],DP:["1531876225122045962", "Defensoria Pública — Defensor público", "Defensor público"]});
const ALTO41='1531391318914240664', EMP41='1531416178793381929', FAC41='1531416010328899755';
const roles41=m=>m?.roles?.cache?[...m.roles.cache.keys()]:Array.isArray(m?.roles)?m.roles:[];
const staff41=i=>i.guildId===G41&&(__load('disciplina').pode(i)||__load('util').isStaff(i)||__load('economia').adm(i));
const enterprise41=i=>i.guildId===G41&&(staff41(i)||roles41(i.member).includes(EMP41));
const faction41=i=>i.guildId===G41&&(staff41(i)||roles41(i.member).includes(FAC41));
const economyGate41=(i,k)=>{if(/^(?:facrefresh|fahist|facinstrucoes|lavar|lavarstatus|lavarform|choosewashcompany|choosewashsteps)(?::|$)/.test(k)&&!faction41(i))throw Error('Acesso exclusivo a faccionados registrados e staff.');if(/^(?:empresaAtualizar|empix|empixform|divpedido|divpedidoform|managemembers|pickmembercompany|companyaddmembers|companyremovemembers|companyops|companyreports|choosecompanyreport|companyreport|choosecompanyops|pickcompanyops|companymemberadd|companymemberremove|companymembers|memberaddselect|memberremoveselect|choosecompanyhistory)(?::|$)/.test(k)&&!enterprise41(i))throw Error('Acesso exclusivo a empresários e staff.');};

const __embeddedFactories = Object.create(null);
const __embeddedCache = Object.create(null);
function __load(name) {
    if (name.startsWith('./src/'))
        name = name.slice(6);
    else if (name.startsWith('./'))
        name = name.slice(2);
    else if (!__embeddedFactories[name])
        return __externalRequire(name);
    name = name.replace(/\.js$/, '');
    const factory = __embeddedFactories[name];
    if (!factory)
        throw new Error('Módulo interno ausente: ' + name);
    if (__embeddedCache[name])
        return __embeddedCache[name].exports;
    const module = { exports: {} };
    __embeddedCache[name] = module;
    try {
        factory(module, module.exports, __load);
    }
    catch (err) {
        delete __embeddedCache[name];
        throw err;
    }
    return module.exports;
}
// V38: identidade persistente de personagem, sem alterar chaves históricas do primeiro RG.
const p38IsSecond=key=>/^99\d{20}$/.test(String(key));
const p38Owner=key=>p38IsSecond(key)?String(key).slice(2).replace(/^0+(?=\d)/,''):String(key);
const p38Slot=key=>p38IsSecond(key)?2:1;
function p38Key(owner,slot){owner=String(owner);if(!/^\d{15,20}$/.test(owner)||BigInt(owner)>18446744073709551615n||BigInt(owner)===0n||![1,2].includes(slot))throw Error('Personagem inválido.');return slot===1?owner:'99'+owner.padStart(20,'0');}
const p38Keys=owner=>[p38Key(p38Owner(owner),1),p38Key(p38Owner(owner),2)];
const p38Mention=key=>`<@${p38Owner(key)}>${p38IsSecond(key)?' (personagem 2)':''}`;
function p38Approved(r){return !!r?.numero&&(r.status||'aprovado')==='aprovado'&&!r.excluindoV38;}
function p38Option(o){return o.setName('personagem').setDescription('Qual RG do jogador?').addChoices({name:'Personagem 1',value:1},{name:'Personagem 2',value:2});}
function p38Target(i,person,kind='rg'){
 if(!person?.id)throw Error('Selecione um jogador.');const d=__load('store').read(),keys=p38Keys(person.id),exists=k=>kind==='banco'?!!d.economia?.contas?.[k]?.numero:!!d.rgs[k];
 const slot=i.options.getInteger('personagem',false);if(slot!=null)return p38Key(person.id,slot);
 const found=keys.filter(exists);if(found.length>1)throw Error('Este jogador possui dois personagens. Selecione personagem: 1 ou 2 no comando.');return found[0]||keys[0];
}
function p38ScopedPayload(payload,prefix){
 if(!payload||typeof payload!=='object')return payload;
 const walk=node=>{const raw=typeof node?.toJSON==='function'?node.toJSON():node;const out={...raw};
  if(typeof out.custom_id==='string'&&out.type!==4){if(!out.custom_id.startsWith(prefix))out.custom_id=prefix+out.custom_id;if(out.custom_id.length>100)throw Error('Identificador de painel excede o limite do Discord.');}
  if(Array.isArray(out.components))out.components=out.components.map(walk);if(out.accessory)out.accessory=walk(out.accessory);return out;};
 return Array.isArray(payload.components)?{...payload,components:payload.components.map(walk)}:payload;
}
function p38Scope(i,key,prefix,customId=i.customId){
 const real=i.p38Real||i,owner=p38Owner(key);if(real.user.id!==owner)throw Error('Este personagem não pertence a você.');
 const user=new Proxy(real.user,{get(t,k){if(k==='id')return key;const v=Reflect.get(t,k,t);return typeof v==='function'?v.bind(t):v;}});
 return new Proxy(real,{get(t,k){if(k==='user')return user;if(k==='customId')return customId;if(k==='p38Real')return real;if(k==='p38Slot')return p38Slot(key);if(k==='p38Prefix')return prefix;
  if(['reply','followUp','editReply','update'].includes(k))return payload=>t[k](p38ScopedPayload(payload,prefix));
  if(k==='showModal')return modal=>{const m=modal.toJSON();m.custom_id=prefix+m.custom_id;if(m.custom_id.length>100)throw Error('Identificador de formulário excede o limite.');return t.showModal(m);};
  const v=Reflect.get(t,k,t);return typeof v==='function'?v.bind(t):v;}});
}
function p38BankScope(i,key,account){if(!account?.numero||!/^\w{1,20}$/.test(account.numero))throw Error('Conta indisponível.');return p38Scope(i,key,`p38b${p38Slot(key)}:${account.numero}:`);}

// =============================================================
// SEÇÃO INTERNA: CONFIG (antigo src/config.js)
// =============================================================
__embeddedFactories['config'] = function (module, exports, require) {
    'use strict';
    // Todos os Snowflakes Discord são strings: Number não preserva seus 18-20 dígitos.
    module.exports = Object.freeze({
        STAFF_CHANNEL_ID: '1571353463189803230', PAINEL_CHANNEL_ID: '0',
        WHITELIST_ROLE_ID: '1529601068307316848', UNVERIFIED_ROLE_ID: '1530628222423793818',
        STAFF_ROLE_IDS: ['1531410607939649568', '1531410769223221289'],
        RG_STAFF_CHANNEL_ID: '1571649921184956446', RG_CANAL_ID: '1571661647414694089',
        POLICIAL_ROLE_IDS: { PC: '1529990606506692678', BM: '1529988637956112574', PRF: '1529990696256405656', PF: '1529990770491392091' },
        CANAL_MULTAS_ID: '1572027842177405228', CANAL_PRISOES_ID: '1572027860955439175',
        CANAL_LOGS_POLICIA_ID: '1572047204246356028',
        ADMIN_ROLE_LEVELS: { '1517622790620975285': 5, '1530234859812032532': 5, '1529614704891138129': 4, '1529986893121454211': 4, '1570077425440923699': 3, '1529987798470492160': 3, '1530234582639841330': 2 },
        SSU_CHANNEL_ID: '1529610933620572181', VOTACAO_CHANNEL_ID: '1529610694084006079', PING_SSU_ROLE_ID: '1529664318591865042',
        NOME_SERVIDOR: 'Gramado Brasil Roleplay', BANNER_ARQUIVO: 'banner.png', PRAZO_RESPOSTA: '48 horas', PRAZO_FORM_HORAS: 24,
        COOLDOWN_NEGADO_HORAS: 24, EMOJI_BRASAO: '<:Brasao_Gramado:1529637381215490058>', CODIGO_ERLC: 'RPGB',
        HORARIOS_PADRAO: ['13:00', '17:30', '18:30'], VOTACAO_MANUAL_MINUTOS: 30, EMOJIS_VOTO: ['🥇', '🥈', '🥉'], EMPATE_REGRA: 'informar',
        RASCUNHO_VALIDADE_HORAS: 24, BACKUPS_MANTER: 30, RETENTATIVA_SEGUNDOS: 300,
        TIPOS_SANGUINEOS: ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
        TIPOS_POLICIAIS: { bo: 'Boletim de ocorrência', multa: 'Multa', prisao: 'Prisão', mandado: 'Mandado', antecedente: 'Antecedente', procurado: 'Procurado' },
        PERGUNTAS: [
            ['Usuário do Roblox', 'Qual é o seu **usuário do Roblox**?', 50],
            ['Idade', 'Qual é a sua **idade**?', 20],
            ['Experiência com roleplay', 'Qual é a sua **experiência com roleplay**?\nHá quanto tempo joga ERLC ou outros jogos de RP? Em quais servidores já esteve?', 400],
            ['Função na cidade', 'Qual **função** você quer exercer na cidade?\nCivil, polícia, bombeiro, paramédico... e por quê?', 300],
            ['Por que quer entrar', '**Por que você quer entrar** no nosso servidor?', 450],
            ['Regra importante', '**Cite uma regra importante** do servidor.\nDiga qual regra e explique por que ela é importante.', 400],
            ['RDM e VDM', '**O que são RDM e VDM?**\nExplique com as suas palavras.', 400],
            ['Abordagem policial', '**Você é abordado pela polícia. O que faz?**\nDescreva como agiria em um roleplay de abordagem policial.', 500],
            ['Acidente', '**Você presencia um acidente. O que faz?**\nDescreva, passo a passo, como agiria no roleplay.', 500],
            ['Quebra de regras', '**Você viu alguém quebrando as regras. Como age?**\nExplique o que faria dentro e fora do jogo.', 450]
        ]
    });
};
// =============================================================
// SEÇÃO INTERNA: STORE (antigo src/store.js)
// =============================================================
__embeddedFactories['store'] = function (module, exports, require) {
    'use strict';
    const fs = require('node:fs');
    const path = require('node:path');
    const JSONbig = require('json-bigint')({ storeAsString: true, strict: true });
    const BASE = path.resolve(__dirname), DATA = path.join(BASE, 'dados.json');
    const BACKUP = DATA + '.bak';
    const SHAPE = { pendentes: {}, negados: {}, sessoes: {}, rgs: {}, rg_pendentes: {}, rascunhos: {}, ssu: {}, votacao: {}, falhas: [], policial: {}, admin_paineis: {}, punicoes: {}, disciplina: {}, documentos: {} };
    function normalize(d) {
        if (!d || Array.isArray(d) || typeof d !== 'object')
            throw Error('Dados inválidos: a raiz não é um objeto');
        for (const [key, val] of Object.entries(SHAPE)) {
            if (d[key] === undefined)
                d[key] = Array.isArray(val) ? [] : {};
            if (!d[key] || typeof d[key] !== 'object' || Array.isArray(d[key]) !== Array.isArray(val))
                throw Error(`Dados inválidos em ${key}`);
        }
        let p = d.policial;
        if (p.registros === undefined)
            p.registros = {};
        if (!p.registros || Array.isArray(p.registros) || typeof p.registros !== 'object')
            throw Error('policial.registros inválido');
        for (const k of ['exclusoes_pendentes', 'logs_pendentes']) {
            if (p[k] === undefined)
                p[k] = [];
            if (!Array.isArray(p[k]))
                throw Error(`policial.${k} inválido`);
        }
        if (p.proximo_id === undefined)
            p.proximo_id = 0;
        if (!Number.isSafeInteger(p.proximo_id) || p.proximo_id < 0)
            throw Error('policial.proximo_id inválido');
        if (d.ssu.estado === undefined)
            d.ssu.estado = null;
        if (d.ssu.mensagem_id === undefined)
            d.ssu.mensagem_id = null;
        if (!Array.isArray(d.ssu.antigos))
            d.ssu.antigos = [];
        if (d.votacao.atual === undefined)
            d.votacao.atual = null;
        // Semelhante ao bot Python: não restaura agendas automáticas antigas.
        d.votacao.agendado = null;
        delete d.votacao.auto_ligada;
        delete d.votacao.ultimo_auto;
        return d;
    }
    function parseFile(p) { return normalize(JSONbig.parse(fs.readFileSync(p, 'utf8'))); }
    let runtime, mysqlText;
    function startMysql() {
        if (!process.env.DATABASE_URL)
            throw Error('Configure DATABASE_URL para iniciar o bot.');
        runtime = __externalRequire('./mysql-runtime');
        mysqlText = runtime.start();
        read(); // Valida o estado antes de registrar comandos.
    }
    function read() {
        if (runtime) return normalize(JSONbig.parse(mysqlText));
        try {
            return parseFile(DATA);
        }
        catch (e) {
            if (e.code !== 'ENOENT') {
                if (e.code === 'EACCES' || e.code === 'EIO')
                    throw Error('Não consegui ler dados.json: ' + e.message);
                const damaged = DATA + '.corrompido-' + Date.now();
                try {
                    fs.copyFileSync(DATA, damaged);
                }
                catch (err) {
                    console.error('Falha ao preservar arquivo danificado:', err);
                }
                console.error('AVISO: dados.json inválido; cópia preservada em', damaged);
            }
            try {
                console.warn('Usando backup de dados.json');
                return parseFile(BACKUP);
            }
            catch (backupErr) {
                if (e.code === 'ENOENT' && backupErr.code === 'ENOENT')
                    return normalize({});
                throw Error('Dados JSON inválidos, sem backup utilizável. Inicialização impedida para proteger registros.');
            }
        }
    }
    function write(data) {
        normalize(data);
        const text = JSONbig.stringify(data, null, 2);
        normalize(JSONbig.parse(text)); // garante que o que será gravado é legível
        if (runtime) {
            runtime.request('write', text);
            mysqlText = text;
            return;
        }
        if (fs.existsSync(DATA)) {
            try {
                parseFile(DATA);
                fs.copyFileSync(DATA, BACKUP);
            }
            catch (e) {
                console.warn('Backup pré-gravação não atualizado:', e.message);
            }
        }
        const tmp = DATA + '.tmp';
        try {
            fs.writeFileSync(tmp, text, { encoding: 'utf8', flag: 'w' });
            fs.renameSync(tmp, DATA);
        }
        catch (e) {
            throw Error('Falha ao gravar dados.json (registro preservado): ' + e.message);
        }
    }
    function update(mutator) { const data = read(); const value = mutator(data); write(data); return value; }
    function backup(reason = 'manual') {
        if (runtime) return runtime.request('backup', reason.replace(/[^a-z0-9_-]/gi, '').slice(0, 30));
        if (!fs.existsSync(DATA))
            return;
        try {
            const dir = path.join(BASE, 'backups');
            fs.mkdirSync(dir, { recursive: true });
            const dt = new Date();
            const stamp = dt.toISOString().replace(/[-:T]/g, '').slice(0, 14);
            const safe = reason.replace(/[^a-z0-9_-]/gi, '').slice(0, 30);
            fs.copyFileSync(DATA, path.join(dir, `dados_${stamp}_${safe}.json`));
            const files = fs.readdirSync(dir).filter(f => f.startsWith('dados_') && f.endsWith('.json')).sort();
            for (const f of files.slice(0, -30))
                fs.unlinkSync(path.join(dir, f));
        }
        catch (e) {
            console.warn('Backup datado falhou:', e.message);
        }
    }
    function failure(type, target, detail) { console.error(`[falha:${type}] alvo=${target} ${detail}`); try {
        update(d => { d.falhas.push({ quando: Date.now() / 1000, tipo: type, alvo: String(target), detalhe: String(detail).slice(0, 500) }); d.falhas = d.falhas.slice(-50); });
    }
    catch (e) {
        console.error('Falha ao salvar erro:', e.message);
    } }
    function saveAttachment(id, content) {
        if (runtime) return runtime.request('saveAttachment', id, content);
        update(d => { (d.anexos ??= {})[id] = content.toString('base64'); });
    }
    function readAttachment(id) {
        if (!id) return null;
        const content = runtime ? runtime.request('readAttachment', id) : read().anexos?.[id];
        return content == null ? null : Buffer.from(content, typeof content === 'string' ? 'base64' : undefined);
    }
    function removeAttachment(id) {
        if (!id) return;
        try {
            if (runtime) runtime.request('removeAttachment', id);
            else update(d => { if (d.anexos) delete d.anexos[id]; });
        } catch (error) { console.warn('[anexos] Falha ao limpar anexo:', error.message); }
    }
    function exportState() {
        return Buffer.from(runtime ? mysqlText : JSONbig.stringify(read(), null, 2));
    }
    module.exports = { BASE, DATA, BACKUP, read, write, update, backup, failure, normalize,
        startMysql, saveAttachment, readAttachment, removeAttachment, exportState };
};
// =============================================================
// SEÇÃO INTERNA: UTIL (antigo src/util.js)
// =============================================================
__embeddedFactories['util'] = function (module, exports, require) {
    'use strict';
    const { EmbedBuilder, ActionRowBuilder, ButtonBuilder, ButtonStyle, ModalBuilder, TextInputBuilder, TextInputStyle, MessageFlags, PermissionFlagsBits } = require('discord.js');
    const { promises: dns } = require('node:dns');
    const http = require('node:http'), https = require('node:https'), net = require('node:net');
    const cfg = require('./config');
    const { read } = require('./store');
    const EP = MessageFlags.Ephemeral;
    function embed(title, description = '', color = 0x5865F2) { const e = new EmbedBuilder().setColor(color); if (title)
        e.setTitle(title); if (description)
        e.setDescription(description); return e; }
    function field(e, name, value, inline = false) { return e.addFields({ name: String(name).slice(0, 256), value: String(value || '—').slice(0, 1024), inline }); }
    function row(...buttons) { return new ActionRowBuilder().addComponents(...buttons); }
    function button(id, label, style = ButtonStyle.Primary, emoji) { let b = new ButtonBuilder().setCustomId(id).setLabel(label).setStyle(style); if (emoji)
        b.setEmoji(emoji); return b; }
    function modal(id, title, inputs) { const m = new ModalBuilder().setCustomId(id).setTitle(title.slice(0, 45)); for (const [key, label, opts = {}] of inputs) {
        const t = new TextInputBuilder().setCustomId(key).setLabel(label.slice(0, 45)).setStyle(opts.long ? TextInputStyle.Paragraph : TextInputStyle.Short).setRequired(opts.required !== false);
        if (opts.min)
            t.setMinLength(opts.min);
        if (opts.max)
            t.setMaxLength(opts.max);
        if (opts.placeholder)
            t.setPlaceholder(opts.placeholder);
        if (opts.value != null)
            t.setValue(String(opts.value).slice(0, opts.max || 4000));
        m.addComponents(new ActionRowBuilder().addComponents(t));
    } return m; }
    function uploadModal(id,title,inputs,key,label,required,max){
        const raw=modal(id,title,inputs).toJSON();
        raw.components=raw.components.map(row=>{const {label,...component}=row.components[0];return {type:18,label,component};});
        raw.components.push({type:18,label,component:{type:19,custom_id:key,min_values:required?1:0,max_values:max,required}});
        return {toJSON:()=>raw};
    }
    function uploaded(i,key){
        if(typeof i.fields.getUploadedFiles!=='function')throw Error('Atualize discord.js para 14.25.1 ou superior para enviar anexos.');
        return [...(i.fields.getUploadedFiles(key,false)?.values()||[])];
    }
    async function downloadUpload(a,max=8*1024*1024){
        const url=new URL(a.url);
        if(url.protocol!=='https:'||!['cdn.discordapp.com','media.discordapp.net'].includes(url.hostname)||!/^\/(?:ephemeral-)?attachments\//.test(url.pathname)||url.username||url.password||url.port)throw Error('Anexo inválido.');
        if(!Number.isSafeInteger(a.size)||a.size<=0||a.size>max)throw Error('Arquivo excede o limite permitido.');
        const res=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(20000)});
        if(!res.ok)throw Error('Não foi possível baixar o anexo. Envie novamente.');
        const chunks=[];let size=0;
        for await(const chunk of res.body){size+=chunk.length;if(size>max)throw Error('Arquivo excede o limite permitido.');chunks.push(Buffer.from(chunk));}
        if(size!==a.size)throw Error('Anexo incompleto. Envie novamente.');
        return Buffer.concat(chunks);
    }
    function value(i, k) { return i.fields.getTextInputValue(k).trim(); }
    function memberRoles(i) { const r = i.member?.roles; if (!r)
        return []; if (r.cache)
        return [...r.cache.keys()]; if (Array.isArray(r))
        return r; if (Array.isArray(r.roles))
        return r.roles; return []; }
    function hasRole(i, id) { return memberRoles(i).includes(String(id)); }
    function isStaff(i) { const r = memberRoles(i); return r.some(id => cfg.STAFF_ROLE_IDS.includes(id) || cfg.ADMIN_ROLE_LEVELS[id]); }
    function isPolice(i) { const r = memberRoles(i); return r.some(id => Object.values(cfg.POLICIAL_ROLE_IDS).includes(id)); }
    function adminLevel(i) { return Math.max(0, ...memberRoles(i).map(id => cfg.ADMIN_ROLE_LEVELS[id] || 0)); }
    function requireAccess(i, type, level = 2) { return !!i.guildId && (type === 'staff' ? isStaff(i) : type === 'police' ? isPolice(i) : adminLevel(i) >= level); }
    const accessText = { staff: 'Só a staff pode usar este recurso.', police: '⛔ Apenas PC, BM, PRF ou PF podem usar este sistema.', admin: '⛔ Você não tem autorização para usar esta parte do painel administrativo.' };
    async function deny(i, type) { return reply(i, accessText[type]); }
    async function reply(i, contentOrOptions, ephemeral = true) { let p = typeof contentOrOptions === 'string' ? { content: contentOrOptions } : contentOrOptions; p = { ...p }; if (ephemeral)
        p.flags = EP; if (i.deferred || i.replied) {
        return i.followUp(p);
    } return i.reply(p); }
    async function defer(i, ephemeral = true) { if (!i.deferred && !i.replied)
        await i.deferReply(ephemeral ? { flags: EP } : {}); }
    async function respond(i, p, ephemeral = true) { const opts = typeof p === 'string' ? { content: p } : p; if (i.deferred)
        return i.editReply(opts); return reply(i, opts, ephemeral); }
    async function channel(client, id) { try {
        const c = client.channels.cache.get(String(id)) || await client.channels.fetch(String(id));
        if (!c?.isTextBased() || !c.send)
            throw Error('Canal não é de texto');
        return c;
    }
    catch (e) {
        throw Error(`Não consegui acessar canal ${id}: ${e.message}`);
    } }
    function isPublic(ch) { const p = ch.permissionsFor(ch.guild.roles.everyone); return !!p?.has(PermissionFlagsBits.ViewChannel); }
    function link(gid, cid, mid) { return `https://discord.com/channels/${gid}/${cid}/${mid}`; }
    function footId(msg) { let txt = msg.embeds?.[0]?.footer?.text || ''; return txt.match(/ID:\s*(\d{15,22})/)?.[1] || null; }
    async function fetchMember(guild, id) { return guild.members.fetch(String(id)); }
    async function dm(client, id, contentOrOptions) { try {
        const u = await client.users.fetch(p38Owner(id));
        const notice=p38IsSecond(id)?(typeof contentOrOptions==='string'?`**Personagem 2**\n${contentOrOptions}`:{...contentOrOptions,content:('**Personagem 2**\n'+(contentOrOptions.content||'')).trim()}):contentOrOptions;
        // Components V2 não pode combinar content com componentes.
        if(p38IsSecond(id)&&typeof notice==='object'&&(Number(notice.flags||0)&32768)){delete notice.content;notice.components=[{type:10,content:'**Personagem 2**'},...(notice.components||[])];}
        await u.send(notice);
        return true;
    }
    catch (e) {
        console.warn('DM falhou:', id, e.message);
        return false;
    } }
    async function fetchMsg(client, cid, mid) { const c = await channel(client, cid); return c.messages.fetch(String(mid)); }
    function now() { return Date.now() / 1000; }
    const locks = new Set();
    async function locked(key, fn) { if (locks.has(key))
        throw Error('Esta solicitação já está sendo processada. Tente novamente.'); locks.add(key); try {
        return await fn();
    }
    finally {
        locks.delete(key);
    } }
    function sanitizeErr(e) { if (e?.code === 10062 || e?.rawError?.code === 10062)
        return 'Interação expirada no Discord; tente novamente.'; return (e?.message || String(e)).slice(0, 450); }
    async function handleError(i, e) { console.error('Erro na interação:', i.commandName || i.customId, e); try {
        if (i.isAutocomplete())
            return await i.respond([]);
        if (i.deferred)
            await i.editReply({ content: '⚠️ ' + sanitizeErr(e), components: [] });
        else if (!i.replied)
            await reply(i, '⚠️ ' + sanitizeErr(e));
    }
    catch (x) {
        console.warn('Falha ao avisar erro:', x.message);
    } }
    function inputDate(t) { const m = String(t || '').trim().match(/^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})$/); if (!m)
        return null; const day = +m[1], month = +m[2], year = +m[3], d = new Date(Date.UTC(year, month - 1, day)); if (year < 1900 || d.getUTCFullYear() !== year || d.getUTCMonth() !== month - 1 || d.getUTCDate() !== day || d > Date.now())
        return null; return { day, month, year, text: `${String(day).padStart(2, '0')}/${String(month).padStart(2, '0')}/${year}` }; }
    function age(date) { if (!date)
        return null; const p = new Intl.DateTimeFormat('en-GB', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', year: 'numeric' }).formatToParts(new Date()); const v = Object.fromEntries(p.map(x => [x.type, +x.value])); return v.year - date.year - ((v.month < date.month || (v.month === date.month && v.day < date.day)) ? 1 : 0); }
    function detectImage(buf) { if (buf.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex')))
        return '.png'; if (buf.subarray(0, 3).equals(Buffer.from('ffd8ff', 'hex')))
        return '.jpg'; if (['GIF87a', 'GIF89a'].includes(buf.subarray(0, 6).toString()))
        return '.gif'; if (buf.subarray(0, 4).toString() === 'RIFF' && buf.subarray(8, 12).toString() === 'WEBP')
        return '.webp'; return null; }
    function publicIP(ip) {
        if (net.isIP(ip) === 4) {
            const a = ip.split('.').map(Number);
            return !(a[0] === 0 || a[0] === 10 || a[0] === 127 || a[0] >= 224 || a[0] === 169 && a[1] === 254 || a[0] === 172 && a[1] >= 16 && a[1] <= 31 || a[0] === 192 && a[1] === 168 || a[0] === 100 && a[1] >= 64 && a[1] <= 127 || a[0] === 192 && a[1] === 0 || a[0] === 192 && a[1] === 0 && a[2] === 2 || a[0] === 198 && a[1] === 51 && a[2] === 100 || a[0] === 203 && a[1] === 0 && a[2] === 113 || a[0] === 198 && [18, 19].includes(a[1]) || a[0] === 192 && a[1] === 88 && a[2] === 99 || a[0] === 255);
        }
        if (net.isIP(ip) === 6) {
            const s = ip.toLowerCase();
            if (s.startsWith('::ffff:'))
                return publicIP(s.slice(7));
            return !(s === '::1' || s === '::' || s.startsWith('fe8') || s.startsWith('fe9') || s.startsWith('fea') || s.startsWith('feb') || s.startsWith('fc') || s.startsWith('fd') || s.startsWith('ff') || s.startsWith('2001:db8:'));
        }
        return false;
    }
    async function safeImageUrl(url, redirects = 0) {
        if (redirects > 3)
            throw Error('O link redireciona demais.');
        if (url.length > 2000)
            throw Error('Link longo demais.');
        let u;
        try {
            u = new URL(url);
        }
        catch {
            throw Error('Link inválido.');
        }
        if (!['https:', 'http:'].includes(u.protocol) || u.username || u.password || !['', '80', '443'].includes(u.port))
            throw Error('Use um link http(s) sem porta especial.');
        let ips;
        if (net.isIP(u.hostname)) {
            ips = [{ address: u.hostname, family: net.isIP(u.hostname) }];
        }
        else {
            ips = await dns.lookup(u.hostname, { all: true });
        }
        if (!ips.length || ips.some(x => !publicIP(x.address)))
            throw Error('Endereço privado ou reservado não permitido.');
        // Muitos hosts devolvem IPv6 primeiro, embora a hospedagem disponha só de IPv4.
        // A preferência por IPv4 mantém o IP escolhido já validado e evita DNS rebinding.
        const picked = ips.find(x => x.family === 4) || ips[0];
        return new Promise((resolve, reject) => {
            let finished = false;
            const rejectOnce = e => { if (!finished) {
                finished = true;
                reject(e);
            } };
            const req = (u.protocol === 'https:' ? https : http).get(u, { headers: { 'User-Agent': 'Gramado RP Bot' }, timeout: 10000, autoSelectFamily: false, lookup: (_host, options, callback) => {
                    // Node.js 22 usa lookup({ all: true }) em conexões com seleção automática de família.
                    // Nesse modo, o callback deve receber uma LISTA de { address, family }.
                    // O formato antigo (endereço, família) gera 'Invalid IP address: undefined'.
                    if (options?.all) {
                        return callback(null, [{ address: picked.address, family: picked.family }]);
                    }
                    return callback(null, picked.address, picked.family);
                } }, res => {
                if ([301, 302, 303, 307, 308].includes(res.statusCode)) {
                    const location = res.headers.location;
                    res.resume();
                    if (!location)
                        return rejectOnce(Error('Redirecionamento inválido.'));
                    safeImageUrl(new URL(location, u).href, redirects + 1).then(resolve, reject);
                    return;
                }
                if (res.statusCode !== 200) {
                    res.resume();
                    return rejectOnce(Error('Imagem indisponível (HTTP ' + res.statusCode + ').'));
                }
                if (+res.headers['content-length'] > 8 * 1024 * 1024) {
                    res.destroy();
                    return rejectOnce(Error('Imagem maior que 8 MB.'));
                }
                const data = [];
                let bytes = 0;
                res.on('data', b => { bytes += b.length; if (bytes > 8 * 1024 * 1024) {
                    res.destroy();
                    rejectOnce(Error('Imagem maior que 8 MB.'));
                }
                else
                    data.push(b); });
                res.on('end', () => { if (finished)
                    return; const buf = Buffer.concat(data), ext = detectImage(buf); if (!ext)
                    return rejectOnce(Error('Link não é uma imagem PNG, JPG, GIF ou WEBP válida.')); finished = true; resolve({ buffer: buf, ext }); });
                res.on('error', rejectOnce);
            });
            req.on('timeout', () => req.destroy(Error('Tempo esgotado ao baixar imagem.')));
            req.on('error', rejectOnce);
        });
    }
    function mustApprovedRG(d, uid) { const rg = d.rgs[String(uid)]; if (!rg || rg.excluindoV38 || (rg.status || 'aprovado') !== 'aprovado')
        throw Error('Esta pessoa não possui RG aprovado.'); if (!rg.numero)
        throw Error('Este RG antigo não possui número.'); return rg; }
    function maxText(str, n = 1900) { return String(str).slice(0, n); }
    module.exports = { EP, embed, field, row, button, modal, uploadModal, uploaded, downloadUpload, value, hasRole, isStaff, isPolice, adminLevel, requireAccess, deny, reply, defer, respond, channel, isPublic, link, footId, fetchMember, dm, fetchMsg, now, locked, handleError, inputDate, age, detectImage, safeImageUrl, mustApprovedRG, maxText, read, ButtonStyle, MessageFlags };
};
// =============================================================
// SEÇÃO INTERNA: WHITELIST (antigo src/whitelist.js)
// =============================================================
__embeddedFactories['whitelist'] = function (module, exports, require) {
    'use strict';
    const { AttachmentBuilder } = require('discord.js');
    const fs = require('node:fs'), path = require('node:path');
    const c = require('./config'), db = require('./store'), u = require('./util');
    const WL = [u.row(u.button('wl_iniciar', 'Responder Whitelist', u.ButtonStyle.Primary, '📥'))];
    const REVIEW = [u.row(u.button('wl_aprovar', 'Aprovar', u.ButtonStyle.Success), u.button('wl_negar', 'Negar', u.ButtonStyle.Danger))];
    const CONFIRM = [u.row(u.button('wl_enviar', 'Enviar', u.ButtonStyle.Success, '✅'), u.button('wl_refazer', 'Refazer', u.ButtonStyle.Secondary, '🔄'))];
    const maxHours = c.PRAZO_FORM_HORAS * 3600;
    function expired(s) { return !s || u.now() > (s.inicio || 0) + maxHours; }
    function startSession() { return { inicio: u.now(), respostas: [], estado: 'respondendo' }; }
    function question(n) { const q = c.PERGUNTAS[n]; return u.embed(`Pergunta ${n + 1}/${c.PERGUNTAS.length}`, q[1]).setFooter({ text: `Limite: ${q[2]} caracteres • Digite cancelar para desistir` }); }
    function requestEmbed(userid, answers, title = 'Novo pedido de whitelist') {
        const e = u.embed(title, '');
        u.field(e, 'Discord', `${p38Mention(userid)}`);
        for (let n = 0; n < Math.min(answers.length, c.PERGUNTAS.length); n++)
            u.field(e, `${n + 1}. ${c.PERGUNTAS[n][0]}`, answers[n]);
        return e.setFooter({ text: `ID: ${userid}` });
    }
    async function pending(client, uid) { const mid = db.read().pendentes[uid]; if (!mid)
        return false; try {
        await u.fetchMsg(client, c.STAFF_CHANNEL_ID, mid);
        return true;
    }
    catch (e) {
        if (e.code === 10008) {
            db.update(d => delete d.pendentes[uid]);
            return false;
        }
        return true;
    } }
    async function openDM(i) {
        await u.defer(i); // Cargo WHITELIST não é exigido para iniciar a solicitação
        const uid = i.user.id, d = db.read();
        if (u.hasRole(i, c.WHITELIST_ROLE_ID))
            return u.respond(i, 'Você já está na whitelist!');
        if (await pending(i.client, uid))
            return u.respond(i, 'Você já tem pedido em análise. Aguarde.');
        const neg = d.negados[uid];
        if (neg && u.now() < neg + c.COOLDOWN_NEGADO_HORAS * 3600)
            return u.respond(i, `Você poderá tentar novamente <t:${Math.floor(neg + c.COOLDOWN_NEGADO_HORAS * 3600)}:R>.`);
        const current = db.read().sessoes[uid];
        if (current && !expired(current))
            return u.respond(i, 'Você já tem uma whitelist em andamento no privado. Termine-a ou digite **cancelar**.');
        db.update(d => d.sessoes[uid] = startSession());
        try {
            const user = await i.client.users.fetch(uid);
            await user.send({ embeds: [u.embed(`📋 Whitelist ${c.NOME_SERVIDOR}`, `Olá! Vou fazer **${c.PERGUNTAS.length} perguntas**, uma de cada vez. Responda aqui no privado.\n\n⏳ Você tem **${c.PRAZO_FORM_HORAS} horas** para terminar.\n❌ Para desistir, digite **cancelar**.\nNo final, você confirma o envio para a staff.`)] });
            await user.send({ embeds: [question(0)] });
        }
        catch (e) {
            db.update(d => delete d.sessoes[uid]);
            return u.respond(i, 'Não consegui te enviar DM. Habilite mensagens diretas do servidor e tente novamente.');
        }
        return u.respond(i, '📬 Enviei as perguntas para seu **privado**!');
    }
    async function dmMessage(msg) {
        if (msg.author.bot || msg.guild)
            return false;
        const uid = msg.author.id, s = db.read().sessoes[uid];
        if (!s || s.estado !== 'respondendo')
            return false;
        if (expired(s)) {
            db.update(d => delete d.sessoes[uid]);
            await msg.channel.send('⏰ Seu prazo da whitelist expirou. Volte ao painel para recomeçar.');
            return true;
        }
        const content = msg.content?.trim() || '';
        if (content.toLowerCase() === 'cancelar') {
            db.update(d => delete d.sessoes[uid]);
            await msg.channel.send('Whitelist cancelada. Clique em **Responder Whitelist** para recomeçar.');
            return true;
        }
        const idx = s.respostas.length, q = c.PERGUNTAS[idx];
        if (!content) {
            await msg.channel.send('Envie uma resposta em **texto**.');
            return true;
        }
        if (content.length > q[2]) {
            await msg.channel.send(`Sua resposta tem ${content.length} caracteres; limite ${q[2]}.`);
            return true;
        }
        const result = db.update(d => { const ss = d.sessoes[uid]; if (!ss || ss.estado !== 'respondendo' || ss.respostas.length !== idx)
            throw Error('A sessão foi alterada.'); ss.respostas.push(content); if (ss.respostas.length === c.PERGUNTAS.length)
            ss.estado = 'confirmando'; return { ...ss }; });
        if (result.estado === 'confirmando')
            await msg.channel.send({ embeds: [requestEmbed(uid, result.respostas, '📝 Revise suas respostas').setDescription('Se estiver tudo certo, clique em **Enviar**. Para recomeçar, clique em **Refazer**.')], components: CONFIRM });
        else
            await msg.channel.send({ embeds: [question(result.respostas.length)] });
        return true;
    }
    async function confirmButton(i) {
        const uid = i.user.id, s = db.read().sessoes[uid];
        if (!s || s.estado !== 'confirmando')
            return u.reply(i, 'Este formulário não está mais ativo.');
        if (expired(s)) {
            db.update(d => delete d.sessoes[uid]);
            return u.reply(i, 'O formulário expirou.');
        }
        if (i.customId === 'wl_refazer') {
            await i.deferUpdate();
            db.update(d => d.sessoes[uid] = startSession());
            await i.message.edit({ components: [] });
            await i.followUp({ content: 'Vamos recomeçar!', embeds: [question(0)] });
            return;
        }
        await u.defer(i);
        db.update(d => { if (d.sessoes[uid]?.estado !== 'confirmando')
            throw Error('Sessão já enviada'); d.sessoes[uid].estado = 'enviando'; });
        let request;
        try {
            const ch = await u.channel(i.client, c.STAFF_CHANNEL_ID);
            request = await ch.send({ embeds: [requestEmbed(uid, s.respostas)], components: REVIEW, allowedMentions: { parse: [] } });
            db.update(d => { delete d.sessoes[uid]; d.pendentes[uid] = request.id; });
        }
        catch (e) {
            db.update(d => { if (d.sessoes[uid])
                d.sessoes[uid].estado = 'confirmando'; });
            if (request)
                await request.delete().catch(() => { });
            throw e;
        }
        await i.message.edit({ components: [] }).catch(() => { });
        await u.respond(i, '✅ Pedido enviado! Aguarde a análise da staff.');
    }
    function decided(msg) { return (msg.embeds?.[0]?.fields || []).some(f => f.name === 'Resultado'); }
    async function decide(i, uid, approved, reason) {
        const mid = i.customId.startsWith('wl_neg:') ? i.customId.split(':').at(-1) : i.message?.id;
        return u.locked(`wl:${mid}`, async () => {
            const ch = await u.channel(i.client, c.STAFF_CHANNEL_ID);
            const msg = await ch.messages.fetch(String(mid));
            if (decided(msg))
                throw Error('Este pedido já foi decidido.');
            const existing = db.read().pendentes[uid];
            if (String(existing) !== String(mid))
                throw Error('Este pedido não está mais pendente.');
            const member = await i.guild.members.fetch(uid).catch(e => { if (e.code === 10007)
                return null; throw e; });
            let notes = [];
            if (approved) {
                if (!member)
                    throw Error('Jogador saiu do servidor; não é possível aprovar.');
                const verified = i.guild.roles.cache.get(c.WHITELIST_ROLE_ID);
                if (!verified)
                    throw Error('Cargo de verificado não foi encontrado.');
                if (!member.roles.cache.has(verified.id))
                    await member.roles.add(verified, 'Whitelist aprovada');
                const confirmed = await i.guild.members.fetch({ user: uid, force: true });
                if (!confirmed.roles.cache.has(verified.id))
                    throw Error('Cargo não foi atribuído. Pedido mantido.');
                if (confirmed.roles.cache.has(c.UNVERIFIED_ROLE_ID)) {
                    try {
                        await confirmed.roles.remove(c.UNVERIFIED_ROLE_ID);
                    }
                    catch (e) {
                        notes.push('Não consegui remover o cargo não verificado.');
                    }
                }
            }
            else if (member?.roles.cache.has(c.WHITELIST_ROLE_ID))
                throw Error('O jogador já tem whitelist; não é seguro negar este pedido.');
            db.update(d => { if (String(d.pendentes[uid]) !== String(mid))
                throw Error('Pedido já decidido.'); delete d.pendentes[uid]; if (approved)
                delete d.negados[uid];
            else
                d.negados[uid] = u.now(); });
            const data = new (require('discord.js').EmbedBuilder)(msg.embeds[0].toJSON()).setColor(approved ? 0x2ecc71 : 0xe74c3c);
            u.field(data, 'Resultado', `${approved ? 'Aprovado' : 'Negado'} por ${p38Mention(i.user.id)}`);
            if (reason)
                u.field(data, 'Motivo da negativa', reason);
            await msg.edit({ embeds: [data], components: [] }).catch(e => notes.push('Mensagem da staff não atualizada.'));
            const text = approved ? 'Seu pedido de whitelist foi **aprovado**! Bom jogo!' : `Seu pedido de whitelist foi **negado**.\n**Motivo:** ${reason}\nVocê poderá tentar de novo em ${c.COOLDOWN_NEGADO_HORAS}h.`;
            if (!(await u.dm(i.client, uid, text)))
                notes.push('Não consegui avisar o jogador no privado.');
            return notes;
        });
    }
    async function command(i) {
        if (i.commandName !== 'painel' || i.options.getSubcommand(false) !== 'whitelist')
            return false;
        if (!u.isStaff(i))
            return u.deny(i, 'staff');
        await u.defer(i);
        const e = u.embed(`🌲Whitelist ${c.NOME_SERVIDOR}`, `Antes de começar sua jornada em nossa cidade, você deverá passar pelo processo de seleção. Queremos conhecer melhor você e sua experiência com roleplay.\n\nSuas respostas serão analisadas pela equipe administrativa.\n\n**⚠️ Informações Importantes**\n・Responda todas as perguntas com atenção.\n・Evite respostas sem sentido ou incompletas.\n・Aguarde a análise da equipe.\n・Prazo de até ${c.PRAZO_RESPOSTA}.`);
        const attachment = i.options.getAttachment('banner');
        let files = [];
        if (attachment) {
            if (attachment.size <= 8 * 1024 * 1024 && attachment.contentType?.startsWith('image/')) {
                const im = await u.safeImageUrl(attachment.url);
                files = [new AttachmentBuilder(im.buffer, { name: 'banner' + im.ext })];
                e.setImage('attachment://banner' + im.ext);
            }
            else
                return u.respond(i, 'A imagem precisa ter no máximo 8 MB.');
        }
        else {
            for (const fn of [c.BANNER_ARQUIVO, 'banner.jpg', 'banner.jpeg', 'banner.webp']) {
                const file = path.join(db.BASE, fn);
                if (fs.existsSync(file) && fs.statSync(file).size <= 8 * 1024 * 1024) {
                    files = [new AttachmentBuilder(file, { name: fn })];
                    e.setImage('attachment://' + fn);
                    break;
                }
            }
        }
        const dest = c.PAINEL_CHANNEL_ID === '0' ? i.channel : await u.channel(i.client, c.PAINEL_CHANNEL_ID);
        await dest.send({ embeds: [e], components: WL, files });
        return u.respond(i, `Painel de whitelist enviado em <#${dest.id}>!`);
    }
    async function button(i) {
        const id = i.customId;
        if (id === 'wl_iniciar') {
            await openDM(i);
            return true;
        }
        if (['wl_enviar', 'wl_refazer'].includes(id)) {
            await confirmButton(i);
            return true;
        }
        if (['wl_aprovar', 'wl_negar'].includes(id)) {
            if (!u.isStaff(i))
                return u.deny(i, 'staff');
            if (decided(i.message))
                return u.reply(i, 'Este pedido já foi decidido.');
            const uid = u.footId(i.message);
            if (!uid)
                return u.reply(i, 'Pedido sem ID do jogador.');
            if (id === 'wl_negar')
                await i.showModal(u.modal(`wl_neg:${uid}:${i.message.id}`, 'Motivo da negativa', [['motivo', 'Motivo', { long: true, max: 500 }]]));
            else {
                await u.defer(i);
                const notes = await decide(i, uid, true);
                await u.respond(i, '✅ Pedido aprovado.' + (notes.length ? '\n⚠️ ' + notes.join('\n⚠️ ') : ''));
            }
            return true;
        }
        return false;
    }
    async function modalHandler(i) {
        if (!i.customId.startsWith('wl_neg:'))
            return false;
        if (!u.isStaff(i))
            return u.deny(i, 'staff');
        await u.defer(i);
        const [, uid, mid] = i.customId.split(':');
        if (!/^\d{15,22}$/.test(uid) || !/^\d{15,22}$/.test(mid))
            throw Error('Pedido inválido.');
        const notes = await decide(i, uid, false, u.value(i, 'motivo'));
        await u.respond(i, 'Pedido negado. O jogador foi avisado.' + (notes.length ? '\n⚠️ ' + notes.join('\n⚠️ ') : ''));
        return true;
    }
    async function clearExpired() { const ids = Object.entries(db.read().sessoes).filter(([uid, s]) => expired(s)).map(([uid]) => uid); if (!ids.length)
        return; const expiredIds = db.update(d => { const removed = []; for (const uid of ids)
        if (d.sessoes[uid] && expired(d.sessoes[uid])) {
            delete d.sessoes[uid];
            removed.push(uid);
        } return removed; }); for (const uid of expiredIds)
        await u.dm(global.__gbrp_client, uid, '⏰ Sua whitelist expirou. Para recomeçar, utilize o painel.'); }
    module.exports = { command, button, modalHandler, dmMessage, clearExpired, WL, REVIEW, CONFIRM, decide };
};
// =============================================================
// SEÇÃO INTERNA: RG (antigo src/rg.js)
// =============================================================
__embeddedFactories['rg'] = function (module, exports, require) {
    'use strict';
    const crypto = require('node:crypto');
    const { AttachmentBuilder, EmbedBuilder } = require('discord.js');
    const c = require('./config'), db = require('./store'), u = require('./util');
    const PAN = [u.row(u.button('rg_iniciar', 'Fazer RG', u.ButtonStyle.Primary, '🪪'))];
    const REVIEW = [u.row(u.button('rg_aprovar', 'Aprovar', u.ButtonStyle.Success), u.button('rg_negar', 'Negar', u.ButtonStyle.Danger))];
    const CONTINUE = [u.row(u.button('rg_continuar', 'Continuar', u.ButtonStyle.Primary, '➡️'))];
    function birth(s) { return u.inputDate(s); }
    function checkCPF(text) {
        if (typeof text !== 'string' || !(/^(\d{11}|\d{3}\.\d{3}\.\d{3}-\d{2})$/.test(text)))
            return null;
        const d = text.replace(/\D/g, '');
        if (new Set(d).size === 1)
            return null;
        const dv = s => { let sum = 0; for (let j = 0; j < s.length; j++)
            sum += Number(s[j]) * (s.length + 1 - j); const rest = sum % 11; return rest < 2 ? 0 : 11 - rest; };
        if (Number(d[9]) !== dv(d.slice(0, 9)) || Number(d[10]) !== dv(d.slice(0, 10)))
            return null;
        return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6, 9)}-${d.slice(9)}`;
    }
    function cpfTaken(d, cpf, except) { if (!cpf)
        return null; for (const [uid, r] of Object.entries(d.rgs))
        if (uid !== String(except) && r.cpf === cpf)
            return uid; for (const [uid, p] of Object.entries(d.rg_pendentes))
        if (uid !== String(except) && p.dados?.cpf === cpf)
            return uid; return null; }
    function generateCPF(d, except) {
        for (let attempts = 0; attempts < 10000; attempts++) {
            const base = Array.from({ length: 9 }, () => crypto.randomInt(10)).join('');
            let dv = s => { let sum = 0; for (let j = 0; j < s.length; j++)
                sum += Number(s[j]) * (s.length + 1 - j); const rest = sum % 11; return rest < 2 ? 0 : 11 - rest; };
            const cpf = checkCPF(base + dv(base) + dv(base + dv(base)));
            if (cpf && !cpfTaken(d, cpf, except))
                return cpf;
        }
        throw Error('Não foi possível gerar CPF único.');
    }
    function generateRG(d) {
        const used = new Set(Object.values(d.rgs).map(x => x.numero));
        for (let i = 0; i < 10000; i++) {
            const n = crypto.randomInt(10000000, 100000000), s = String(n), check = s.split('').reduce((a, b) => a + Number(b), 0) % 10;
            const rg = `${s.slice(0, 2)}.${s.slice(2, 5)}.${s.slice(5, 8)}-${check}`;
            if (!used.has(rg))
                return rg;
        }
        throw Error('Não consegui criar RG único.');
    }
    function validate(data, requireCPF = false) {
        const issues = [];
        for (const [k, max] of Object.entries({ nome: 60, nascimento: 10, genero: 20, nacionalidade: 30, estado_civil: 20, sangue: 3 })) {
            if (typeof data[k] !== 'string' || !data[k].trim() || data[k].length > max)
                issues.push(`campo ${k} inválido`);
        }
        if (!birth(data.nascimento))
            issues.push('data de nascimento inválida');
        if (!c.TIPOS_SANGUINEOS.includes(data.sangue))
            issues.push('tipo sanguíneo inválido');
        if (data.cpf ? checkCPF(data.cpf) !== data.cpf : requireCPF)
            issues.push('CPF inválido ou ausente');
        return issues;
    }
    function rgEmbed(r, uid, title = '🪪 Registro Geral') {
        const b = birth(r.nascimento);
        let e = u.embed(title, '', 0x008080);
        u.field(e, 'Nome completo', r.nome || '?');
        if (r.numero)
            u.field(e, 'Nº do RG', '`' + r.numero + '`', true);
        if (r.cpf)
            u.field(e, 'CPF', '`' + r.cpf + '`', true);
        u.field(e, 'Nascimento', (r.nascimento || '?') + (b ? ` (${u.age(b)} anos)` : ''), true);
        for (const [t, k] of [['Gênero', 'genero'], ['Nacionalidade', 'nacionalidade'], ['Estado civil', 'estado_civil'], ['Tipo sanguíneo', 'sangue']])
            u.field(e, t, r[k] || '—', true);
        u.field(e, 'Cidadão', `${p38Mention(uid)}`);
        u.field(e,'Personagem',String(p38Slot(uid)),true);
        return e;
    }
    function draft(uid) { const r = db.read().rascunhos[String(uid)]; if (!r)
        return null; if (u.now() > (r.criado_em || 0) + c.RASCUNHO_VALIDADE_HORAS * 3600) {
        db.update(d => delete d.rascunhos[String(uid)]);
        return null;
    } return r; }
    function form1(mode, id, data) {
        return u.modal(`rg1:${mode}:${id}`, 'Seu RG (1/2)', [
            ['nome', 'Nome completo do personagem', { max: 60, value: data?.nome }],
            ['nascimento', 'Data de nascimento (DD/MM/AAAA)', { max: 10, value: data?.nascimento, placeholder: 'Ex.: 25/03/1998' }],
            ['genero', 'Gênero', { max: 20, value: data?.genero }],
            ['nacionalidade', 'Nacionalidade', { max: 30, value: data?.nacionalidade }],
            ['estado_civil', 'Estado civil', { max: 20, value: data?.estado_civil }]
        ]);
    }
    function form2(r) {
        return u.uploadModal('rg2', 'Seu RG (2/2)', [
            ['sangue', 'Tipo sanguíneo', { max: 3, value: r.sangue_tmp || r.sangue_atual || '', placeholder: 'O+, A-, AB+' }]
        ], 'foto', r.modo === 'editar' ? 'Nova foto (opcional)' : 'Foto do personagem', r.modo !== 'editar', 1);
    }
    function isWhitelisted(i) { return u.hasRole(i, c.WHITELIST_ROLE_ID); }
    async function pending(i, uid) { const req = db.read().rg_pendentes[uid]; if (!req)
        return false; try {
        await u.fetchMsg(i.client, c.RG_STAFF_CHANNEL_ID, req.msg_id);
        return true;
    }
    catch (e) {
        if (e.code === 10008) {
            db.update(d => delete d.rg_pendentes[uid]);
            db.removeAttachment(req.fotoAnexo);
            return false;
        }
        return true;
    } }
    async function start(i) {
        if(!isWhitelisted(i))return u.reply(i,'Você precisa estar na **whitelist** para fazer um RG.');
        const d=db.read(),keys=p38Keys(i.user.id),lines=[],buttons=[];
        for(const [j,key] of keys.entries()){const r=d.rgs[key],pending=d.rg_pendentes[key];lines.push(`**Personagem ${j+1}** — ${r?`${r.nome} • RG ${r.numero}`:pending?'Pedido em análise':'Disponível para cadastro'}`);if(!r)buttons.push(u.button(`p38rgnew:${j+1}`,pending?`Verificar pedido ${j+1}`:`Fazer RG ${j+1}`,u.ButtonStyle.Primary,'🪪'));}
        return u.reply(i,{embeds:[u.embed('🪪 Registro de personagens',lines.join('\n\n')+'\n\nCada personagem possui RG e CPF próprios. Use somente dados do RP.')],components:buttons.length?[u.row(...buttons)]:[]});
    }
    async function startSlot(i,slot){
      if(!isWhitelisted(i))return u.reply(i,'Você precisa estar na whitelist.');const key=p38Key(i.user.id,slot),d=db.read();
      if(d.rgs[key]||await pending(i,key))return u.reply(i,'Este personagem já possui RG ou pedido em análise.');
      const ctx=slot===2?p38Scope(i,key,'p38r2:'):i;return ctx.showModal(form1('novo',key));
    }
    async function continueButton(i) {
        const r = draft(i.user.id);
        if (!r)
            return u.reply(i, 'O formulário expirou. Comece de novo.');
        if (r.modo === 'editar' && !u.isStaff(i))
            return u.deny(i, 'staff');
        if (r.modo === 'novo' && !isWhitelisted(i))
            return u.reply(i, 'Você precisa estar na whitelist.');
        await i.showModal(form2(r));
    }
    async function submit1(i) {
        await u.defer(i);
        const [, mode, target] = i.customId.split(':');
        if (!['novo', 'editar'].includes(mode) || !/^\d{15,22}$/.test(target))
            throw Error('Identificador inválido.');
        if (mode === 'novo' && (!isWhitelisted(i) || target !== i.user.id))
            return u.respond(i, 'Você precisa estar na whitelist para fazer RG.');
        if (mode === 'editar' && !u.isStaff(i))
            return u.respond(i, 'Só a staff pode editar RG.');
        const data = {};
        for (const k of ['nome', 'nascimento', 'genero', 'nacionalidade', 'estado_civil'])
            data[k] = u.value(i, k);
        const b = birth(data.nascimento);
        if (!b)
            return u.respond(i, 'Data inválida. Use DD/MM/AAAA, com data válida do passado.');
        data.nascimento = b.text;
        if (Object.values(data).some(v => !v))
            return u.respond(i, 'Todos os campos são obrigatórios.');
        if (mode === 'novo') {
            if (db.read().rgs[i.user.id])
                return u.respond(i, 'Você já possui RG. Consulte com `/rg`.');
            if (await pending(i, i.user.id))
                return u.respond(i, 'Você já tem pedido em análise.');
        }
        const old = mode === 'editar' ? db.read().rgs[target] : null;
        if (mode === 'editar' && (!old || old.status === 'processando'))
            return u.respond(i, 'RG inexistente ou ainda em processamento.');
        db.update(d => { d.rascunhos[i.user.id] = { modo: mode, alvo_id: target, ...data, sangue_atual: old?.sangue || null, cpf_atual: old?.cpf || null, criado_em: u.now() }; });
        return u.respond(i, { content: '✅ **Etapa 1/2 pronta!** Clique em **Continuar** para terminar.', components: CONTINUE });
    }
    async function submit2(i) {
        await u.defer(i);
        const r = draft(i.user.id);
        if (!r)
            return u.respond(i, 'Formulário expirado. Comece de novo.');
        if (r.modo === 'editar' && !u.isStaff(i))
            return u.respond(i, 'Só a staff pode editar RG.');
        if (r.modo === 'novo' && !isWhitelisted(i))
            return u.respond(i, 'Você precisa estar na whitelist.');
        r.sangue_tmp = u.value(i, 'sangue').toUpperCase().replace(/\s/g, '');
        delete r.foto_tmp;
        const fotos = u.uploaded(i,'foto');
        db.update(d => d.rascunhos[i.user.id] = r);
        if (!c.TIPOS_SANGUINEOS.includes(r.sangue_tmp))
            return u.respond(i, { content: 'Tipo sanguíneo inválido. Clique em Continuar para corrigir.', components: CONTINUE });
        let photo = null;
        if (fotos.length) {
            try {
                if(fotos.length!==1)throw Error('Envie somente uma foto.');
                const buffer=await u.downloadUpload(fotos[0]);
                const ext=u.detectImage(buffer);
                if(!ext)throw Error('Envie uma imagem PNG, JPG, GIF ou WEBP válida.');
                photo={buffer,ext};
            }
            catch (e) {
                // Não registrar o link (pode conter parâmetros privados); apenas mensagem e código.
                console.error('[RG/FOTO] Erro de download:', e.code || e.name || 'ERRO', e.message);
                return u.respond(i, { content: '⚠️ ' + e.message + '\nClique em Continuar para tentar novamente.', components: CONTINUE });
            }
        }
        else if (r.modo === 'novo')
            return u.respond(i, { content: 'A foto é obrigatória. Clique em Continuar.', components: CONTINUE });
        r.sangue = r.sangue_tmp;
        if (r.modo === 'novo') {
            const d = db.read();
            r.cpf = !r.cpf || cpfTaken(d, r.cpf, r.alvo_id) ? generateCPF(d, r.alvo_id) : r.cpf;
        }
        else
            r.cpf = r.cpf_atual;
        db.update(d => d.rascunhos[i.user.id] = r);
        return r.modo === 'novo' ? submitNew(i, r, photo) : submitEdit(i, r, photo);
    }
    async function submitNew(i, r, photo) {
        return u.locked(`rgnovo:${i.user.id}`, async () => {
            if (db.read().rgs[i.user.id] || await pending(i, i.user.id))
                return u.respond(i, 'Você já tem RG ou pedido em análise.');
            const d = db.read();
            if (cpfTaken(d, r.cpf, i.user.id))
                r.cpf = generateCPF(d, i.user.id);
            const data = Object.fromEntries(['nome', 'nascimento', 'genero', 'nacionalidade', 'estado_civil', 'sangue', 'cpf'].map(k => [k, r[k]]));
            const issues = validate(data, true);
            if (issues.length)
                return u.respond(i, { content: issues.join('; '), components: CONTINUE });
            const ch = await u.channel(i.client, c.RG_STAFF_CHANNEL_ID);
            const name = 'foto' + photo.ext;
            const em = rgEmbed(data, i.user.id, 'Novo pedido de RG').setImage(`attachment://${name}`).setFooter({ text: `ID: ${i.user.id}` });
            const photoId = 'rg:' + crypto.randomUUID();
            db.saveAttachment(photoId, photo.buffer);
            let msg;
            try {
                msg = await ch.send({ embeds: [em], files: [new AttachmentBuilder(photo.buffer, { name })], components: REVIEW, allowedMentions: { parse: [] } });
                db.update(d => {
                    if (d.rgs[i.user.id] || d.rg_pendentes[i.user.id])
                        throw Error('RG já em análise.');
                    if (cpfTaken(d, data.cpf, i.user.id))
                        throw Error('CPF foi reservado por outro jogador.');
                    d.rg_pendentes[i.user.id] = { msg_id: msg.id, dados: data, foto: name, fotoAnexo: photoId };
                    delete d.rascunhos[i.user.id];
                });
            }
            catch (e) {
                db.removeAttachment(photoId);
                if (msg) await msg.delete().catch(() => { });
                throw e;
            }
            return u.respond(i, '✅ **Pedido de RG enviado!** Aguarde a análise da staff.');
        });
    }
    async function locate(client, rg) {
        // RGs antigos eram tópicos de fórum; o ID do tópico tem precedência.
        const cid = rg.thread_id || rg.canal_id;
        const mid = rg.thread_id || rg.msg_id;
        if (!cid || !mid)
            return { msg: null, status: 'sem referência' };
        let ch;
        try {
            // Não aceitar objetos de canais/mensagens já excluídos no cache.
            ch = await client.channels.fetch(String(cid), { force: true, cache: false });
            if (!ch?.isTextBased() || !ch.messages)
                return { msg: null, status: 'inacessível' };
            if (rg.thread_id && !ch.isThread?.())
                return { msg: null, status: 'inacessível' };
        }
        catch (e) {
            return { msg: null, status: Number(e.code) === 10003 ? 'ausente' : 'inacessível' };
        }
        try {
            const msg = await ch.messages.fetch({ message: String(mid), force: true, cache: false });
            return { msg, channel: ch, status: 'ok' };
        }
        catch (e) {
            const code = Number(e.code);
            return { msg: null, channel: code === 10008 ? ch : null, status: [10008, 10003].includes(code) ? 'ausente' : 'inacessível' };
        }
    }
    async function removeRGPublication(found, rg) {
        // A resolução do DELETE do Discord confirma a exclusão (HTTP 204).
        // Não consultar o cache após o DELETE. Aceitar também exclusão anterior.
        try {
            if (rg.thread_id && found.channel)
                await found.channel.delete();
            else if (found.msg)
                await found.msg.delete();
        }
        catch (e) {
            const code = Number(e.code);
            if (![10008, 10003].includes(code) || (rg.thread_id && code === 10008))
                throw Error('Não consegui excluir a publicação do RG; registros preservados: ' + e.message);
        }
    }
    async function findPublic(client, rgNumber, limit = 1000000) {
        const ch = await u.channel(client, c.RG_CANAL_ID);
        let after;
        for (let pages = 0; pages < Math.ceil(limit / 100); pages++) {
            const options = { limit: 100 };
            if (after)
                options.before = after;
            const batch = await ch.messages.fetch(options);
            if (!batch.size)
                break;
            for (const msg of batch.values())
                if (msg.author.id === client.user.id && msg.embeds.some(e => e.fields.some(f => f.name === 'Nº do RG' && f.value.replace(/`/g, '') === rgNumber)))
                    return msg;
            after = batch.last().id;
            if (batch.size < 100)
                break;
        }
        return null;
    }
    async function getPendingPhoto(i, msg, p) {
        const saved = db.readAttachment(p.fotoAnexo);
        if (saved) return saved;
        // Pedidos legados podem ter uma cópia no Discord.
        const a = msg.attachments?.first();
        if (a)
            return (await u.safeImageUrl(a.url)).buffer;
        const image = msg.embeds[0]?.image?.url;
        if (image)
            return (await u.safeImageUrl(image)).buffer;
        throw Error('Foto do pedido não encontrada; solicite o envio de novo.');
    }
    async function approve(i, uid, msg) {
        return u.locked(`rguser:${uid}`, async () => {
            const pending = db.read().rg_pendentes[uid];
            if (!pending || String(pending.msg_id) !== String(msg.id))
                throw Error('Pedido RG não está mais pendente.');
            const data = pending.dados, problems = validate(data, false);
            if (problems.length)
                throw Error('Pedido contém dados inválidos: ' + problems.join(', '));
            let all = db.read();
            if (data.cpf && cpfTaken(all, data.cpf, uid))
                throw Error('CPF já usado por outra pessoa.');
            const ch = await u.channel(i.client, c.RG_CANAL_ID);
            let rg = all.rgs[uid], publicMsg = null, photo = null;
            if (rg?.status === 'aprovado') {
                const found = await locate(i.client, rg);
                if (!found.msg)
                    throw Error('RG aprovado sem publicação acessível. Use /rg-verificar.');
                publicMsg = found.msg;
            }
            else {
                const num = rg?.numero || generateRG(all);
                if (rg?.numero)
                    publicMsg = await findPublic(i.client, num);
                const row = { ...data, foto: pending.foto, ...(pending.fotoAnexo ? { fotoAnexo: pending.fotoAnexo } : {}), numero: num, status: 'processando' };
                db.update(d => {
                    if (String(d.rg_pendentes[uid]?.msg_id) !== String(msg.id))
                        throw Error('Pedido substituído');
                    if (data.cpf && cpfTaken(d, data.cpf, uid))
                        throw Error('CPF duplicado');
                    if (Object.entries(d.rgs).some(([id, other]) => id !== uid && other.numero === row.numero)) {
                        row.numero = generateRG(d);
                    }
                    d.rgs[uid] = row;
                });
                if (!publicMsg) {
                    photo = await getPendingPhoto(i, msg, pending);
                    const e = rgEmbed(row, uid).setImage('attachment://' + pending.foto);
                    publicMsg = await ch.send({ embeds: [e], files: [new AttachmentBuilder(photo, { name: pending.foto })], allowedMentions: { parse: [] } });
                }
                db.update(d => { const r = d.rgs[uid]; r.canal_id = ch.id; r.msg_id = publicMsg.id; r.status = 'aprovado'; });
            }
            // Reutilizar os bytes originais antes de limpar a foto temporária.
            // Em uma aprovação retomada, recuperar primeiro do pedido e depois do RG público.
            if (!photo) {
                try { photo = await getPendingPhoto(i, msg, pending); }
                catch (error) {
                    try { photo = await getPendingPhoto(i, publicMsg, {}); }
                    catch (fallback) { db.failure('rg_foto_aprovacao', uid, fallback.message); }
                }
            }
            db.update(d => { if (String(d.rg_pendentes[uid]?.msg_id) !== String(msg.id))
                throw Error('Pedido substituído'); delete d.rg_pendentes[uid]; });
            const photoSaved = await publishApprovedStaff(i, msg, data, uid, photo, pending.foto, publicMsg);
            await __load('documentos').syncTarget(i,p38Owner(uid)).catch(e=>console.warn('[V41 RG aprovado]',e.message));
            const notified = await u.dm(i.client, uid, `Seu RG foi **aprovado**! Veja em ${u.link(i.guildId, publicMsg.channel.id, publicMsg.id)}`);
            const status = notified ? 'RG aprovado.' : 'RG aprovado, mas não consegui avisar o cidadão por DM.';
            if (!photoSaved) {
                db.failure('rg_foto_aprovacao', uid, 'Não foi possível confirmar a foto no pedido aprovado.');
                return status + ' ⚠️ Não consegui confirmar a foto no registro da staff. O bot não excluiu o pedido original; consulte o console [RG/V28/STAFF] e o RG oficial.';
            }
            return status;
        });
    }
    // V28: uma foto usada em um embed pode não constar em message.attachments.
    // Não exigir simultaneamente o embed e o anexo, nem remover a mensagem original.
    async function publishApprovedStaff(i, msg, data, uid, photo, originalName, publicMsg) {
        const log = (stage, details) => console.warn(`[RG/V28/STAFF] ${stage}:`, details);
        const makeEmbed = () => {
            const em = rgEmbed(data, uid, 'Novo pedido de RG').setColor(0x2ecc71).setFooter({ text: `ID: ${uid}` });
            u.field(em, 'Resultado', `Aprovado por ${p38Mention(i.user.id)}`);
            return em;
        };
        const allowed = { parse: [] };
        const embedImage = m => m?.embeds?.[0]?.image || m?.embeds?.[0]?.data?.image;
        const cdnURL = value => {
            try {
                const u = new URL(value);
                if (u.protocol !== 'https:' || !['cdn.discordapp.com','media.discordapp.net'].includes(u.hostname) || !/^\/attachments\/\d+\/\d+\//.test(u.pathname)) return null;
                // URLs CDN no embed podem ser enviadas sem assinatura: o Discord as atualiza.
                u.search = ''; u.hash = ''; return u.href;
            } catch { return null; }
        };
        const imageURL = m => cdnURL(embedImage(m)?.url) || cdnURL(embedImage(m)?.proxyURL || embedImage(m)?.proxy_url);
        const attachmentsOf = m => Array.isArray(m?.attachments) ? m.attachments : [...(m?.attachments?.values?.() || [])];
        const evidence = m => ({ id: m?.id || null, image: !!imageURL(m), attachments: attachmentsOf(m).length });
        const errorInfo = e => ({ code: e?.code || null, message: String(e?.message || e).slice(0, 300) });
        const route = `/channels/${c.RG_STAFF_CHANNEL_ID}/messages/${msg.id}`;
        const rest = i.client.rest;
        let original = msg;
        try { original = await rest.get(route); } catch (e) { log('Consulta original', errorInfo(e)); }
        // Primeiro, preservar o arquivo e o ID do pedido. Não mandar attachments: []
        // nem deixar o MessagePayload reconstruir a lista de anexos invisíveis.
        const sourceURL = imageURL(original) || imageURL(msg) || imageURL(publicMsg);
        if (sourceURL) {
            try {
                const result = await rest.patch(route, { body: {
                    embeds: [makeEmbed().setImage(sourceURL).toJSON()], components: [], allowed_mentions: allowed
                } });
                let verified = result;
                if (!imageURL(verified)) {
                    try { verified = await rest.get(route); } catch (e) { log('Consulta após edição', errorInfo(e)); }
                }
                if (imageURL(verified)) {
                    console.info('[RG/V28/STAFF] Pedido original aprovado com foto:', evidence(verified));
                    return true;
                }
                log('Edição sem imagem confirmada', evidence(verified));
            } catch (e) { log('Edição direta', errorInfo(e)); }
        }
        // Alternativa: exatamente o mesmo envio multipart do RG público.
        // Aceitar a imagem do embed mesmo quando attachments estiver vazio.
        // Nunca excluir o pedido original nem o novo envio por uma verificação negativa.
        try {
            if (!Buffer.isBuffer(photo) || !photo.length) throw Error('Bytes da foto indisponíveis');
            const fileName = /^foto\.(?:png|jpe?g|gif|webp)$/i.test(originalName || '') ? originalName : 'foto-rg.png';
            const ch = await u.channel(i.client, c.RG_STAFF_CHANNEL_ID);
            const sent = await ch.send({ embeds: [makeEmbed().setImage('attachment://' + fileName)], files: [new AttachmentBuilder(photo, { name: fileName })], components: [], allowedMentions: allowed });
            let verified = sent;
            if (!imageURL(verified)) {
                try { verified = await rest.get(`/channels/${ch.id}/messages/${sent.id}`); } catch (e) { log('Consulta após envio', errorInfo(e)); }
            }
            if (!imageURL(verified)) {
                log('Novo envio sem imagem no embed confirmada', evidence(verified));
                throw Error('Novo registro enviado, mas a imagem do embed não foi confirmada');
            }
            try { await rest.patch(route, { body: { content: `✅ Pedido aprovado por ${p38Mention(i.user.id)}. Registro atualizado: ${u.link(i.guildId, ch.id, sent.id)}`, components: [], allowed_mentions: allowed } }); }
            catch (e) { log('Desativação dos botões anteriores', errorInfo(e)); }
            console.info('[RG/V28/STAFF] Registro alternativo aprovado com foto:', evidence(verified));
            return true;
        } catch (e) { log('Falha na alternativa', errorInfo(e)); }
        try { await rest.patch(route, { body: { content: `✅ RG aprovado por ${p38Mention(i.user.id)}. Confira a foto no RG oficial: ${u.link(i.guildId, publicMsg.channel.id, publicMsg.id)}`, components: [], allowed_mentions: allowed } }); }
        catch (e) { log('Desativação dos botões após falha', errorInfo(e)); }
        return false;
    }
    async function resultMsg(msg, approved, staffId, reason) {
        const previous = msg.embeds[0].toJSON();
        delete previous.image;
        delete previous.thumbnail;
        const base = new EmbedBuilder(previous).setColor(approved ? 0x2ecc71 : 0xe74c3c);
        u.field(base, 'Resultado', `${approved ? 'Aprovado' : 'Negado'} por ${p38Mention(staffId)}`);
        if (reason) u.field(base, 'Motivo da negativa', reason);
        try { await msg.edit({ components: [], allowedMentions: { parse: [] }, embeds: [base], attachments: [] }); return true; }
        catch (error) { console.warn('Atualização da negativa RG:', error.message); return false; }
    }
    async function reject(i, uid, msg, reason) {
        return u.locked(`rguser:${uid}`, async () => {
            const p = db.read().rg_pendentes[uid];
            if (!p || String(p.msg_id) !== String(msg.id))
                throw Error('Pedido RG não está pendente.');
            const partiallyPublished = db.read().rgs[uid];
            if (partiallyPublished?.status === 'aprovado')
                throw Error('RG já aprovado, não pode negar.');
            // O Python original removia qualquer publicação parcial ANTES de descartar o
            // registro "processando". Sem isso, um RG negado poderia continuar público.
            if (partiallyPublished?.status === 'processando') {
                const found = await locate(i.client, partiallyPublished);
                if (found.status === 'inacessível')
                    throw Error('Não consigo verificar a publicação parcial do RG. Dados preservados; confira acesso ao canal.');
                const published = found.msg || (partiallyPublished.numero
                    ? await findPublic(i.client, partiallyPublished.numero) : null);
                if (published || (partiallyPublished.thread_id && found.channel))
                    await removeRGPublication({ msg: published, channel: found.channel }, partiallyPublished);
            }
            db.update(d => { delete d.rg_pendentes[uid]; if (d.rgs[uid]?.status === 'processando')
                delete d.rgs[uid]; });
            db.removeAttachment(p.fotoAnexo);
            await resultMsg(msg, false, i.user.id, reason);
            await u.dm(i.client, uid, `Seu RG foi **negado**. Motivo: ${reason}\nVocê pode enviar um novo pedido pelo painel.`);
            return 'RG negado.';
        });
    }
    async function reviewButton(i) {
        if (!u.isStaff(i))
            return u.deny(i, 'staff');
        const uid = u.footId(i.message);
        if (!uid)
            return u.reply(i, 'Não encontrei o ID deste pedido.');
        if (i.message.embeds?.[0]?.fields?.some(f => f.name === 'Resultado'))
            return u.reply(i, 'Este pedido já foi decidido.');
        if (i.customId === 'rg_negar') {
            await i.showModal(u.modal(`rg_neg:${uid}:${i.message.id}`, 'Motivo da negativa', [['motivo', 'Motivo', { max: 500, long: true }]]));
            return;
        }
        await u.defer(i);
        const ch = await u.channel(i.client, c.RG_STAFF_CHANNEL_ID);
        const msg = await ch.messages.fetch({ message: i.message.id, force: true, cache: false });
        return u.respond(i, await approve(i, uid, msg));
    }
    async function submitEdit(i, r, photo) {
        if (!u.isStaff(i))
            return u.respond(i, 'Só a staff pode editar RG.');
        const uid = String(r.alvo_id);
        return u.locked(`rguser:${uid}`, async () => {
            const old = db.read().rgs[uid];
            if (!old || old.status === 'processando')
                return u.respond(i, 'RG não existe ou está em processamento.');
            const newRG = { ...old, ...Object.fromEntries(['nome', 'nascimento', 'genero', 'nacionalidade', 'estado_civil', 'sangue'].map(k => [k, r[k]])) };
            newRG.cpf = old.cpf || generateCPF(db.read(), uid);
            if (validate(newRG, true).length)
                return u.respond(i, 'Dados inválidos. Clique em Continuar para corrigir.');
            const found = await locate(i.client, old);
            if (!found.msg)
                return u.respond(i, `A mensagem pública está ${found.status}. Edição cancelada para proteger dados.`);
            const msg = found.msg, priorEmbed = msg.embeds[0]?.toJSON(), priorAttachments = [...msg.attachments.values()];
            const storedPhoto = photo && db.readAttachment(old.fotoAnexo);
            let originalPhoto = storedPhoto ? { buffer: storedPhoto, ext: old.foto?.match(/\.[a-z]+$/i)?.[0] || '.png' } : null;
            if (photo && !originalPhoto && priorAttachments.length) {
                // Salvar bytes antes da edição para recuperar a imagem se a gravação do JSON falhar.
                const oldUrl = priorAttachments[0].url;
                originalPhoto = await u.safeImageUrl(oldUrl).catch(() => null);
            }
            const e = rgEmbed(newRG, uid);
            const options = { embeds: [e], allowedMentions: { parse: [] } };
            if (photo) {
                const name = 'foto' + photo.ext;
                newRG.foto = name;
                e.setImage('attachment://' + name);
                options.files = [new AttachmentBuilder(photo.buffer, { name })];
                options.attachments = [];
            }
            else if (msg.embeds[0]?.image?.url)
                e.setImage(msg.embeds[0].image.url);
            async function restoreOld() {
                try {
                    const restore = { embeds: priorEmbed ? [priorEmbed] : [], allowedMentions: { parse: [] } };
                    if (photo && originalPhoto) {
                        const name = priorAttachments[0]?.name || ('foto' + originalPhoto.ext);
                        const oldE = priorEmbed ? new EmbedBuilder(priorEmbed) : rgEmbed(old, uid);
                        oldE.setImage('attachment://' + name);
                        restore.embeds = [oldE];
                        restore.files = [new AttachmentBuilder(originalPhoto.buffer, { name })];
                        restore.attachments = [];
                    }
                    else if (priorAttachments.length) {
                        restore.attachments = priorAttachments.map(a => ({ id: a.id }));
                    }
                    await msg.edit(restore);
                    return true;
                }
                catch (error) {
                    db.failure('rg_reverter_edicao', uid, error.message);
                    return false;
                }
            }
            if (photo) {
                newRG.fotoAnexo = 'rg:' + crypto.randomUUID();
                db.saveAttachment(newRG.fotoAnexo, photo.buffer);
            }
            try {
                await msg.edit(options);
            }
            catch (error) {
                if (photo) db.removeAttachment(newRG.fotoAnexo);
                await restoreOld();
                throw Error('Falha ao atualizar a mensagem pública do RG. Dados preservados: ' + error.message);
            }
            try {
                db.update(d => {
                    if (!d.rgs[uid] || d.rgs[uid].numero !== old.numero)
                        throw Error('Registro alterado enquanto era editado');
                    if (cpfTaken(d, newRG.cpf, uid))
                        throw Error('CPF do personagem foi reservado por outro usuário durante a edição. Registro antigo preservado.');
                    d.rgs[uid] = { ...newRG };
                    if(d.economia?.contas?.[uid]?.rg===newRG.numero)d.economia.contas[uid].nome=newRG.nome;
                    delete d.rascunhos[i.user.id];
                });
            }
            catch (error) {
                if (photo) db.removeAttachment(newRG.fotoAnexo);
                await restoreOld();
                throw error;
            }
            if (photo) db.removeAttachment(old.fotoAnexo);
            // Compatibilidade com RGs antigos publicados como tópicos de fórum.
            let forumNote = '';
            if (old.thread_id && msg.channel?.edit && newRG.nome !== old.nome) {
                try {
                    await msg.channel.edit({ name: newRG.nome.slice(0, 100) });
                } catch (error) {
                    console.warn('[RG] RG editado, mas tópico do fórum não foi renomeado:', error.message);
                    forumNote = '\n⚠️ RG atualizado, mas não consegui renomear o tópico do fórum.';
                }
            }
            return u.respond(i, `✅ RG de ${p38Mention(uid)} atualizado. CPF ${old.cpf ? 'preservado' : 'gerado para RG antigo'}.${forumNote}`);
        });
    }
    async function getCommand(i) {
        const name = i.commandName;
        if (name === 'painel-rg') {
            if (!u.isStaff(i))
                return u.deny(i, 'staff');
            await u.defer(i);
            const e = u.embed(`🪪 RG | ${c.NOME_SERVIDOR}`, `Todo cidadão precisa de um **Registro Geral (RG)** para o personagem.\n\n1️⃣ Clique em **Fazer RG**\n2️⃣ Preencha os dados em duas telas\n3️⃣ O CPF do personagem é gerado automaticamente; anexe a foto do personagem\n4️⃣ Aguarde a staff\n5️⃣ O RG aprovado será publicado\n\n**⚠️** Apenas cidadãos da whitelist. Até dois RGs independentes por jogador. Nunca informe CPF real. Só a staff pode editar após a aprovação.`);
            const banner = i.options.getAttachment('banner'), files = [];
            if (banner) {
                if (banner.size > 8 * 1024 * 1024)
                    throw Error('Banner muito grande');
                const im = await u.safeImageUrl(banner.url);
                files.push(new AttachmentBuilder(im.buffer, { name: 'banner' + im.ext }));
                e.setImage('attachment://banner' + im.ext);
            }
            await i.channel.send({ embeds: [e], components: PAN, files });
            return u.respond(i, 'Painel de RG enviado.');
        }
        if (!name.startsWith('rg'))
            return false;
        if (name === 'rg') {
            await u.defer(i, false);
            const person = i.options.getMember('pessoa') || i.options.getUser('pessoa');
            if (!person)
                return u.respond(i, 'Pessoa não encontrada.', false);
            const d=db.read(),keys=p38Keys(person.id);
            if(i.options.getInteger('personagem',false)==null&&keys.every(k=>d.rgs[k])){
                const e=u.embed('🪪 Registros do cidadão',`Jogador: ${p38Mention(person.id)}\nUse /rg com a opção personagem para ver a ficha completa e a foto.`);
                for(const [j,k] of keys.entries()){const r=d.rgs[k];u.field(e,`Personagem ${j+1}`,`${r.nome}\nRG: \`${r.numero}\` • ${r.status||'aprovado'}`);}
                return u.respond(i,{embeds:[e],allowedMentions:{parse:[]}},false);
            }
            const uid=p38Target(i,person),reg=d.rgs[uid];
            if (!reg)
                return u.respond(i, `${p38Mention(person.id)} ainda não tem RG.`, false);
            if (reg.status === 'processando')
                return u.respond(i, 'RG ainda em processamento.', false);
            const e = rgEmbed(reg, uid);
            const photo = db.readAttachment(reg.fotoAnexo);
            const files = [];
            if (photo && /^foto\.(png|jpg|gif|webp)$/.test(reg.foto || '')) {
                e.setImage('attachment://' + reg.foto);
                files.push(new AttachmentBuilder(photo, { name: reg.foto }));
            }
            const found = await locate(i.client, reg);
            if (found.msg) {
                if (!files.length && found.msg.attachments.size)
                    e.setImage(found.msg.attachments.first().url);
                u.field(e, 'Mensagem do RG', u.link(i.guildId, found.msg.channel.id, found.msg.id));
            }
            return u.respond(i, { embeds: [e], files, allowedMentions: { parse: [] } }, false);
        }
        if (!u.isStaff(i))
            return u.deny(i, 'staff');
        if (name === 'rg-editar') {
            const person = i.options.getMember('pessoa') || i.options.getUser('pessoa'), uid=p38Target(i,person), reg = db.read().rgs[uid];
            if (!reg)
                return u.reply(i, 'Esse membro não tem RG.');
            if (reg.status === 'processando')
                return u.reply(i, 'Este RG está em processamento.');
            await i.showModal(form1('editar', uid, reg));
            return true;
        }
        await u.defer(i);
        if (name === 'rg-verificar') {
            const page = Math.max(1, i.options.getInteger('pagina') || 1), entries = Object.entries(db.read().rgs), slice = entries.slice((page - 1) * 40, page * 40), lists = { processando: [], ausente: [], inacessível: [], 'sem referência': [] };
            for (const [uid, r] of slice) {
                if (r.status === 'processando')
                    lists.processando.push(uid);
                else {
                    const x = await locate(i.client, r);
                    if (x.status !== 'ok')
                        lists[x.status]?.push(uid);
                }
            }
            return u.respond(i, `**Verificação de RG — página ${page}/${Math.max(1, Math.ceil(entries.length / 40))}**\n` + Object.entries(lists).map(([k, v]) => `**${k}:** ${v.length} — ${v.map(id => `${p38Mention(id)}`).join(', ') || 'nenhum'}`).join('\n'));
        }
        if (name === 'rg-apagar') {
            const person = i.options.getUser('pessoa') || i.options.getMember('pessoa');
            if (!person)
                return u.respond(i, 'Cidadão não encontrado.');
            const uid = p38Target(i,person);
            return u.locked(`rguser:${uid}`, async () => {
                let old = db.read().rgs[uid];
                if (!old)
                    return u.respond(i, 'Esse membro não tem RG.');
                if(db.read().economia?.contas?.[uid])return u.respond(i,'Encerre a conta bancária deste personagem antes de excluir o RG. O outro personagem não será afetado.');
                if (!old.msg_id && !old.thread_id && old.numero) {
                    const published = await findPublic(i.client, old.numero);
                    if (published)
                        old = { ...old, canal_id: published.channel.id, msg_id: published.id };
                }
                const found = await locate(i.client, old);
                if (found.status === 'inacessível')
                    throw Error('Não foi possível confirmar a publicação do RG; os dados foram preservados. Confira as permissões.');
                // Criar backup antes de qualquer exclusão externa.
                db.backup('rg_apagar');
                db.update(d=>{if(d.economia?.contas?.[uid])throw Error('Encerre a conta deste personagem primeiro.');if(!d.rgs[uid]||d.rgs[uid].numero!==old.numero)throw Error('RG alterado.');d.rgs[uid].excluindoV38=true;});
                let count;try{await removeRGPublication(found, old);
                count = db.update(d => {
                    if (!d.rgs[uid])
                        throw Error('RG já removido.');
                    delete d.rgs[uid];
                    for(const doc of Object.values(d.documentos||{}))if(doc.uid===uid&&doc.rg===old.numero){doc.arquivadoEm=Date.now();doc.arquivadoPor=i.user.id;}
                    if(d.economia){(d.economia.v38HistoryCutoff??={})[uid]=Date.now();if(d.economia.creditosPendentesExclusao)delete d.economia.creditosPendentesExclusao[uid];}
                    const regs = d.policial.registros;
                    let removed = 0;
                    for (const [code, reg] of Object.entries(regs))
                        if (String(reg.uid) === uid) {
                            delete regs[code];
                            removed++;
                            if (['multa', 'prisao'].includes(reg.tipo) && !d.policial.exclusoes_pendentes.some(x => x.id === code))
                                d.policial.exclusoes_pendentes.push({ id: code, uid, tipo: reg.tipo, mensagem_id: reg.mensagem_id || null });
                        }
                    return removed;
                });}catch(err){db.update(d=>{if(d.rgs[uid])delete d.rgs[uid].excluindoV38;});throw err;}
                const police = require('./police');
                await police.clearDeleted(i.client, uid);
                const pendingCount = db.read().policial.exclusoes_pendentes.filter(x => String(x.uid) === uid).length;
                return u.respond(i, `RG de ${p38Mention(uid)} excluído. **${count} registro(s) policial(is)** removido(s); o cidadão já pode refazer seu RG.` + (pendingCount ? `\n⚠️ ${pendingCount} publicação(ões) ainda aguardam exclusão; o bot tentará novamente.` : ''));
            });
        }
        return false;
    }
    async function buttonHandler(i) {
        if (/^p38rgnew:[12]$/.test(i.customId)){await startSlot(i,Number(i.customId.slice(-1)));return true;}
        if (i.customId === 'rg_iniciar') {
            await start(i);
            return true;
        }
        if (i.customId === 'rg_continuar') {
            await continueButton(i);
            return true;
        }
        if (['rg_aprovar', 'rg_negar'].includes(i.customId)) {
            await reviewButton(i);
            return true;
        }
        return false;
    }
    async function modalHandler(i) {
        if (i.customId.startsWith('rg1:')) {
            await submit1(i);
            return true;
        }
        if (i.customId === 'rg2') {
            await submit2(i);
            return true;
        }
        if (i.customId.startsWith('rg_neg:')) {
            if (!u.isStaff(i))
                return u.deny(i, 'staff');
            await u.defer(i);
            const [, uid, mid] = i.customId.split(':');
            const msg = await u.fetchMsg(i.client, c.RG_STAFF_CHANNEL_ID, mid);
            return u.respond(i, await reject(i, uid, msg, u.value(i, 'motivo')));
        }
        return false;
    }
    async function clearDrafts() { const deadline = u.now() - c.RASCUNHO_VALIDADE_HORAS * 3600; const expired = Object.entries(db.read().rascunhos).filter(([uid, r]) => (r.criado_em || 0) < deadline).map(([uid]) => uid); if (expired.length)
        db.update(d => { for (const uid of expired)
            if ((d.rascunhos[uid]?.criado_em || 0) < deadline)
                delete d.rascunhos[uid]; }); }
    module.exports = { command: getCommand, button: buttonHandler, modalHandler, rgEmbed, checkCPF, generateCPF, cpfTaken, generateRG, validate, draft, clearDrafts, PAN, REVIEW, CONTINUE, locate };
};
// =============================================================
// SEÇÃO INTERNA: POLICE (antigo src/police.js)
// =============================================================
__embeddedFactories['police'] = function (module, exports, require) {
    'use strict';
    const { AttachmentBuilder, EmbedBuilder } = require('discord.js');
    const crypto = require('node:crypto');
    const c = require('./config'), db = require('./store'), u = require('./util');
    const TYPE = c.TIPOS_POLICIAIS;
    function currentRG(d, uid) { return u.mustApprovedRG(d, String(uid)); }
    function records(d, uid, rgNumber) { return Object.values(d.policial.registros).filter(r => String(r.uid) === String(uid) && r.rg_numero === rgNumber).sort((a, b) => (b.criado_em || 0) - (a.criado_em || 0) || String(b.id).localeCompare(String(a.id))); }
    function currentRecord(d, code) { const r = d.policial.registros[String(code).trim().toUpperCase()]; if (!r)
        throw Error('Registro policial não encontrado. Use o código POL000001.'); const rg = currentRG(d, r.uid); if (r.rg_numero !== rg.numero)
        throw Error('Registro de RG antigo; operação negada.'); return r; }
    function channelFor(type) { return type === 'multa' ? c.CANAL_MULTAS_ID : type === 'prisao' ? c.CANAL_PRISOES_ID : null; }
    function regEmbed(r, name) {
        let e = u.embed(`📑 ${TYPE[r.tipo] || 'Registro'} • RP`, '', 0x008080);
        u.field(e, 'Cidadão', String(name).slice(0, 100));
        u.field(e, 'Nº do RG', '`' + r.rg_numero + '`', true);
        u.field(e, 'Código', '`' + r.id + '`', true);
        u.field(e, 'Situação', (r.situacao || 'ativo').toUpperCase(), true);
        u.field(e, 'Descrição', r.descricao);
        if(r.tipo==='multa'&&r.valor_centavos)u.field(e,'💰 Valor da multa',`R$ ${(r.valor_centavos/100).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})}`,true);
        u.field(e, 'Local', r.local || 'Não informado', true);
        u.field(e, 'Informação adicional', r.extra || 'Não informada', true);
        u.field(e, 'Registrado por', `${p38Mention(r.autor_id)}`);
        u.field(e, 'Data', `<t:${Math.floor(r.criado_em)}:f>`);
        return e.setFooter({ text: `Gramado RP • ${r.id} • registro de personagem` });
    }
    function logEmbed(x) {
        let color = /erro|negado|recusad/i.test(x.status) ? 0xe74c3c : /concluído/i.test(x.status) ? 0x2ecc71 : 0x5865f2;
        const e = u.embed(`🚓 Auditoria policial • ${x.status}`, '', color);
        u.field(e, 'Comando / Ação', x.acao);
        u.field(e, 'Policial', `${p38Mention(x.autor_id)} (\`${x.autor_id}\`)`);
        if (x.origem_canal_id)
            u.field(e, 'Canal de origem', `<#${x.origem_canal_id}>`, true);
        if (x.alvo_id)
            u.field(e, 'Cidadão', `${p38Mention(x.alvo_id)} (\`${x.alvo_id}\`)`, true);
        if (x.codigo)
            u.field(e, 'Registro', `\`${x.codigo}\``, true);
        if (x.detalhes)
            u.field(e, 'Detalhes', x.detalhes.slice(0, 950));
        u.field(e, 'Data e hora', `<t:${Math.floor(x.quando)}:F>`);
        return e.setFooter({ text: `Gramado Brasil RP • Auditoria policial • ${x.id}` });
    }
    let runningLogs = false, retryLog = 0;
    async function flushLogs(client, limit = 8) {
        if (runningLogs || Date.now() < retryLog)
            return 0;
        runningLogs = true;
        try {
            const list = db.read().policial.logs_pendentes;
            if (!list.length)
                return 0;
            const ch = await u.channel(client, c.CANAL_LOGS_POLICIA_ID);
            if (u.isPublic(ch))
                throw Error('Canal de auditoria está visível a @everyone: logs não serão enviados.');
            let count = 0;
            for (const item of list.slice(0, limit)) {
                await ch.send({ embeds: [logEmbed(item)], allowedMentions: { parse: [] } });
                db.update(d => d.policial.logs_pendentes = d.policial.logs_pendentes.filter(x => x.id !== item.id));
                count++;
            }
            return count;
        }
        catch (e) {
            retryLog = Date.now() + 60000;
            console.warn('Logs policiais pendentes:', e.message);
            return 0;
        }
        finally {
            runningLogs = false;
        }
    }
    async function log(client, i, action, status = 'Comando utilizado', details = {}) {
        if (!i.guildId)
            return;
        const item = { id: `${i.id}-${crypto.randomUUID()}`, quando: u.now(), guild_id: String(i.guildId), autor_id: String(i.user.id), origem_canal_id: i.channelId || null, acao: String(action).slice(0, 120), status: String(status).slice(0, 100), alvo_id: details.alvo_id ? String(details.alvo_id) : null, codigo: details.codigo || null, detalhes: String(details.detalhes || '').slice(0, 950) };
        try {
            db.update(d => d.policial.logs_pendentes.push(item));
        }
        catch (e) {
            console.error('Não consegui salvar LOG policial:', e);
            return;
        }
        await flushLogs(client);
    }
    async function findPosted(ch, code, limit = 250) {
        let before;
        for (let n = 0; n < Math.ceil(limit / 100); n++) {
            const batch = await ch.messages.fetch({ limit: Math.min(100, limit - n * 100), ...(before ? { before } : {}) });
            if (!batch.size)
                break;
            for (const m of batch.values())
                if (m.author.id === ch.client.user.id && m.embeds?.some(e => e.footer?.text?.includes(`• ${code} •`)))
                    return m;
            before = batch.last()?.id;
            if (batch.size < 100)
                break;
        }
        return null;
    }
    async function syncPublic(client, reg) {
        const chId = channelFor(reg.tipo);
        if (!chId)
            return null;
        try {
            return await u.locked(`rguser:${reg.uid}`, async () => {
                const d = db.read(), r = d.policial.registros[reg.id], rg = d.rgs[String(reg.uid)];
                if (!r || !rg || (rg.status || 'aprovado') !== 'aprovado' || r.rg_numero !== rg.numero)
                    return '⚠️ A publicação não pôde ser sincronizada porque o RG ou registro foi alterado. Consulte novamente.';
                const ch = await u.channel(client, chId);
                let msg;
                if (r.mensagem_id)
                    try {
                        msg = await ch.messages.fetch(String(r.mensagem_id));
                    }
                    catch (e) {
                        if (e.code !== 10008)
                            throw e;
                    }
                if (!msg)
                    msg = await findPosted(ch, r.id);
                const em = regEmbed(r, rg.nome || `ID ${reg.uid}`);
                if (msg)
                    await msg.edit({ embeds: [em], allowedMentions: { parse: [] } });
                else
                    msg = await ch.send({ embeds: [em], allowedMentions: { parse: [] } });
                db.update(d => { if (d.policial.registros[r.id])
                    d.policial.registros[r.id].mensagem_id = msg.id; });
                return null;
            });
        }
        catch (e) {
            console.warn('Falha em publicação policial:', reg.id, e.message);
            return '⚠️ Registro salvo, mas a publicação no canal falhou. Use `/policial sincronizar` depois.';
        }
    }
    let cleanupRetry = 0;
    async function deletePublic(client, record) {
        const cid = channelFor(record.tipo);
        if (!cid)
            return true;
        const ch = await u.channel(client, cid);
        let msg;
        if (record.mensagem_id)
            try {
                msg = await ch.messages.fetch(String(record.mensagem_id));
            }
            catch (e) {
                if (e.code === 10008)
                    return true;
                throw e;
            }
        if (!msg)
            msg = await findPosted(ch, record.id, 500);
        if (!msg)
            return false;
        await msg.delete();
        return true;
    }
    async function clearDeleted(client, uid = null, limit = 20) {
        if (Date.now() < cleanupRetry)
            return 0;
        let count = 0, attempts = 0;
        for (const rec of db.read().policial.exclusoes_pendentes) {
            if (uid !== null && String(uid) !== String(rec.uid))
                continue;
            if (attempts++ >= limit)
                break;
            try {
                if (!(await deletePublic(client, rec))) {
                    cleanupRetry = Date.now() + 5 * 60 * 1000;
                    continue;
                }
                db.update(d => d.policial.exclusoes_pendentes = d.policial.exclusoes_pendentes.filter(x => x.id !== rec.id));
                count++;
            }
            catch (e) {
                console.warn('Falha ao apagar publicação policial:', rec.id, e.message);
                cleanupRetry = Date.now() + 5 * 60 * 1000;
            }
        }
        return count;
    }
    function historyEmbed(uid, rg, regs, page) {
        const e = u.embed('🚓 Consulta policial • Histórico integral', `**Cidadão:** ${rg.nome}\n**Discord:** ${p38Mention(uid)}\n**RG:** \`${rg.numero}\`\n**CPF do personagem:** \`${rg.cpf || 'RG antigo'}\`\n**Total de registros deste personagem:** ${regs.length}`, 0x1f3a70);
        for(const f of __load("documentos").consulta(uid,rg.numero))u.field(e,f.name,f.value);
        const part = regs.slice(page * 2, page * 2 + 2);
        for (const r of part) {
            u.field(e, `${r.id} · ${TYPE[r.tipo]} · ${r.situacao}`, r.descricao);
            u.field(e, 'Local, detalhes e responsável', `**Local:** ${r.local || '—'}\n**Adicional:** ${r.extra || '—'}\n**Responsável:** ${p38Mention(r.autor_id)} • <t:${Math.floor(r.criado_em)}:f>`);
        }
        if (!part.length)
            u.field(e, 'Nenhum registro', 'Este personagem não possui histórico policial.');
        return e.setFooter({ text: `Página ${page + 1}/${Math.max(1, Math.ceil(regs.length / 2))} • Apenas uso no RP` });
    }
    function historyButtons(uid, viewer, number, page, regs) {
        let max = Math.max(0, Math.ceil(regs.length / 2) - 1), base = `pol_page:${uid}:${viewer}:${number}:`;
        return [u.row(u.button(base + 'prev:' + Math.max(0, page - 1), '◀ Anterior', u.ButtonStyle.Secondary).setDisabled(page <= 0), u.button(base + 'next:' + Math.min(max, page + 1), 'Próxima ▶', u.ButtonStyle.Secondary).setDisabled(page >= max))];
    }
    function policeForm(uid, type, code, reg = {}) {
        const id = `pol_form:${uid}:${type}:${code || 'novo'}`;
        const fields = [
            ['descricao', 'Descrição do fato (RP)', { long: true, min: 8, max: 1000, value: reg.descricao }],
            ['local', 'Local da ocorrência', { max: 100, required: false, value: reg.local }],
            ['extra', 'Detalhes adicionais (opcional)', { long: true, max: 300, required: false, value: reg.extra }]
        ];
        if(type==='multa') fields.push(['valor','Valor da multa em R$ (ex.: 250,00)',{max:30,value:Number.isSafeInteger(reg.valor_centavos)&&reg.valor_centavos>0?(reg.valor_centavos/100).toFixed(2).replace('.',','):undefined}]);
        fields.push(['situacao', 'Situação: ativo, encerrado ou cancelado', { max: 10, value: reg.situacao || 'ativo' }]);
        return u.modal(id, `${code ? 'Editar' : 'Registrar'} ${TYPE[type] || 'Registro'}`,fields);
    }
    async function command(i) {
        if (i.commandName !== 'policial')
            return false;
        const sub = i.options.getSubcommand(), selected = i.options.getUser('pessoa'), code = i.options.getString('codigo'), type = i.options.getString('tipo');
        const person=selected&&u.isPolice(i)?{id:p38Target(i,selected)}:selected;
        const detail = { alvo_id: person?.id, codigo: code, detalhes: [type ? `Tipo: ${TYPE[type] || type}` : '', code ? `Código solicitado: ${code}` : ''].filter(Boolean).join(' | ') };
        if (!u.isPolice(i)) {
            await u.deny(i, 'police');
            await log(i.client, i, `/policial ${sub}`, 'Acesso negado', detail);
            return true;
        }
        // Modal deve ser a primeira resposta: nunca usar deferReply antes de showModal.
        if (sub === 'registrar' || sub === 'multar') {
            const tipoEfetivo=sub==='multar'?'multa':type;
            if (!TYPE[tipoEfetivo]) {
                await u.reply(i, 'Tipo inválido.');
                await log(i.client, i, `/policial ${sub}`, 'Validação recusada', detail);
                return true;
            }
            currentRG(db.read(),person.id);
            await i.showModal(policeForm(person.id, tipoEfetivo));
            await log(i.client, i, `/policial ${sub}`, 'Comando utilizado', detail);
            return true;
        }
        if (sub === 'editar') {
            let r;
            try {
                r = currentRecord(db.read(), code);
            }
            catch (e) {
                await u.reply(i, '⚠️ ' + e.message);
                await log(i.client, i, `/policial ${sub}`, 'Validação recusada', detail);
                return true;
            }
            await i.showModal(policeForm(r.uid, r.tipo, r.id, r));
            await log(i.client, i, `/policial ${sub}`, 'Comando utilizado', { ...detail, alvo_id: r.uid });
            return true;
        }
        if (sub === 'excluir') {
            let r;
            try {
                r = currentRecord(db.read(), code);
            }
            catch (e) {
                await u.reply(i, '⚠️ ' + e.message);
                await log(i.client, i, `/policial ${sub}`, 'Validação recusada', detail);
                return true;
            }
            await u.reply(i, { content: `⚠️ **Confirma excluir permanentemente ${r.id} (${TYPE[r.tipo]})?**`, components: [u.row(u.button(`pol_del_yes:${r.id}:${i.user.id}`, 'Confirmar exclusão', u.ButtonStyle.Danger), u.button(`pol_del_no:${r.id}:${i.user.id}`, 'Cancelar', u.ButtonStyle.Secondary))] });
            await log(i.client, i, `/policial ${sub}`, 'Comando utilizado', { ...detail, alvo_id: r.uid });
            return true;
        }
        await u.defer(i);
        if (sub === 'consultar') {
            await __load('documentos').syncTarget(i,p38Owner(person.id));
            const d = db.read(), rg = currentRG(d, person.id), all = records(d, person.id, rg.numero);
            const em=historyEmbed(person.id,rg,all,0);
            try{const found=await __load('rg').locate(i.client,rg);const photo=found.msg?.attachments?.first()?.url;if(photo)em.setThumbnail(photo);}catch{}
            await u.respond(i, { embeds: [em], components: historyButtons(person.id, i.user.id, rg.numero, 0, all), allowedMentions: { parse: [] } });
        }
        else if (sub === 'procurados') {
            const d = db.read(), rows = [];
            for (const r of Object.values(d.policial.registros)) {
                if (!['mandado', 'procurado'].includes(r.tipo) || r.situacao !== 'ativo')
                    continue;
                const rg = d.rgs[String(r.uid)];
                if (!rg || rg.status === 'processando' || rg.numero !== r.rg_numero)
                    continue;
                rows.push(`• ${p38Mention(r.uid)} — **${r.id}** — ${TYPE[r.tipo]} — ${r.descricao.slice(0, 80)}`);
            }
            if (!rows.length)
                await u.respond(i, 'Não há procurados com registros ativos.');
            else
                await u.respond(i, { content: `🚨 **${rows.length}** registro(s) de procurados/mandados ativos.`, files: [new AttachmentBuilder(Buffer.from(rows.join('\n'), 'utf8'), { name: 'procurados_rp.txt' })], allowedMentions: { parse: [] } });
        }
        else if (sub === 'sincronizar') {
            const r = currentRecord(db.read(), code);
            if (!channelFor(r.tipo))
                await u.respond(i, 'Esse tipo de registro é privado e não usa canal.');
            else {
                const err = await syncPublic(i.client, r);
                await u.respond(i, err || '✅ Publicação sincronizada.');
                await log(i.client, i, '/policial sincronizar • resultado', err ? 'Sincronização pendente' : 'Sincronização concluída', { alvo_id: r.uid, codigo: r.id, detalhes: err || 'Publicação atualizada' });
            }
        }
        else
            throw Error('Comando policial não reconhecido.');
        await log(i.client, i, `/policial ${sub}`, 'Comando utilizado', detail);
        return true;
    }
    async function modalHandler(i) {
        if (!i.customId.startsWith('pol_form:'))
            return false;
        try {
        if (!u.isPolice(i)) {
            await u.deny(i, 'police');
            await log(i.client, i, '/policial formulário', 'Acesso negado');
            return true;
        }
        await u.defer(i);
        const [_, uid, type, code] = i.customId.split(':');
        if (!/^[0-9]{15,22}$/.test(uid) || !TYPE[type])
            throw Error('Registro inválido.');
        const status = u.value(i, 'situacao').toLowerCase();
        if (!['ativo', 'encerrado', 'cancelado'].includes(status)) {
            await u.respond(i, 'Situação deve ser `ativo`, `encerrado` ou `cancelado`.');
            await log(i.client, i, '/policial formulário', 'Validação recusada', { alvo_id: uid, codigo: code });
            return true;
        }
        const valorMulta = type==='multa'?require('./economia').cent(u.value(i,'valor')):null;
        const description = u.value(i, 'descricao');
        if (description.length < 8 || description.length > 1000)
            throw Error('Descrição deve ter entre 8 e 1000 caracteres.');
        const loc = u.value(i, 'local'), extra = u.value(i, 'extra'), isEdit = code !== 'novo';
        let saved = db.update(d => {
            const rg = currentRG(d, uid);
            if (isEdit) {
                const r = currentRecord(d, code);
                if (String(r.uid) !== uid || r.tipo !== type)
                    throw Error('Registro alterado enquanto o formulário estava aberto.');
                Object.assign(r, { descricao: description, local: loc, extra, situacao: status, atualizado_em: u.now(), ...(type==='multa'?{valor_centavos:valorMulta}:{}) });
                return { ...r };
            }
            const n = ++d.policial.proximo_id;
            const id = `POL${String(n).padStart(6, '0')}`;
            const r = { id, tipo: type, uid, rg_numero: rg.numero, cpf: rg.cpf || '', autor_id: i.user.id, descricao: description, local: loc, extra, situacao: status, ...(type==='multa'?{valor_centavos:valorMulta}:{}), criado_em: u.now(), mensagem_id: null };
            d.policial.registros[id] = r;
            return { ...r };
        });
        const note = await syncPublic(i.client, saved);
        await log(i.client, i, `/policial ${isEdit ? 'editar' : 'registrar'} • confirmação`, isEdit ? 'Registro atualizado — concluído' : 'Registro criado — concluído', { alvo_id: uid, codigo: saved.id, detalhes: `Tipo: ${TYPE[type]} | Situação: ${status} | Local: ${loc || 'Não informado'} | Publicação: ${note ? 'pendente' : 'ok'}` });
        await u.respond(i, `✅ ${TYPE[type]} ${isEdit ? 'atualizado' : 'registrado'}: **${saved.id}**.${note ? '\n' + note : ''}${type==='multa'?`\n💰 Valor: R$ ${(saved.valor_centavos/100).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})} • Integrada ao Banrisul RP.`:''}`);
        if(type==='multa'&&saved.situacao==='ativo'){
            await u.dm(i.client,uid,{embeds:[u.embed('🚨 Banrisul RP • Nova multa policial',`Olá, cidadão! Uma multa foi ${isEdit?'atualizada':'registrada'} no seu RG.\n\n**Código:** \`${saved.id}\`\n**Valor:** R$ ${(saved.valor_centavos/100).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})}\n**Motivo:** ${saved.descricao.slice(0,600)}\n**Situação:** Pendente\n\n🏦 Para consultar e pagar, use \`/banco consultar\` → **Central de multas**.\n⚠️ Cobrança do Gramado Brasil Roleplay.`)] ,allowedMentions:{parse:[]}});
        }
        return true;
        } catch (e) {
            const [, uid, tipo, codigo] = i.customId.split(':');
            await log(i.client, i, `/policial ${codigo === 'novo' ? 'registrar' : 'editar'} • formulário`,
                'Erro no formulário', { alvo_id: uid, codigo: codigo === 'novo' ? null : codigo,
                    detalhes: `Tipo: ${tipo || '?'} | Erro: ${(e?.message || String(e)).slice(0, 700)}` }).catch(() => {});
            throw e;
        }
    }
    async function buttonHandler(i) {
        const id = i.customId;
        if (id.startsWith('pol_page:')) {
            if (!u.isPolice(i))
                return u.deny(i, 'police');
            const [, uid, viewer, number, action, pg] = id.split(':');
            if (!['prev', 'next'].includes(action))
                return u.reply(i, 'Este controle de paginação é antigo. Execute /policial consultar novamente.');
            if (i.user.id !== viewer)
                return u.reply(i, 'Esta consulta pertence a outro policial.');
            await __load('documentos').syncTarget(i,p38Owner(uid));
            const d = db.read(), rg = d.rgs[uid];
            if (!rg || rg.status === 'processando' || rg.numero !== number) {
                await i.update({ content: '🗑️ O RG foi excluído ou substituído. Histórico antigo indisponível.', embeds: [], components: [] });
                return true;
            }
            const all = records(d, uid, number), page = Math.max(0, Math.min(+pg || 0, Math.max(0, Math.ceil(all.length / 2) - 1)));
            await i.update({ embeds: [historyEmbed(uid, rg, all, page)], components: historyButtons(uid, viewer, number, page, all) });
            return true;
        }
        if (id.startsWith('pol_del_yes:') || id.startsWith('pol_del_no:')) {
            const [, code, viewer] = id.split(':');
            if (i.user.id !== viewer || !u.isPolice(i)) {
                await u.deny(i, 'police');
                await log(i.client, i, '/policial excluir • botão', 'Acesso negado', { codigo: code });
                return true;
            }
            if (id.startsWith('pol_del_no:')) {
                await i.update({ content: 'Exclusão cancelada.', components: [] });
                await log(i.client, i, '/policial excluir • confirmação', 'Exclusão cancelada', { codigo: code });
                return true;
            }
            await u.defer(i);
            const r = currentRecord(db.read(), code);
            const removed = db.update(d => { const cur = currentRecord(d, code); delete d.policial.registros[code]; if (channelFor(cur.tipo))
                d.policial.exclusoes_pendentes.push({ id: cur.id, uid: cur.uid, tipo: cur.tipo, mensagem_id: cur.mensagem_id || null }); return { ...cur }; });
            await clearDeleted(i.client, removed.uid);
            await log(i.client, i, '/policial excluir • confirmação', 'Registro excluído — concluído', { alvo_id: r.uid, codigo: r.id, detalhes: `Tipo: ${TYPE[r.tipo]}` });
            await u.respond(i, `🗑️ Registro **${r.id}** excluído. A publicação, se existir, está sendo removida do canal.`);
            return true;
        }
        return false;
    }
    module.exports = { command, modalHandler, button: buttonHandler, log, flushLogs, clearDeleted, syncPublic, records, currentRG, currentRecord, TYPE, channelFor };
};
// =============================================================
// SEÇÃO INTERNA: SSU (antigo src/ssu.js)
// =============================================================
__embeddedFactories['ssu'] = function (module, exports, require) {
    'use strict';
    const { EmbedBuilder } = require('discord.js');
    const c = require('./config'), db = require('./store'), u = require('./util');
    const retries = new Map();
    const allowed = k => Date.now() >= (retries.get(k) || 0);
    const retry = (k, s = c.RETENTATIVA_SEGUNDOS) => retries.set(k, Date.now() + s * 1000);
    function ssuMessage(on) {
        const ping = `<@&${c.PING_SSU_ROLE_ID}>`;
        return on ? [
            `# ${c.EMOJI_BRASAO} SERVIDOR ATIVO ${c.EMOJI_BRASAO}`,
            '<:Check:1576131396093878292> **Gramado Brasil Roleplay ONLINE!** 🇧🇷',
            '> 🎮 O servidor já está disponível para todos',
            '> os jogadores. Prepare seu personagem, entre',
            '> na cidade e venha viver novas experiências no',
            '> roleplay! 🔥',
            `🔑 **Código** \`${c.CODIGO_ERLC}\``,
            '',
            `🔔 ||${ping}||`
        ].join('\n') : [
            `# ${c.EMOJI_BRASAO} SERVIDOR DESATIVADO ${c.EMOJI_BRASAO}`,
            '',
            '<:X_:1576131414544486481> **Gramado Brasil Roleplay OFFLINE!** 🇧🇷',
            '> 🎮 O servidor foi encerrado temporariamente.',
            '> Agradecemos a todos que participaram e em',
            '> breve estaremos de volta com novas experiências',
            '> no roleplay! 🔥',
            '📌 **Fique atento aos próximos avisos.**',
            '',
            `🔔 ${ping}`
        ].join('\n');
    }
    async function switchSSU(client, on, actor) {
        return u.locked('ssu:estado', async () => {
            const original = db.read().ssu, next = on ? 'on' : 'off';
            if (original.estado === next)
                return false;
            const ch = await u.channel(client, c.SSU_CHANNEL_ID);
            const msg = await ch.send({ content: ssuMessage(on), allowedMentions: { parse: [], roles: [c.PING_SSU_ROLE_ID] } });
            try {
                db.update(d => { const s = d.ssu; const prev = s.mensagem_id; if (prev && prev !== msg.id && !s.antigos.includes(prev))
                    s.antigos.push(prev); s.estado = next; s.mensagem_id = msg.id; });
            }
            catch (e) {
                await msg.delete().catch(() => { });
                throw e;
            }
            await clearSSU(client);
            return true;
        });
    }
    async function clearSSU(client) {
        if (!allowed('ssu_limpeza'))
            return;
        const past = db.read().ssu.antigos || [];
        if (!past.length)
            return;
        const ch = await u.channel(client, c.SSU_CHANNEL_ID);
        for (const mid of past) {
            try {
                const m = await ch.messages.fetch(String(mid));
                await m.delete();
            }
            catch (e) {
                if (e.code !== 10008) {
                    console.warn('Limpeza SSU falhou:', e.message);
                    retry('ssu_limpeza');
                    continue;
                }
            }
            db.update(d => d.ssu.antigos = d.ssu.antigos.filter(x => String(x) !== String(mid)));
        }
    }
    function parseHours(raw) {
        if (!raw)
            return [...c.HORARIOS_PADRAO];
        const all = [];
        for (const p of raw.trim().split(/[,\s]+/)) {
            const m = p.match(/^(\d{1,2})(?:[:hH](\d{2})?)?$/);
            if (!m)
                return null;
            const hr = +m[1], mi = +(m[2] || 0);
            if (hr > 23 || mi > 59)
                return null;
            const s = `${String(hr).padStart(2, '0')}:${String(mi).padStart(2, '0')}`;
            if (!all.includes(s))
                all.push(s);
        }
        return all.length && all.length <= 3 ? all : null;
    }
    function voteEmbed(opts, end) {
        const lines = opts.map((v, i) => `${c.EMOJIS_VOTO[i]}・${v}`).join('\n');
        const e = new EmbedBuilder().setColor(0x5865f2).setDescription(`# ${c.EMOJI_BRASAO} VOTAÇÃO SSU ${c.EMOJI_BRASAO}\n\n📌・A próxima abertura do servidor já está sendo organizada, e queremos que a comunidade defina um horário em que permita a participação de todos vocês. Sua votação é essencial!\n\n**__Escolha apenas 1 (uma) das opções abaixo!__**\n\n${lines}\n\n🩵・Contamos com a colaboração de todos para garantirmos uma ótima SSU.\n\n🔑 **Código** \`${c.CODIGO_ERLC}\``);
        const time = new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }).format(new Date(end * 1000));
        return e.setFooter({ text: `Votação aberta até as ${time}` });
    }
    async function openVote(client, origin, choices, end) {
        return u.locked('ssu:votacao', async () => {
            if (db.read().votacao.atual)
                throw Error('Já existe uma votação aberta.');
            const ch = await u.channel(client, c.VOTACAO_CHANNEL_ID), msg = await ch.send({ content: `🔔 <@&${c.PING_SSU_ROLE_ID}>`, embeds: [voteEmbed(choices, end)], allowedMentions: { roles: [c.PING_SSU_ROLE_ID] } });
            try {
                db.update(d => d.votacao.atual = { mensagem_id: msg.id, origem: origin, opcoes: choices, encerra_em: end });
            }
            catch (e) {
                await msg.delete().catch(() => { });
                throw e;
            }
            for (const x of c.EMOJIS_VOTO.slice(0, choices.length))
                await msg.react(x).catch(e => console.warn('Falha ao colocar reação:', e.message));
            return msg;
        });
    }
    async function historicalVoteResult(ch, mid) {
        let after = String(mid);
        for (let page = 0; page < 100; page++) {
            const messages = await ch.messages.fetch({ limit: 100, after });
            if (!messages.size)
                return null;
            for (const m of messages.values())
                if (m.author.id === ch.client.user.id && m.embeds.some(e => e.footer?.text === `Votação ID: ${mid}`))
                    return m;
            const sorted = [...messages.values()].sort((a, b) => BigInt(a.id) < BigInt(b.id) ? -1 : 1);
            const last = sorted.at(-1).id;
            if (last === after)
                break;
            after = last;
            if (messages.size < 100)
                break;
        }
        return null;
    }
    async function voteCount(message, choices) {
        const votes = choices.map(() => 0), perUser = new Map(), emojis = c.EMOJIS_VOTO.slice(0, choices.length);
        for (const reaction of message.reactions.cache.values()) {
            const emo = reaction.emoji.name, index = emojis.indexOf(emo);
            if (index < 0)
                continue;
            let after;
            for (let page = 0; page < 100; page++) {
                const users = await reaction.users.fetch({ limit: 100, ...(after ? { after } : {}) });
                if (!users.size)
                    break;
                for (const user of users.values())
                    if (!user.bot) {
                        if (!perUser.has(user.id))
                            perUser.set(user.id, new Set());
                        perUser.get(user.id).add(emo);
                    }
                const sorted = [...users.keys()].sort((a, b) => BigInt(a) < BigInt(b) ? -1 : 1);
                after = sorted.at(-1);
                if (users.size < 100)
                    break;
            }
        }
        let duplicates = 0;
        for (const choices of perUser.values()) {
            if (choices.size !== 1) {
                duplicates++;
                continue;
            }
            votes[emojis.indexOf([...choices][0])]++;
        }
        return { votes, duplicates };
    }
    async function closeVote(client) {
        return u.locked('ssu:votacao', async () => {
            const vote = db.read().votacao.atual;
            if (!vote)
                return false;
            const ch = await u.channel(client, c.VOTACAO_CHANNEL_ID);
            const clear = () => db.update(d => { if (String(d.votacao.atual?.mensagem_id) === String(vote.mensagem_id))
                d.votacao.atual = null; });
            if (vote.resultado_id) {
                clear();
                return true;
            }
            if (await historicalVoteResult(ch, vote.mensagem_id)) {
                clear();
                return true;
            }
            let msg;
            try {
                msg = await ch.messages.fetch(String(vote.mensagem_id));
            }
            catch (e) {
                if (e.code === 10008) {
                    clear();
                    return true;
                }
                throw e;
            }
            const { votes, duplicates } = await voteCount(msg, vote.opcoes);
            const max = Math.max(0, ...votes), winners = vote.opcoes.filter((_, i) => votes[i] === max);
            const winner = max === 0 ? null : winners.length === 1 ? winners[0] : c.EMPATE_REGRA === 'mais_cedo' ? [...winners].sort()[0] : null;
            let summary = max === 0 ? 'Ninguém votou, portanto o SSU **não será aberto** por esta votação.' :
                winners.length > 1 && !winner ? `⚖️ **Empate** entre ${winners.join(', ')}. A staff deve decidir e usar **/ssu on**.` :
                    winner ? `🏆 Horário vencedor: **${winner}**. A staff pode ligar o SSU usando **/ssu on**.` : 'Sem resultado.';
            if (duplicates)
                summary += `\n⚠️ ${duplicates} pessoa(s) votaram em mais de uma opção e foram ignoradas.`;
            const lines = vote.opcoes.map((v, i) => `${c.EMOJIS_VOTO[i]}・${v} — **${votes[i]}** voto(s)`).join('\n');
            const em = new EmbedBuilder().setTitle('📊 Resultado da votação').setColor(0xffcc33).setDescription(lines + '\n\n' + summary).setFooter({ text: `Votação ID: ${vote.mensagem_id}` });
            try {
                const old = new EmbedBuilder(msg.embeds[0].toJSON()).setFooter({ text: 'Votação encerrada' });
                await msg.edit({ embeds: [old] });
            }
            catch (e) {
                console.warn('Não pude marcar votação como encerrada:', e.message);
            }
            const posted = await ch.send({ embeds: [em], allowedMentions: { parse: [] } });
            db.update(d => { if (String(d.votacao.atual?.mensagem_id) === String(vote.mensagem_id))
                d.votacao.atual.resultado_id = posted.id; });
            clear();
            return true;
        });
    }
    async function cancelVote(client) {
        return u.locked('ssu:votacao', async () => {
            const v = db.read().votacao.atual;
            if (!v)
                return false;
            if (v.resultado_id)
                throw Error('Esta votação já teve resultado.');
            const ch = await u.channel(client, c.VOTACAO_CHANNEL_ID);
            if (await historicalVoteResult(ch, v.mensagem_id))
                throw Error('Resultado já publicado; não pode cancelar.');
            try {
                const msg = await ch.messages.fetch(String(v.mensagem_id));
                await msg.delete();
            }
            catch (e) {
                if (e.code !== 10008)
                    throw e;
            }
            db.update(d => { if (String(d.votacao.atual?.mensagem_id) === String(v.mensagem_id))
                d.votacao.atual = null; });
            return true;
        });
    }
    async function reactionAdd(reaction, user) {
        if (user.bot)
            return;
        try {
            if (reaction.partial)
                await reaction.fetch();
            const v = db.read().votacao.atual;
            if (!v || String(reaction.message.id) !== String(v.mensagem_id))
                return;
            const valid = c.EMOJIS_VOTO.slice(0, v.opcoes.length), pick = reaction.emoji.name, msg = reaction.message;
            if (msg.partial)
                await msg.fetch();
            if (!valid.includes(pick)) {
                await reaction.users.remove(user.id);
                return;
            }
            for (const item of msg.reactions.cache.values())
                if (valid.includes(item.emoji.name) && item.emoji.name !== pick)
                    await item.users.remove(user.id).catch(() => { });
        }
        catch (e) {
            console.warn('Não pude ajustar reação da votação:', e.message);
        }
    }
    async function command(i) {
        if (!['ssu', 'votacao'].includes(i.commandName))
            return false;
        if (!u.isStaff(i))
            return u.deny(i, 'staff');
        const sub = i.options.getSubcommand();
        await u.defer(i);
        if (i.commandName === 'ssu') {
            const changed = await switchSSU(i.client, sub === 'on', `${p38Mention(i.user.id)}`);
            return u.respond(i, changed ? `SSU ${sub === 'on' ? 'ligado' : 'fechado'}!` : `SSU já estava ${sub === 'on' ? 'ligado' : 'fechado'}.`);
        }
        if (sub === 'manual') {
            if (db.read().votacao.atual)
                return u.respond(i, 'Já existe votação aberta. Use `/votacao cancelar`.');
            const choices = parseHours(i.options.getString('horarios'));
            if (!choices)
                return u.respond(i, 'Horários inválidos. Exemplo: `13:00 17:30 18:30`.');
            await openVote(i.client, 'manual', choices, u.now() + c.VOTACAO_MANUAL_MINUTOS * 60);
            return u.respond(i, `Votação aberta por ${c.VOTACAO_MANUAL_MINUTOS} minutos. O SSU será ligado manualmente.`);
        }
        if (sub === 'cancelar') {
            const yes = await cancelVote(i.client);
            return u.respond(i, yes ? 'Votação cancelada.' : 'Não havia votação aberta.');
        }
        return false;
    }
    async function scheduled(client) {
        const v = db.read().votacao.atual;
        if (v && u.now() >= v.encerra_em && allowed('encerrar'))
            try {
                await closeVote(client);
            }
            catch (e) {
                retry('encerrar');
                console.error('Falha ao encerrar votação:', e);
            }
        if (allowed('ssu_limpeza'))
            try {
                await clearSSU(client);
            }
            catch (e) {
                retry('ssu_limpeza');
                console.error('Falha ao limpar SSU:', e);
            }
    }
    module.exports = { command, switchSSU, clearSSU, openVote, cancelVote, closeVote, reactionAdd, scheduled, parseHours, voteEmbed };
};
// =============================================================
// SEÇÃO INTERNA: ADMIN (antigo src/admin.js)
// =============================================================
__embeddedFactories['admin'] = function (module, exports, require) {
    'use strict';
    const { AttachmentBuilder, EmbedBuilder, PermissionFlagsBits } = require('discord.js');
    const c = require('./config'), db = require('./store'), u = require('./util'), ssu = require('./ssu');
    function adminRows() {
        const b = (id, t, emoji, style = u.ButtonStyle.Secondary) => u.button('gb_admin_' + id, t, style, emoji);
        return [
            u.row(b('atualizar', 'Atualizar', '🔄'), b('solicitacoes', 'Solicitações', '📥', u.ButtonStyle.Primary), b('rg', 'RG', '🪪', u.ButtonStyle.Primary), b('policia', 'Polícia', '🚓', u.ButtonStyle.Primary)),
            u.row(b('ssu', 'SSU', '📡', u.ButtonStyle.Success), b('votacao', 'Votação', '🗳️', u.ButtonStyle.Success), b('cargos', 'Cargos', '🏷️'), b('punicoes', 'Punições', '⚠️')),
            u.row(b('backup', 'Backup de dados', '💾'), b('estatisticas', 'Estatísticas / Falhas', '📊'))
        ];
    }
    function dashboard() {
        const d = db.read(), p = Object.values(d.policial.registros), warnings = Object.values(d.punicoes).reduce((a, b) => a + (Array.isArray(b) ? b.length : 0), 0);
        const novos = Object.values(d.disciplina?.registros||{}).filter(x=>x.estado==='ativa').length;
        const e = u.embed('⚙️ Gramado Brasil Roleplay — Painel Administrativo', 'Use os botões para acompanhar e gerenciar o servidor.\n**Acesso restrito aos cargos administrativos autorizados.**', 0x166534);
        for (const [label, count] of [['📥 Whitelist pendentes', Object.keys(d.pendentes).length], ['🪪 RG pendentes', Object.keys(d.rg_pendentes).length], ['✅ RG aprovados', Object.values(d.rgs).filter(r => r.status !== 'processando').length], ['🚔 Registros policiais', p.length], ['⚠️ Disciplina (novos / legados)', novos + ' / ' + warnings], ['📡 SSU', (d.ssu.estado || 'Sem estado').toUpperCase()], ['🗳️ Votação', d.votacao.atual ? 'Aberta' : 'Fechada'], ['🛠️ Falhas recentes', d.falhas.length]])
            u.field(e, label, String(count), true);
        return e.setFooter({ text: 'Dados sob demanda • Botões protegidos por cargo' });
    }
    function requests(gid) {
        const d = db.read();
        const base = `https://discord.com/channels/${gid}`;
        const wl = Object.entries(d.pendentes).slice(0, 15).map(([uid, mid]) => `• ${p38Mention(uid)} — [Abrir pedido](${base}/${c.STAFF_CHANNEL_ID}/${mid})`).join('\n') || 'Nenhuma';
        const rg = Object.entries(d.rg_pendentes).slice(0, 15).filter(([k, p]) => p.msg_id).map(([uid, p]) => `• ${p38Mention(uid)} — [Abrir pedido](${base}/${c.RG_STAFF_CHANNEL_ID}/${p.msg_id})`).join('\n') || 'Nenhum';
        return (`**Whitelist (${Object.keys(d.pendentes).length}):**\n${wl}\n\n**RG (${Object.keys(d.rg_pendentes).length}):**\n${rg}\n\nOs links levam aos botões de aprovação e negativa.`).slice(0, 3900);
    }
    async function command(i) {
        if (i.commandName !== 'painel' || i.options.getSubcommand(false) !== 'adm')
            return false;
        if (u.adminLevel(i) < 2)
            return u.deny(i, 'admin');
        if (u.isPublic(i.channel))
            return u.reply(i, '⚠️ Use este comando em um canal **privado** da administração; @everyone não pode ver o canal.');
        await u.defer(i);
        const previous = db.read().admin_paineis[i.guildId];
        let msg = null;
        if (previous?.canal_id === i.channelId)
            try {
                msg = await i.channel.messages.fetch(String(previous.msg_id));
            }
            catch { }
        if (msg)
            await msg.edit({ embeds: [dashboard()], components: adminRows() });
        else
            msg = await i.channel.send({ embeds: [dashboard()], components: adminRows(), allowedMentions: { parse: [] } });
        db.update(d => d.admin_paineis[i.guildId] = { canal_id: i.channelId, msg_id: msg.id });
        if (previous && String(previous.msg_id) !== msg.id) {
            try {
                const old = await u.fetchMsg(i.client, previous.canal_id, previous.msg_id);
                await old.delete();
            }
            catch (e) {
                console.warn('Painel antigo não apagado:', e.message);
            }
        }
        await msg.pin('Painel administrativo fixo Gramado RP').catch(() => { });
        return u.respond(i, `✅ Painel administrativo configurado em <#${i.channelId}>.`);
    }
    function adminButtons() {
        const b = (id, txt, style = u.ButtonStyle.Secondary) => u.button('gb_action_' + id, txt, style);
        return { ssu: [u.row(b('ssu_on', 'SSU ON', u.ButtonStyle.Success), b('ssu_off', 'SSU OFF', u.ButtonStyle.Danger))],
            vote: [u.row(b('vote_open', 'Abrir votação padrão', u.ButtonStyle.Success), b('vote_cancel', 'Cancelar votação', u.ButtonStyle.Danger))],
            roles: [u.row(b('role_add', 'Adicionar cargo', u.ButtonStyle.Success), b('role_del', 'Remover cargo', u.ButtonStyle.Danger))],
            punish: [u.row(b('warn_add', 'Advertir', u.ButtonStyle.Danger), b('warn_list', 'Consultar advertências'))] };
    }
    function roleModal(add) {
        return u.modal(add ? 'gb_modal_role_add' : 'gb_modal_role_del', add ? 'Adicionar cargo' : 'Remover cargo', [
            ['usuario', 'ID do membro', { max: 22 }], ['cargo', 'ID do cargo', { max: 22 }]
        ]);
    }
    function warnModal(add) {
        return add ? u.modal('gb_modal_warn_add', 'Advertência administrativa', [
            ['alvo', 'ID do membro', { max: 22 }], ['motivo', 'Motivo', { long: true, min: 8, max: 700 }]
        ]) : u.modal('gb_modal_warn_list', 'Consultar advertências', [['alvo', 'ID do membro', { max: 22 }]]);
    }
    async function button(i) {
        const id = i.customId;
        if (id.startsWith('gb_action_')) {
            const action = id.slice('gb_action_'.length);
            const lvl = action.startsWith('role_') ? 4 : action.startsWith('warn_') ? action === 'warn_add' ? 3 : 2 : 3;
            if (u.adminLevel(i) < lvl)
                return u.deny(i, 'admin');
            if (action === 'role_add' || action === 'role_del') {
                await i.showModal(roleModal(action === 'role_add'));
                return true;
            }
            if (action === 'warn_add' || action === 'warn_list')
                return u.reply(i, 'O registro antigo de advertências foi desativado para exigir provas. Use **/punir** ou **/historico**. Os registros antigos permanecem salvos.');
            await u.defer(i);
            if (action === 'ssu_on' || action === 'ssu_off') {
                const yes = action === 'ssu_on', change = await ssu.switchSSU(i.client, yes, `${p38Mention(i.user.id)}`);
                return u.respond(i, change ? '✅ SSU atualizado.' : 'O SSU já estava nesse estado.');
            }
            if (action === 'vote_open') {
                await ssu.openVote(i.client, 'painel', [...c.HORARIOS_PADRAO], u.now() + c.VOTACAO_MANUAL_MINUTOS * 60);
                return u.respond(i, '✅ Votação padrão aberta.');
            }
            if (action === 'vote_cancel') {
                const result = await ssu.cancelVote(i.client);
                return u.respond(i, result ? '✅ Votação cancelada.' : 'Não há votação aberta.');
            }
            throw Error('Botão administrativo desconhecido.');
        }
        if (!id.startsWith('gb_admin_'))
            return false;
        if (u.adminLevel(i) < 2)
            return u.deny(i, 'admin');
        const current = db.read().admin_paineis[i.guildId];
        if (!current || String(current.msg_id) !== String(i.message.id) || String(current.canal_id) !== i.channelId)
            return u.reply(i, 'Este painel foi substituído. Use o painel administrativo mais recente.');
        const key = id.slice('gb_admin_'.length), levels = { ssu: 3, votacao: 3, cargos: 4, punicoes: 2, backup: 5 };
        if (u.adminLevel(i) < (levels[key] || 2))
            return u.deny(i, 'admin');
        if (key === 'atualizar') {
            await i.update({ embeds: [dashboard()], components: adminRows() });
            return true;
        }
        if (key === 'solicitacoes')
            return u.reply(i, { content: requests(i.guildId), allowedMentions: { parse: [] } });
        if (key === 'rg') {
            const d = db.read();
            return u.reply(i, `🪪 **RGs cadastrados:** ${Object.keys(d.rgs).length}\n**Pedidos pendentes:** ${Object.keys(d.rg_pendentes).length}\nUse /rg, /rg-editar, /rg-apagar e /rg-verificar.`);
        }
        if (key === 'policia') {
            const regs = Object.values(db.read().policial.registros), by = Object.entries(c.TIPOS_POLICIAIS).map(([k, v]) => `• ${v}: **${regs.filter(r => r.tipo === k).length}**`).join('\n');
            return u.reply(i, `🚓 **Registros policiais: ${regs.length}**\n${by}\n\nOs policiais usam /policial consultar, registrar, editar, excluir e procurados. Apenas multas e prisões são públicas.`);
        }
        const btn = adminButtons();
        if (key === 'ssu')
            return u.reply(i, { content: 'Gerenciar estado do SSU:', components: btn.ssu });
        if (key === 'votacao')
            return u.reply(i, { content: 'Gerenciar votação do SSU:', components: btn.vote });
        if (key === 'cargos')
            return u.reply(i, { content: 'Gerenciar cargos comuns. Cargos administrativos estão protegidos.', components: btn.roles });
        if (key === 'punicoes')
            return u.reply(i, '**Sistema Disciplinar GBRP**\nUse **/punir** para aplicar punições com evidências obrigatórias e **/historico** para consultar registros. A direção utiliza **/punicao remover** e **/punicao arquivar**. Os registros legados estão preservados.');
        if (key === 'backup') {
            await u.defer(i);
            db.backup('painel_admin');
            const data = db.exportState();
            return u.respond(i, { content: '💾 Backup do estado atual do bot. Guarde em local seguro.', files: [new AttachmentBuilder(data, { name: 'backup_gramado.json' })] });
        }
        if (key === 'estatisticas') {
            const d = db.read(), recent = d.falhas.slice(-5).map(x => `• ${x.tipo || '?'}: ${(x.detalhe || '').slice(0, 130)}`).join('\n') || 'Nenhuma falha registrada.';
            return u.reply(i, `📊 **Estatísticas do bot**\nWhitelist pendentes: **${Object.keys(d.pendentes).length}**\nRGs aprovados: **${Object.values(d.rgs).filter(r => r.status !== 'processando').length}**\nRegistros policiais: **${Object.keys(d.policial.registros).length}**\nAdvertências: **${Object.values(d.punicoes).reduce((a, b) => a + (Array.isArray(b) ? b.length : 0), 0)}**\n\n**Últimas falhas:**\n${recent}`);
        }
        throw Error('Botão não reconhecido.');
    }
    async function modalHandler(i) {
        if (!i.customId.startsWith('gb_modal_'))
            return false;
        if (i.customId === 'gb_modal_warn_add' || i.customId === 'gb_modal_warn_list')
            return u.reply(i, 'Os formulários antigos foram desativados. Use /punir ou /historico.');
        const k = i.customId.slice(9), isRole = k.startsWith('role_'), level = isRole ? 4 : k === 'warn_add' ? 3 : 2;
        if (u.adminLevel(i) < level)
            return u.deny(i, 'admin');
        const uid = u.value(i, isRole ? 'usuario' : 'alvo');
        if (!/^\d{15,22}$/.test(uid))
            return u.reply(i, 'ID numérico de membro inválido.');
        if (k === 'warn_list') {
            await u.defer(i);
            const list = db.read().punicoes[uid] || [];
            if (!list.length)
                return u.respond(i, 'Nenhuma advertência registrada para essa pessoa.');
            const out = list.map((r, j) => `**#${j + 1}** — ${r.tipo || 'advertencia'} • <t:${Math.floor(r.criado_em)}:f>\n**Motivo:** ${r.motivo}\n**Responsável:** ${p38Mention(r.responsavel)}`).join('\n\n');
            return u.respond(i, `⚠️ Advertências de ${p38Mention(uid)}:\n${u.maxText(out, 1700)}`);
        }
        await u.defer(i);
        const member = await i.guild.members.fetch(uid);
        if (!member)
            throw Error('Membro não encontrado.');
        if (k === 'warn_add') {
            const reason = u.value(i, 'motivo');
            if (reason.length < 8)
                throw Error('Motivo muito curto.');
            const num = db.update(d => { if (!Array.isArray(d.punicoes[uid]))
                d.punicoes[uid] = []; d.punicoes[uid].push({ tipo: 'advertencia', motivo: reason, criado_em: u.now(), responsavel: i.user.id }); return d.punicoes[uid].length; });
            await u.respond(i, `✅ Advertência #${num} registrada para ${p38Mention(uid)}.`);
            await u.dm(i.client, uid, `⚠️ Você recebeu uma advertência em Gramado Brasil Roleplay.\nMotivo: ${reason}`);
            return true;
        }
        if (['role_add', 'role_del'].includes(k)) {
            const rid = u.value(i, 'cargo');
            if (!/^\d{15,22}$/.test(rid))
                return u.respond(i, 'ID de cargo inválido.');
            const role = i.guild.roles.cache.get(rid);
            if (!role || role.managed || role.id === i.guild.id)
                throw Error('Cargo inexistente, gerenciado ou padrão.');
            if (c.ADMIN_ROLE_LEVELS[rid] || role.permissions.has(PermissionFlagsBits.Administrator))
                throw Error('Cargos administrativos não podem ser gerenciados aqui.');
            const botMember = await i.guild.members.fetchMe();
            if (!botMember.permissions.has(PermissionFlagsBits.ManageRoles) || role.position >= botMember.roles.highest.position)
                throw Error('Cargo está acima do bot, ou falta Gerenciar Cargos.');
            const invoker = await i.guild.members.fetch(i.user.id);
            if (i.guild.ownerId !== i.user.id && role.position >= invoker.roles.highest.position)
                throw Error('Você não pode gerenciar cargo igual ou superior ao seu.');
            if (k === 'role_add')
                await member.roles.add(role, `Painel: ${i.user.id}`);
            else
                await member.roles.remove(role, `Painel: ${i.user.id}`);
            return u.respond(i, `✅ Cargo **${role.name}** ${k === 'role_add' ? 'adicionado a' : 'removido de'} ${p38Mention(uid)}.`);
        }
        return false;
    }
    module.exports = { command, button, modalHandler, dashboard, adminRows };
};
// =============================================================
// SEÇÃO INTERNA: BANRISUL RP / BVG / INTELIGÊNCIA FINANCEIRA
// =============================================================
__embeddedFactories['economia'] = function(module, exports, require) {
'use strict';
const crypto = require('node:crypto');
const { EmbedBuilder, ActionRowBuilder, ButtonBuilder, ButtonStyle, ModalBuilder, TextInputBuilder, TextInputStyle, StringSelectMenuBuilder, UserSelectMenuBuilder, MessageFlags } = require('discord.js');
const db = require('./store'), baseUtil = require('./util'), cfg = require('./config');
// V34: apresentação única para a economia. Não altera regras ou dados financeiros.
const V2_FLAG=32768, EP_FLAG=64;
const v2Json=x=>typeof x?.toJSON==='function'?x.toJSON():x;
function visualMoney(content){
 const text=String(content??'');
 const pattern=/(\*\*)?([+−-]?R\$[ \u00a0\u202f]+\d+(?:\.\d{3})*,\d{2})(\*\*)?/g;
 return text.split(/(`+[^`]*`+|https?:\/\/[^\s>]+|\]\([^\n)]*\))/g).map((part,index)=>index%2?part:part.replace(pattern,(all,open,value,close)=>open&&close?'`'+value+'`':(open||'')+'`'+value+'`'+(close||''))).join('');
}
const v2Text=content=>({type:10,content:visualMoney(content)});
const v2Divider=()=>({type:14,divider:true,spacing:1});
const countComponents=xs=>xs.reduce((n,x)=>n+1+(x.components?countComponents(x.components):0)+(x.accessory?1:0),0);
function economyVisual(input,{edit=false}={}){
 const p=typeof input==='string'?{content:input}:input;
 if(!p||MessageFlags.IsComponentsV2!==V2_FLAG)return p;
 if((Number(p.flags||0)&V2_FLAG)!==0)return p;
 const embeds=(p.embeds||[]).map(v2Json),rows=(p.components||[]).map(v2Json);
 // Relatórios excepcionais continuam legíveis no formato anterior; nunca cortar dados.
 if(embeds.length>1||rows.some(x=>x.type!==1)||p.poll||p.stickers?.length)return p;
 const e=embeds[0], top=[], body=[];
 if(p.content&&e)top.push(v2Text(String(p.content)));
 const text=String(e?.description||(!e?p.content||'':'')).replace(/^━{8,}\s*$/gm,'').trim();
 if(e?.title)body.push(v2Text('# '+e.title));
 if(text)body.push(v2Text(text));
 const fields=e?.fields||[];let compact=[];
 function flush(){if(compact.length){body.push(v2Divider(),v2Text(compact.join('\n')));compact=[];}}
 for(const f of fields){
  if(f.inline){compact.push('**'+f.name+'** • '+f.value);continue;}
  flush();body.push(v2Divider(),v2Text('## '+f.name+'\n'+f.value));
 }flush();
 if(e?.image?.url)body.push({type:12,items:[{media:{url:e.image.url}}]});
 if(e?.thumbnail?.url)body.push({type:12,items:[{media:{url:e.thumbnail.url}}]});
 if(rows.length){if(body.length)body.push(v2Divider());body.push(...rows);}
 if(e?.footer?.text)body.push(v2Divider(),v2Text('-# '+e.footer.text));
 if(!body.length)return p;
 const color=Number.isInteger(e?.color)?e.color:0x00569b;
 const container={type:17,accent_color:color,components:body};top.push(container);
 const chars=()=>top.reduce((n,x)=>n+(x.type===10?x.content.length:(x.components||[]).reduce((a,y)=>a+(y.type===10?y.content.length:0),0)),0);
 if(countComponents(top)>40){ // Compacta divisórias e textos, nunca controles.
  const texts=body.filter(x=>x.type===10).map(x=>x.content).join('\n\n');
  container.components=[...(texts?[v2Text(texts)]:[]),...body.filter(x=>![10,14].includes(x.type))];
 }
 if(chars()>4000||countComponents(top)>40){console.warn('[economia/V34] Relatório excede limite V2; usando formato clássico sem cortar dados.');return p;}
 const {content,embeds:unused,components,flags,...rest}=p;
 const out={...rest,flags:Number(flags||0)|V2_FLAG,components:top};
 // Texto de embed não disparava menções; não introduzir pings na migração.
 if(!out.allowedMentions)out.allowedMentions={parse:[]};
 if(edit){out.content=null;out.embeds=[];}
 return out;
}
const u={...baseUtil,
 reply:async(i,p,ephemeral=true)=>{
  const out=economyVisual(p);
  if(!(Number(out?.flags||0)&V2_FLAG))return baseUtil.reply(i,p,ephemeral);
  if(ephemeral)out.flags|=EP_FLAG;
  return i.deferred||i.replied?i.followUp(out):i.reply(out);
 },
 dm:(client,uid,p)=>baseUtil.dm(client,uid,economyVisual(p))
};
const ecoSend=(ch,p)=>ch.send(economyVisual(p));
async function ecoEdit(msg,p){
 const out=economyVisual(p,{edit:true});
 if((Number(msg.flags?.bitfield||0)&V2_FLAG)&&!(Number(out?.flags||0)&V2_FLAG))throw Error('Mensagem V2 não aceita retorno ao formato clássico.');
 return msg.edit(out);
}

const C = Object.freeze({
 admins:['1531425079920037988','1531410769223221289','1531410607939649568'],
 fac:'1531416010328899755', judges:['1531421996473385091','1531421767950930041','1531420294474891264','1531420673233260686'],
 registro:'1575286184886804771', intel:'1575286242902548622', audit:'1575286296094572544', bolsa:'1575286341850234880'
});
const money = n=>(n<0?'-':'')+'R$ '+(Math.abs(n)/100).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2});
const id = p=>p+'-'+crypto.randomBytes(5).toString('hex').toUpperCase();
const cent = s=>{const t=String(s).trim().replace(/^R\$\s*/i,'').replace(/\s/g,'');let v;if(/^\d+(\.\d{3})*,\d{1,2}$/.test(t)) v=t.replace(/\./g,'').replace(',','.');else if(/^\d+(,\d{3})*\.\d{1,2}$/.test(t))v=t.replace(/,/g,'');else if(/^\d{1,3}(?:\.\d{3})+$/.test(t))v=t.replace(/\./g,'');else if(/^\d{1,3}(?:,\d{3})+$/.test(t))v=t.replace(/,/g,'');else if(/^\d+(?:[.,]\d{1,2})?$/.test(t))v=t.replace(',','.');else throw Error('Valor inválido. Exemplos: 2500,00 ou 200000');const [a,b='']=v.split('.');const n=Number(a)*100+Number((b+'00').slice(0,2));if(!Number.isSafeInteger(n)||n<=0||n>1e12)throw Error('Valor fora do limite permitido.');return n;};
const roles=i=>u.memberRoles?u.memberRoles(i):(i.member?.roles?.cache?[...i.member.roles.cache.keys()]:Array.isArray(i.member?.roles)?i.member.roles:[]);
const has=(i,arr)=>!!i.guildId && roles(i).some(x=>arr.includes(x));
const adm=i=>!i.p38Prefix&&has(i,C.admins), judge=i=>has(i,C.judges)||adm(i), magistrate=i=>has(i,C.judges), fac=i=>has(i,[C.fac]), investigator=i=>has(i,[cfg.POLICIAL_ROLE_IDS.PC,cfg.POLICIAL_ROLE_IDS.PF]);
const E=(title,description='',color=0x00569b)=>new EmbedBuilder().setColor(color).setTitle(title).setDescription(description).setFooter({text:'Gramado Brasil Roleplay • Banrisul RP'});
const EMOJI={facinstrucoes:'📖',bvginstrucoes:'📖',debitolimpo:'💸',encerrarconta:'🗑️',registrar:'🏦',bankinfo:'📖',pix:'💸',extrato:'📜',invest:'📈',multas:'🚨',atualizar:'🔄',painelpublico:'📢',empresaadd:'🏢',listar:'📊',assalto:'💰',addlimpo:'💵',staffdiv:'🪙',investigacoes:'🔍',suspenderativo:'⛔',empresaslista:'📋',configempresas:'⚙️',divpedido:'🪙',empix:'💸',pagarmulta:'✅',buy:'🛒',sell:'💰',orders:'📑',wallet:'💼',v35_center:'📊',v35_fixed:'🏦',v35_apply:'💵',v35_redeem:'💸',v35_crypto:'🪙',v35_cwallet:'👛',v35_chist:'📜',v35_chart:'📉',v35_cb:'🛒',v35_cs:'💰',v35_ct:'🔁',v35_salary:'💵',v35_staff:'⚙️',v35_salaryadmin:'🧾',v35_rates:'📈',v35_fee:'🪙',v35_newcoin:'➕',v35_suspend:'⛔',v35_salaryrole:'👤',v35_salaryschedule:'🗓️',v35_salarytoggle:'⏯️',v35_salarymanual:'💵',v35_inspect:'🔍',v35_salarylogs:'📚',casino_admin:'🎰',casino_dice:'🎲',casino_cards:'🃏',casino_slots:'🎰',casino_roulette:'🎡',casino_poker:'♠️',casino_blackjack:'🃏',casino_rules:'📖',casino_hist:'📜'};
function buttonEmoji(key,label){const root=String(key).split(':')[0];const n=String(label).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();const checks=[[/^voltar|^retornar/,'↩️'],[/^atualizar/,'🔄'],[/^anterior/,'⬅️'],[/^proxima|^proximo/,'➡️'],[/^cancelar/,'❌'],[/^confirmar|^aprovar|^ativar|^abrir/,'✅'],[/^suspender|^bloquear|^fechar/,'⛔'],[/^excluir|^remover|^encerrar/,'🗑️'],[/^historico|extrato/,'📜'],[/^consultar|^fiscalizar/,'🔍'],[/^configurar|^gerenciar/,'⚙️'],[/^adicionar|^criar|^registrar/,'➕'],[/^transferir/,'💸'],[/^comprar/,'🛒'],[/^vender/,'💰'],[/^pagar/,'💵'],[/bolsa de valores/,'📈'],[/criptomoedas/,'🪙'],[/^instrucoes|^regras/,'📖']];return checks.slice(0,6).find(([r])=>r.test(n))?.[1]||EMOJI[key]||EMOJI[root]||checks.find(([r])=>r.test(n))?.[1]||'📌';}
const B=(key,label,style=ButtonStyle.Primary)=>new ButtonBuilder().setCustomId('eco:'+key).setLabel(label.slice(0,80)).setStyle(style).setEmoji(buttonEmoji(key,label));
const R=(...buttons)=>new ActionRowBuilder().addComponents(...buttons);
const M=(key,title,fields)=>{const m=new ModalBuilder().setCustomId('eco:'+key).setTitle(title.slice(0,45));for(const [name,label,optional] of fields){const t=new TextInputBuilder().setCustomId(name).setLabel(label.slice(0,45)).setStyle(TextInputStyle.Short).setRequired(!optional).setMaxLength(name==='participantes'?1500:(name==='motivo'?300:(name==='url'?500:150)));if(['participantes','motivo'].includes(name))t.setStyle(TextInputStyle.Paragraph);m.addComponents(new ActionRowBuilder().addComponents(t));}return m;};
const V=(i,k)=>i.fields.getTextInputValue(k).trim();
const ensure=d=>{if(!d.economia)d.economia={contas:{},empresas:{},ativos:{},ordens:{},pendencias:{},movimentos:[],casos:{},config:{taxaLavagem:15},registroMsg:null};const e=d.economia;e.config??={taxaLavagem:15};e.config.taxaLavagem??=15;e.config.canalEmpresas??=null;e.empresas??={};e.contas??={};e.ativos??={};e.ordens??={};e.pendencias??={};e.movimentos??=[];e.casos??={};e.autorizacoesBancarias??={};e.alertasFinanceiros??={};
// Preserve mandados antigos ainda válidos sem ampliar a permissão do antigo policial responsável.
if(!e.migracaoMandadosV12){for(const caso of Object.values(e.casos)){
 const w=caso?.mandadoBancario;
 if(caso?.responsavel&&w?.ativo&&!w.revogadoEm&&Number.isFinite(w.ate)&&w.ate>Date.now()&&w.empresa&&e.empresas?.[w.empresa]){
  const key='LEG-'+caso.id;
  if(!e.autorizacoesBancarias[key]){const now=Date.now();
   e.autorizacoesBancarias[key]={id:key,numero:w.numero,juiz:w.juiz||'REGISTRO_ANTIGO',tipo:'empresa',alvo:w.empresa,corporacao:'AMBAS',policialAutorizado:caso.responsavel,inicioPeriodo:Math.max(0,now-30*86400000),fimPeriodo:now,periodoTexto:'30 dias anteriores à migração',em:w.em||now,ate:w.ate,ativo:true,motivo:w.motivo||'Mandado anterior à atualização'};
  }
 }
}e.migracaoMandadosV12=true;}e.lavagens??={};e.eventosRp??={};e.tesouroRp??=0;e.bvgRecompras??={total:0,acoes:0};e.contasEncerradas??={};e.ativosEncerrados??={};e.exclusoesAdministrativas??=[];e.creditosPendentesExclusao??={};for(const a of Object.values(e.ativos)){if(!Number.isSafeInteger(a.caixaMercado)||a.caixaMercado<0){const allocation=Math.min(50000000,Math.max(0,Math.min(Number.MAX_SAFE_INTEGER,Math.trunc((a.total||0)*(a.precoInicial||a.preco||0)))));a.caixaMercado=allocation;a.caixaMercadoInicial=allocation;a.caixaMercadoCriadoEm=Date.now();}}return e;};
// Economia criminal é uma MECÂNICA DE JOGO, sem transações ou empresas reais.
const WASH_STEP_MS=5*60*1000, WASH_STEPS=6, WEEK_MS=7*24*60*60*1000;
const INITIAL_BANK_BALANCE=200000; // R$ 2.000,00 em centavos, em cada abertura de uma nova conta.
const PIX_ALERT_THRESHOLD=5000000; // R$ 50 mil, regra de alerta do servidor; não implica culpa.
// V8: escolhas de parcelas são regras de JOGO, não um mecanismo financeiro real.
const WASH_OPTIONS=Object.freeze([3,6,9,12]);
const washSteps=p=>WASH_OPTIONS.includes(p?.totalParcelas)?p.totalParcelas:WASH_STEPS;
const washDuration=p=>washSteps(p)*WASH_STEP_MS;
const pctGameRisk=(p,company)=>{
 const base=p.valor<=1000000?5:p.valor<=2500000?10:p.valor<=5000000?20:35;
 // Menos pontos para mais parcelas, mas chance sempre acima de zero.
 const discount=Math.floor(Math.max(0,washSteps(p)-3)/3)*3;
 return Math.max(2,Math.min(90,base+(p.tipoEmpresa==='fantasma'?10:0)+Math.floor(riskOfCompany(company)/10)-discount));
};
const pctGameInspection=p=>Math.max(3,10-Math.floor(Math.max(0,washSteps(p)-3)/3)*2);
const RP_LEVELS=Object.freeze({
 baixa:{nome:'Baixa',limite:5000000,manutencao:5000},
 media:{nome:'Média',limite:25000000,manutencao:15000},
 alta:{nome:'Alta',limite:100000000,manutencao:30000}
});
const level=c=>RP_LEVELS[c?.atividadeRp]||RP_LEVELS.media;
const levelKey=s=>({BAIXA:'baixa',MEDIA:'media','MÉDIA':'media',ALTA:'alta'})[String(s||'').trim().toUpperCase()];
const companyStatus=c=>c?.judicialBlock?.active?'interditada judicialmente':c?.statusRp==='suspensa'?'suspensa pela administração':(c?.dividaManutencao||0)>0?'manutenção pendente':'ativa';
const activeCompany=c=>Boolean(c)&&!c.excluidoEm;
// Membros persistentes da organização: a titularidade societária permanece com owner.
const companyMemberIds=c=>Array.isArray(c?.membros)?[...new Set(c.membros.filter(uid=>typeof uid==='string'&&/^\d{15,22}$/.test(uid)&&uid!==c.owner))]:[];
const companyCanOperate=(c,uid)=>activeCompany(c)&&(c.owner===uid||companyMemberIds(c).includes(uid));
const companyIsOwner=(c,uid)=>activeCompany(c)&&c.owner===uid;
const COMPANY_MEMBER_LIMIT=25;
const activeCase=c=>Boolean(c)&&!c.excluidoEm;
const companyReady=c=>activeCompany(c)&&companyStatus(c)==='ativa';
const isActiveWash=x=>x&&['processando','aguardando_desbloqueio','aguardando_empresa'].includes(x.status);
const washDue=(p,now)=>Math.max(0,Math.min(washSteps(p),Math.floor((now-p.inicio)/WASH_STEP_MS)));
const washTarget=(p,step)=>Math.floor(p.liquido*step/washSteps(p));
const washStage=(p,now)=>{
 const progress=Math.max(0,(now-p.inicio)/washDuration(p));
 return progress<1/3?'1/3 • Validação':progress<2/3?'2/3 • Processamento RP':'3/3 • Finalização e conferência';
};
function companyUsage(c,now){const day=minuteOfDayBrasilia(new Date(now)).day;if(c.diaOperacoesRp!==day){c.diaOperacoesRp=day;c.volumeDiaRp=0;}}
function riskOfCompany(c){return Math.min(100,Math.max(0,Number(c.riscoRp)||0));}
function updateRisk(c,amount,now){
 const base=Math.max(3,Math.ceil(20*amount/level(c).limite));
 // Indicador interno para fins narrativos; não oferece orientações de ocultação real.
 c.riscoRp=Math.min(100,riskOfCompany(c)+base+(c.tipoRp==='fantasma'?4:0));
 c.ultimaOperacaoRp=now;
}
function dueMaintenance(c,now){return Number.isFinite(c.proximaManutencaoRp)&&c.proximaManutencaoRp<=now&&!!c.primeiraOperacaoRp;}
function maintenance(e,c,now,events){
 if(!activeCompany(c)||!c.primeiraOperacaoRp)return;
 c.proximaManutencaoRp??=c.primeiraOperacaoRp+WEEK_MS;
 if(dueMaintenance(c,now)){
  const n=Math.min(52,1+Math.floor((now-c.proximaManutencaoRp)/WEEK_MS));
  const fee=level(c).manutencao*n;
  c.dividaManutencao=(c.dividaManutencao||0)+fee;
  c.proximaManutencaoRp+=n*WEEK_MS;
  events.push(['manutenção empresarial RP',`${c.id} • cobrança periódica de ${money(fee)} • ${n} período(s)`]);
 }
 if((c.dividaManutencao||0)>0&&(c.saldo||0)>(c.reservado||0)+(c.bloqueado||0)){
  const paid=Math.min(c.dividaManutencao,c.saldo-(c.reservado||0)-(c.bloqueado||0));
  c.saldo-=paid;c.dividaManutencao-=paid;
  ledger(e,'manutencao_empresa',c.owner,-paid,{empresa:c.id});
  events.push(['manutenção RP paga',`${c.id} • ${money(paid)} • pendente ${money(c.dividaManutencao)}`]);
 }
}
async function confidentialAlert(client,caseData){
 try{const ch=await u.channel(client,C.intel);
  await ecoSend(ch,{content:`<@&${cfg.POLICIAL_ROLE_IDS.PC}> <@&${cfg.POLICIAL_ROLE_IDS.PF}>`,embeds:[E('Inteligência financeira | Alerta confidencial',
  `**Alerta:** \`${caseData.id}\`
**Cidadão:** ${p38Mention(caseData.uid)}
**Empresa:** ${cleanText(caseData.empresaNome||caseData.empresa||'Não identificada',90)}
**Valor sinalizado:** ${money(caseData.valor)}
**Ocorrência:** ${cleanText(caseData.evento||'Movimentação atípica',90)}

Comunicado preliminar, sem presunção de culpa. A apuração acontece durante o RP. Para consultar extratos sigilosos, é necessário mandado judicial registrado no Banrisul.`,0x8b6a39)],allowedMentions:{roles:[cfg.POLICIAL_ROLE_IDS.PC,cfg.POLICIAL_ROLE_IDS.PF]}});
 }catch(err){console.error('[economia:inteligencia]',err.message);}
}
const cleanText=(s,max=100)=>String(s??'').replace(/[`*_~|]/g,'').replace(/@/g,'＠').slice(0,max);
const fmtDate=(t)=>new Date(t||Date.now()).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'});
// O mandado é uma autorização já emitida no RP. Só o cargo judicial pode registrá-lo;
// o bot não emite nem solicita mandados e não concede acesso automático.
const validBankWarrant=x=>!!(x?.mandadoBancario?.ativo&&Number.isFinite(x.mandadoBancario.ate)&&x.mandadoBancario.ate>Date.now()&&!x.mandadoBancario.revogadoEm);
const bankWarrantStatus=x=>validBankWarrant(x)?`Autorizado • ${cleanText(x.mandadoBancario.numero,60)} • até ${fmtDate(x.mandadoBancario.ate)}`:x?.mandadoBancario?.revogadoEm?'Revogado':x?.mandadoBancario?.ativo?'Expirado':'Não registrado';
function checkBankWarrant(i,x){
 if(!investigator(i))throw Error('O extrato bancário é exclusivo da PC/PF.');
 if(x.responsavel!==i.user.id)throw Error('Somente o policial responsável pelo caso pode consultar este extrato.');
 if(!validBankWarrant(x))throw Error('É necessário um mandado judicial vigente, registrado pelo juiz após a autorização concedida no RP.');
 if(!x.empresa||x.mandadoBancario.empresa!==x.empresa)throw Error('O mandado não corresponde à empresa vinculada a esta investigação.');
}

// V12: os alertas não criam mais processos policiais dentro do bot.
// A autorização bancária existe independentemente dos casos antigos e exige
// mandado obtido durante o RP, registrado por um juiz autorizado.
const validAuthorization=a=>Boolean(a&&a.ativo&&!a.revogadoEm&&Number.isFinite(a.ate)&&Date.now()<a.ate);
const formatAuthStatus=a=>validAuthorization(a)?`Vigente até ${fmtDate(a.ate)}`:a?.revogadoEm?'Revogado':'Expirado';
function allowedPoliceAuth(i,a){
 if(!investigator(i)||!validAuthorization(a))return false;
 if(a.policialAutorizado&&a.policialAutorizado!==i.user.id)return false;
 const member=roles(i),pc=member.includes(cfg.POLICIAL_ROLE_IDS.PC),pf=member.includes(cfg.POLICIAL_ROLE_IDS.PF);
 return a.corporacao==='AMBAS'&&(pc||pf)||a.corporacao==='PC'&&pc||a.corporacao==='PF'&&pf;
}
function parseBankDate(txt){
 const m=/^(\d{2})\/(\d{2})\/(\d{4})$/.exec(String(txt).trim());
 if(!m)throw Error('Use datas no formato DD/MM/AAAA. Exemplo: 01/11/2026 a 27/11/2026.');
 const day=+m[1],month=+m[2],year=+m[3];
 const d=new Date(Date.UTC(year,month-1,day,3));
 if(d.getUTCFullYear()!==year||d.getUTCMonth()+1!==month||d.getUTCDate()!==day)throw Error('Data inválida.');
 return d.getTime();
}
function parseBankPeriod(raw){
 const m=/^\s*(\d{2}\/\d{2}\/\d{4})\s+(?:a|até)\s+(\d{2}\/\d{2}\/\d{4})\s*$/i.exec(raw);
 if(!m)throw Error('Período inválido. Informe: 01/11/2026 a 27/11/2026.');
 const inicio=parseBankDate(m[1]),fim=parseBankDate(m[2])+86400000-1;
 if(fim<inicio||fim-inicio>366*86400000)throw Error('Selecione um período de até 366 dias, com data inicial anterior à final.');
 return {inicio,fim,descricao:`${m[1]} a ${m[2]}`};
}
function readableTarget(e,a){return a.tipo==='empresa'?(e.empresas[a.alvo]?.nome||'Empresa encerrada'):(e.contas[a.alvo]?.nome||'Cidadão');}
function judicialWarrantsPanel(i){
 if(!judge(i))throw Error('Painel restrito ao Judiciário e administração autorizada.');
 const e=ensure(db.read()),list=Object.values(e.autorizacoesBancarias).sort((a,b)=>b.em-a.em).slice(0,9);
 const recent=list.map(a=>`**${cleanText(a.numero,65)}** • ${formatAuthStatus(a)}\n${a.tipo==='empresa'?`Empresa: ${cleanText(readableTarget(e,a),70)}`:`Cidadão: ${p38Mention(a.alvo)}`} • ${a.corporacao} • ${a.periodoTexto}`).join('\n\n')||'Nenhum mandado registrado.';
 return reply(i,E('Judiciário RP | Autorizações bancárias',`Registre aqui **somente mandados já concedidos durante o RP**. O bot não recebe pedidos judiciais nem realiza julgamentos.\n\n**Autorizações recentes**\n${recent}`.slice(0,3800),0x524c70),[
  R(B('jud_new','Registrar mandado'),B('jud_revoke','Revogar mandado',ButtonStyle.Danger)),
  R(B('judicialprocessos','Atualizar',ButtonStyle.Secondary))]);
}
function judicialTargetPanel(i){
 if(!magistrate(i))throw Error('Somente juízes podem registrar mandados bancários.');
 return reply(i,E('Judiciário RP | Identificar conta','Escolha se o mandado judicial já concedido no RP autoriza a consulta de uma **conta pessoal** ou de uma **conta empresarial**. O acesso será limitado à conta, ao período e às corporações indicadas.',0x524c70),[
  R(B('jud_person','Conta de cidadão'),B('jud_company','Conta empresarial')),
  R(B('judicialprocessos','Voltar',ButtonStyle.Secondary))]);
}
function judicialCompanySelect(i){
 if(!magistrate(i))throw Error('Somente juízes.');
 const cs=Object.values(ensure(db.read()).empresas).filter(activeCompany);
 if(!cs.length)return reply(i,E('Mandado empresarial','Nenhuma empresa cadastrada.'));
 return reply(i,E('Mandado bancário | Empresa','Selecione a empresa abrangida pela decisão judicial concedida no RP.',0x524c70),[
  new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:jud_company_select').setPlaceholder('Selecione a empresa').addOptions(cs.slice(0,25).map(c=>({label:cleanText(c.nome,95),description:cleanText(c.setor,95),value:c.id}))))]);
}
function warrantModal(i,tipo,alvo){
 if(!magistrate(i))throw Error('Somente juízes podem registrar mandados bancários.');
 const e=ensure(db.read());
 if(tipo==='pessoa'&&!e.contas[alvo])throw Error('A pessoa selecionada não possui conta no Banrisul.');
 if(tipo==='empresa'&&!activeCompany(e.empresas[alvo]))throw Error('A empresa selecionada não está ativa.');
 return i.showModal(M(`jud_new_form:${tipo}:${alvo}`,'Registrar mandado do RP',[
  ['numero','Número do mandado judicial'],
  ['periodo','Período: DD/MM/AAAA a DD/MM/AAAA'],
  ['validade','Acesso válido por quantas horas?'],
  ['corporacao','PC, PF ou AMBAS'],
  ['motivo','Fundamentação registrada no RP']
 ]));
}
function judicialRevokePanel(i){
 if(!magistrate(i))throw Error('Somente juízes podem revogar mandados.');
 const e=ensure(db.read()),open=Object.values(e.autorizacoesBancarias).filter(validAuthorization).sort((a,b)=>b.em-a.em);
 if(!open.length)return reply(i,E('Revogar mandado','Não há autorizações vigentes para revogar.'));
 return reply(i,E('Revogar autorização bancária','Escolha o mandado a revogar. A alteração ficará registrada na auditoria.',0x92524c),[
  new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:jud_revoke_select').setPlaceholder('Escolha o mandado').addOptions(open.slice(0,25).map(a=>({label:cleanText(a.numero,95),description:`${a.tipo==='empresa'?'Empresa':'Cidadão'} • ${a.corporacao} • até ${fmtDate(a.ate)}`.slice(0,100),value:a.id}))))]);
}
function financeAlertsPanel(i){
 if(!investigator(i)&&!adm(i))throw Error('Alertas restritos à Polícia Civil, Polícia Federal e administração.');
 const e=ensure(db.read());
 const legacy=Object.values(e.casos).filter(activeCase).map(c=>({...c,em:c.quando,antigo:true}));
 const all=[...Object.values(e.alertasFinanceiros),...legacy].sort((a,b)=>(b.em||0)-(a.em||0));
 const lines=all.slice(0,15).map(a=>`**${cleanText(a.id,45)}** • ${fmtDate(a.em)}\n${p38Mention(a.uid)} • ${money(a.valor||0)} • ${cleanText(a.evento,95)}`).join('\n\n')||'Nenhum alerta registrado.';
 return reply(i,E('Inteligência financeira | Comunicados','Registros preliminares recebidos pelo monitoramento. A investigação e a coleta de provas acontecem **fora do bot**, durante o RP.\n\n'+lines.slice(0,3250),0x536981),[R(B('finance_refresh','Voltar',ButtonStyle.Secondary))]);
}
// V15: consulta apenas cadastral. Não inclui movimentos, saldos, PIX, contas, alertas,
// pontuações internas, status de fiscalização, mandados nem a categoria RP reservada.
// A fiscalização administrativa permanece no painel da staff.
function policeCompanyListPanel(i,page=0){
 if(!investigator(i)&&!adm(i))throw Error('A consulta cadastral é exclusiva da PC, PF e administração.');
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página cadastral inválida.');
 const companies=Object.values(ensure(db.read()).empresas).filter(activeCompany)
  .sort((a,b)=>String(a.nome||'').localeCompare(String(b.nome||''),'pt-BR')||String(a.id).localeCompare(String(b.id)));
 if(!companies.length)return reply(i,E('PC/PF | Cadastro empresarial','Não existem empresas ativas cadastradas no Banrisul RP.',0x365d7b),[R(B('finance_refresh','Voltar à inteligência',ButtonStyle.Secondary))]);
 const pages=Math.ceil(companies.length/25);
 if(page>=pages)page=pages-1;
 const pageItems=companies.slice(page*25,(page+1)*25);
 const menu=new StringSelectMenuBuilder().setCustomId('eco:finance_company_select:'+page)
  .setPlaceholder('Selecione uma empresa pelo nome')
  .addOptions(pageItems.map(c=>({label:cleanText(c.nome||c.id,95)||'Empresa sem nome',description:cleanText(`${c.id} • Setor: ${c.setor||'Não informado'}`,100),value:c.id})));
 const components=[new ActionRowBuilder().addComponents(menu)];
 const nav=[];
 if(page>0)nav.push(B('finance_company_page:'+(page-1),'Anterior',ButtonStyle.Secondary));
 if(page+1<pages)nav.push(B('finance_company_page:'+(page+1),'Próxima',ButtonStyle.Secondary));
 if(nav.length)components.push(R(...nav));
 components.push(R(B('finance_refresh','Voltar à inteligência',ButtonStyle.Secondary)));
 return reply(i,E('PC/PF | Consulta cadastral de empresas',`**${companies.length} empresa(s) cadastrada(s)** • Página **${page+1}/${pages}**.
Selecione uma empresa para conhecer registro, atividade declarada, proprietário, membros e situação cadastral.

**Acesso sem mandado:** somente dados cadastrais. Extratos e operações bancárias continuam protegidos por autorização judicial.`,0x365d7b),components);
}
async function policeCompanyDetailsPanel(i,companyId,page=0){
 if(!investigator(i)&&!adm(i))throw Error('A consulta cadastral é exclusiva da PC, PF e administração.');
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página cadastral inválida.');
 const e=ensure(db.read()),c=e.empresas[companyId];
 if(!activeCompany(c))throw Error('Empresa não encontrada ou cadastro encerrado.');
 const members=companyMemberIds(c),status=c.judicialBlock?.active?'Interditada judicialmente':c.statusRp==='suspensa'?'Suspensa administrativamente':'Ativa no cadastro';
 const registryDate=Number.isFinite(c.criado)?fmtDate(c.criado):'Não informada';
 const info=`**Empresa:** ${cleanText(c.nome||'Não informado',85)}
**Registro:** \`${cleanText(c.id,65)}\`
**Atividade / setor declarado:** ${cleanText(c.setor||'Não informado',80)}
**Proprietário:** ${/^\d{15,22}$/.test(c.owner||'')?`${p38Mention(c.owner)}`:'Não informado'}
**Membros cadastrados (${members.length}):** ${members.length?members.map(uid=>`${p38Mention(uid)}`).join(', '):'Nenhum'}
**Situação cadastral:** ${status}
**Registro criado em:** ${registryDate}
**BVG:** ${c.ticker?'Ativo listado sob '+cleanText(c.ticker,16):'Não listada'}

*Consulta exclusivamente cadastral. Não inclui saldo, extratos, transferências, alertas, fiscalizações ou dados internos de monitoramento.*`;
 // Não usa os relatórios reservados da staff, nem os extratos protegidos por mandado.
 await audit(i.client,'consulta de cadastro empresarial',`${p38Mention(i.user.id)} consultou o cadastro ${cleanText(c.id,65)} (${cleanText(c.nome,70)})`);
 return reply(i,E('PC/PF | Ficha cadastral empresarial',info.slice(0,3900),0x365d7b),[R(B('finance_company_page:'+page,'Voltar às empresas',ButtonStyle.Secondary),B('finance_refresh','Painel financeiro',ButtonStyle.Secondary))]);
}
function policeFinancePanel(i){
 if(!investigator(i)&&!adm(i))throw Error('Acesso exclusivo da PC/PF e administração.');
 const e=ensure(db.read()),warrants=Object.values(e.autorizacoesBancarias).filter(a=>allowedPoliceAuth(i,a)).sort((a,b)=>b.em-a.em);
 const alerts=Object.keys(e.alertasFinanceiros).length+Object.values(e.casos).filter(activeCase).length;
 const summary=`**Comunicados financeiros:** ${alerts}\n**Autorizações disponíveis para você:** ${warrants.length}\n\nA polícia realiza investigações no RP. Este painel apenas apresenta os comunicados e os extratos que tenham **mandado judicial vigente registrado pelo juiz**, com escopo e prazo definidos.`;
 const rows=[R(B('finance_alerts','Ver comunicados'),B('finance_companies','Consultar empresas'),B('finance_refresh','Atualizar',ButtonStyle.Secondary))];
 if(warrants.length){
  const opts=warrants.slice(0,25).map(a=>({label:cleanText(`${a.numero} • ${readableTarget(e,a)}`,95),description:`${a.tipo==='empresa'?'Empresa':'Conta pessoal'} • ${a.periodoTexto}`.slice(0,100),value:a.id}));
  rows.unshift(new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:finance_choose_auth').setPlaceholder('Consultar extrato autorizado').addOptions(opts)));
 }
 return reply(i,E('PC/PF | Inteligência Financeira',summary,0x365d7b),rows);
}
// V16: extrato empresarial judicial mostra tambem operacoes do RP associadas a empresa.
// Os valores de jogadores sao identificados como atividade vinculada, NAO caixa empresarial.
// O periodo do mandado e aplicado a cada evento de forma individual, inclusive parcelas.
function policeAuthorizedStatement(i,authorizationId,page=0){
 const e=ensure(db.read()),a=e.autorizacoesBancarias[authorizationId];
 if(!allowedPoliceAuth(i,a))throw Error('Acesso negado: é necessário mandado vigente para esta conta, autorizado à sua corporação.');
 if(!Number.isInteger(page)||page<0)throw Error('Página inválida.');
 const inPeriod=ts=>Number.isFinite(ts)&&ts>=a.inicioPeriodo&&ts<=a.fimPeriodo;
 const company=a.tipo==='empresa';
 const matches=e.movimentos.filter(x=>inPeriod(x.em)&&(company
  ? x.empresa===a.alvo
  : x.uid===a.alvo&&p38HistoryCurrent(e,a.alvo,x)&&!['assalto','lavagem_reservada'].includes(x.tipo)&&(!x.empresa||x.tipo==='lavagem_parcela')
 ));
 if(company){
  // e.lavagens preserva os valores originais mesmo depois das parcelas e das comissoes.
  // Incluir cada inicio de operacao no periodo autorizado, sem contabilizar o valor
  // como deposito no caixa da empresa ou exibir extratos de contas pessoais externas.
  const operations=Object.values(e.lavagens||{}).filter(p=>p?.empresa===a.alvo&&inPeriod(p.inicio));
  const operationsIds=new Set(operations.map(p=>p.id));
  for(const p of operations){
   matches.push({id:p.id,tipo:'operacao_empresa_rp',uid:p.uid,empresa:p.empresa,operacao:p.id,em:p.inicio,valor:p.valor,liquido:p.liquido,totalParcelas:p.totalParcelas});
  }
  // A reserva ja aparece como abertura da operacao acima. Evitar duplicar esse
  // registro; preservar os registros antigos sem ficha em e.lavagens.
  for(let j=matches.length-1;j>=0;j--){
   const x=matches[j];
   if(x.tipo==='lavagem_reservada'&&operationsIds.has(x.operacao))matches.splice(j,1);
  }
 }
 matches.sort((x,y)=>y.em-x.em||String(y.id).localeCompare(String(x.id)));
 const labels={
  operacao_empresa_rp:'Operação RP vinculada à empresa',
  lavagem_reservada:'Reserva do participante vinculada à empresa',
  lavagem_parcela:'Parcela creditada na conta do participante',
  comissao_empresa_rp:'Comissão creditada ao caixa empresarial',
  manutencao_empresa:'Manutenção debitada do caixa empresarial',
  pix_empresa:'PIX enviado pelo caixa empresarial',
  pix_empresa_recebido:'PIX recebido pelo caixa empresarial',
  liberacao_empresarial_rp:'Registro de liberação empresarial',
  pix:'PIX enviado',pix_recebido:'PIX recebido'
 };
 const entries=matches.map(r=>{
  const label=labels[r.tipo]||cleanText(String(r.tipo||'Lançamento').replace(/_/g,' '),65);
  const actor=r.uid&&/^\d{15,22}$/.test(r.uid)?` • Participante: ${p38Mention(r.uid)}`:'';
  const op=r.operacao&&r.tipo!=='operacao_empresa_rp'?` • Operação: \`${cleanText(r.operacao,45)}\``:'';
  const extra=r.tipo==='operacao_empresa_rp'
   ? `\n**Valor original da operação:** ${money(r.valor)} • Crédito pessoal previsto: ${money(r.liquido)}${Number.isInteger(r.totalParcelas)?` • ${r.totalParcelas} parcelas`:''}\n*Operação associada; o valor original não ingressa no caixa empresarial.*`
   :r.tipo==='lavagem_reservada'
    ? `\n**Reserva do participante:** ${money(Math.abs(r.valor))}\n*Não representa débito do caixa empresarial.*`
    :r.tipo==='lavagem_parcela'
     ? `\n**Crédito pessoal:** ${money(r.valor)}${Number.isInteger(r.parcela)?` • Parcela ${r.parcela}${r.totalParcelas?'/'+r.totalParcelas:''}`:''}\n*Não representa crédito do caixa empresarial.*`
     :`\n**Valor:** ${money(r.valor)}`;
  const counterpart=r.para&&/^\d{15,22}$/.test(r.para)?` • Destino: ${p38Mention(r.para)}`:r.de&&/^\d{15,22}$/.test(r.de)?` • Origem: ${p38Mention(r.de)}`:'';
  const digital=r.moeda&&r.quantidade?`\nAtivo digital: ${qtyText(r.quantidade)} ${cleanText(r.moeda,10)}${r.dest?' • Destino: '+p38Mention(r.dest):''}${r.origem?' • Origem: '+p38Mention(r.origem):''}`:'';
  return `**${fmtDate(r.em)} • ${cleanText(label,70)}**${extra}${digital}\nRegistro: \`${cleanText(r.id,45)}\`${actor}${op}${counterpart}`;
 });
 // Paginas limitadas tambem por caracteres: jamais truncar um lancamento ao final do embed.
 const groups=[];let current=[],length=0;
 for(const entry of entries){
  if(current.length&&(current.length>=8||length+entry.length+2>3100)){
   groups.push(current);current=[];length=0;
  }
  current.push(entry);length+=entry.length+2;
 }
 if(current.length)groups.push(current);
 if(!groups.length)groups.push([]);
 if(page>=groups.length)throw Error('Página indisponível.');
 const prefix=`**Mandado judicial:** ${cleanText(a.numero,75)}\n**Titular:** ${company?cleanText(readableTarget(e,a),80):`${p38Mention(a.alvo)}`}\n**Período autorizado:** ${cleanText(a.periodoTexto,95)}\n**Acesso até:** ${fmtDate(a.ate)}\n**Página:** ${page+1}/${groups.length} • ${matches.length} registro(s)\n${company?'*Caixa empresarial e operações vinculadas são identificados separadamente.*\n':''}\n`;
 const description=groups[page].join('\n\n')||'Nenhum lançamento encontrado no período autorizado.';
 const card=E('Banrisul RP | Extrato protegido',prefix+description,0x365d7b);
 const nav=[];
 if(page>0)nav.push(B(`finance_page:${authorizationId}:${page-1}`,'Anterior',ButtonStyle.Secondary));
 if(page+1<groups.length)nav.push(B(`finance_page:${authorizationId}:${page+1}`,'Próxima',ButtonStyle.Secondary));
 nav.push(B('finance_refresh','Voltar',ButtonStyle.Secondary));
 return {card,nav,detail:`Policial ${p38Mention(i.user.id)} consultou ${a.tipo} ${a.alvo} • mandado ${cleanText(a.numero,80)} • página ${page+1}/${groups.length} • período ${a.periodoTexto}`};
}
async function policeStatementResponse(i,authorizationId,page=0){
 const {card,nav,detail}=policeAuthorizedStatement(i,authorizationId,page);
 await audit(i.client,'consulta de extrato autorizado',detail);
 return reply(i,card,[R(...nav)]);
}

const deltaPct=(current,old)=>Number.isFinite(old)&&old>0?((current-old)/old*100):null;
const pctText=n=>n===null?'Aguardando atualização':`${n>=0?'+':'−'}${Math.abs(n).toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})}%`;
const resultText=n=>`${n>=0?'+':'−'}${money(Math.abs(n))}`;
const assetDelta=a=>a.variacaoEm&&Number.isFinite(a.precoAnterior)?deltaPct(a.preco,a.precoAnterior):null;
const p38HistoryCurrent=(e,uid,entry)=>!e.v38HistoryCutoff?.[uid]||entry.em>=e.v38HistoryCutoff[uid];
function positionStats(e,asset,uid){
 // Reconstituir custo médio das transações reais, sem alterar registros já salvos.
 // Proprietários de NOVAS empresas têm custo de referência documentado no cadastro.
 const start=asset.custoInicial?.[uid];
 let quantidade=start?.quantidade||0, custo=start?.valor||0, realizado=0, confiavel=true, vendas=0;
 for(const t of e.movimentos){
  if(t.uid!==uid||t.ticker!==asset.ticker||!p38HistoryCurrent(e,uid,t))continue;
  if(t.tipo==='baixa_bvg_encerramento'){quantidade=0;custo=0;realizado=0;vendas=0;confiavel=true;continue;}
  if(!['compra_bvg','venda_bvg'].includes(t.tipo))continue;
  const q=t.quantidade,v=Math.abs(t.valor);
  if(!Number.isSafeInteger(q)||q<=0||!Number.isSafeInteger(v)||v<0){confiavel=false;continue;}
  if(t.tipo==='compra_bvg'){quantidade+=q;custo+=v;}
  else{
   vendas++;
   if(quantidade<q){confiavel=false;quantidade=Math.max(0,quantidade-q);custo=0;continue;}
   const custoVendido=quantidade===q?custo:Math.round(custo*q/quantidade);
   quantidade-=q;custo-=custoVendido;realizado+=t.valor-custoVendido;
  }
 }
 const atual=asset.holders?.[uid]||0;
 if(quantidade!==atual||!confiavel||custo<0)return {confiavel:false,quantidade:atual,atual:atual*asset.preco,vendas};
 return {confiavel:true,quantidade:atual,atual:atual*asset.preco,custo,resultado:atual*asset.preco-custo,realizado,vendas};
}
function walletStats(e,uid){
 const todas=Object.values(e.ativos).map(ativo=>({ativo,...positionStats(e,ativo,uid)}));
 const posicoes=todas.filter(p=>p.quantidade>0);
 const total=posicoes.reduce((s,p)=>s+p.atual,0);
 const completas=posicoes.filter(p=>p.confiavel);
 const parcial=completas.length!==posicoes.length;
 const custo=completas.reduce((s,p)=>s+p.custo,0);
 const avaliacao=completas.reduce((s,p)=>s+p.atual,0);
 const lucro=avaliacao-custo;
 const vendas=todas.filter(p=>p.vendas>0);
 const realizadoParcial=vendas.some(p=>!p.confiavel);
 const realizado=vendas.filter(p=>p.confiavel).reduce((s,p)=>s+p.realizado,0);
 const dividendos=e.movimentos.filter(t=>t.uid===uid&&t.tipo==='dividendo'&&p38HistoryCurrent(e,uid,t)).reduce((s,t)=>s+(Number.isSafeInteger(t.valor)?t.valor:0),0);
 return {posicoes,total,custo,avaliacao,lucro,parcial,percentual:custo>0?deltaPct(avaliacao,custo):null,realizado,realizadoParcial,temVendas:vendas.length>0,dividendos};
}
function walletTotalOutcome(r){
 const total=r.lucro+r.realizado+r.dividendos;
 const partial=r.parcial||r.realizadoParcial;
 if(!r.posicoes.length&&!r.temVendas&&r.dividendos===0)return 'Sem operações suficientes para calcular.';
 if(r.posicoes.length&&!r.avaliacao&&r.parcial&&!r.temVendas&&!r.dividendos)return 'Custo histórico indisponível.';
 return `${resultText(total)}${partial?' • cálculo parcial':''} (ações + vendas + dividendos)`;
}
function walletOutcome(r){
 if(!r.posicoes.length)return 'Você ainda não possui ações.';
 if(!r.avaliacao)return 'Custo de aquisição indisponível para estas posições antigas.';
 return `${resultText(r.lucro)} ${r.percentual===null?'':`(${pctText(r.percentual)})`} **não realizado**${r.parcial?' • parcial¹':''}`;
}

const locked=c=>Boolean(c?.judicialBlock?.active);
const available=c=>!c||locked(c)?0:Math.max(0,(c.saldo||0)-(c.bloqueado||0)-(c.reservado||0));
const findCompany=(e,term)=>{const x=String(term||'').trim().toUpperCase();if(activeCompany(e.empresas[x]))return e.empresas[x];const names=Object.values(e.empresas).filter(c=>activeCompany(c)&&(c.nome.toUpperCase()===x||c.ticker===x));if(names.length===1)return names[0];if(names.length>1)throw Error('Nome de empresa duplicado. Use o ID EMP-... exibido em Empresas cadastradas.');throw Error('Empresa não encontrada. Confira o ID EMP-... em Empresas cadastradas no painel da staff.');};
const publicBankCard=()=>E('🏦 BANRISUL RP | Seu banco em Gramado',
'**Bem-vindo ao sistema bancário oficial do Gramado Brasil Roleplay!** 💙\nOrganize sua vida financeira, transfira valores do servidor, pague multas do RP e participe da nossa economia.\n\n**✨ O que sua conta oferece?**\n💳 **Conta pessoal** com número e agência exclusivos.\n💸 **PIX do Banrisul RP** para enviar e receber dinheiro.\n📜 **Extrato** com registros das movimentações.\n🚔 **Central de multas** integrada à polícia.\n📈 **BVG** para investir em empresas do roleplay.\n\n**🪪 COMO ABRIR SUA CONTA**\n**1.** Tenha um RG aprovado no servidor.\n**2.** Clique no botão **Abrir minha conta** abaixo.\n**3.** Sua agência, conta e chave PIX da conta serão geradas automaticamente.\n**4.** Digite `/banco consultar` para acessar seus serviços.\n\n🔐 **Privacidade:** consultas e comprovantes são individuais.\n⚠️ **Atenção:** este é um serviço exclusivo da economia do Gramado Brasil Roleplay.',0x0b66ae)
.addFields({name:'💙 Abertura gratuita',value:'Sem taxas • R$ 2.000,00 em cada nova conta • Uma conta por RG aprovado',inline:true},{name:'🕘 Atendimento',value:'Painel disponível 24 horas por dia no RP',inline:true});
const pendingFines=(d,uid)=>Object.values(d.policial?.registros||{}).filter(r=>r.tipo==='multa'&&String(r.uid)===String(uid)&&r.situacao==='ativo');

const rg=(d,uid)=>{let r=d.rgs[String(uid)];if(!p38Approved(r))throw Error('É necessário ter um RG aprovado para usar o banco.');return r;};
const ledger=(e,tipo,uid,valor,extra={})=>{const x={id:id('TX'),tipo,uid,valor,em:Date.now(),...extra};e.movimentos.push(x);if(e.movimentos.length>20000)e.movimentos.splice(0,e.movimentos.length-20000);return x;};
const saldo=c=>locked(c)?0:c.saldo-c.bloqueado-c.reservado;
const mustUnlocked=c=>{if(locked(c))throw Error('Esta conta está totalmente bloqueada por decisão judicial. A consulta continua disponível, mas as operações financeiras estão suspensas.');};
function account(d,uid,create=false){
 const e=ensure(d);
 if(!e.contas[uid]&&create){
  const r=rg(d,uid),credit=e.creditosPendentesExclusao[uid];
  // Cada nova conta recebe o crédito inicial, inclusive após encerramento administrativo.
  const bonus=INITIAL_BANK_BALANCE;
  const initial=bonus+(credit?.saldo||0);
  if(!Number.isSafeInteger(initial)||initial<0)throw Error('Saldo inicial fora do limite de segurança.');
  const used=Object.values(e.contas),closed=Object.values(e.contasEncerradas||{});let numero,pix;do{numero=id('C').slice(2,12);}while(used.some(x=>x.numero===numero)||closed.some(x=>x.numero===numero));do{pix=id('GRP');}while(used.some(x=>x.pix===pix));
  const a={uid,rg:r.numero,nome:r.nome_completo||r.nome||'Cidadão',agencia:'0001',numero,pix,saldo:initial,bloqueado:0,reservado:0,sujo:credit?.sujo||0,criado:Date.now(),bonusAbertura:bonus};
  e.contas[uid]=a;
  if(credit)delete e.creditosPendentesExclusao[uid];
  if(bonus)ledger(e,'saldo_inicial',uid,bonus,{conta:a.numero,motivo:'Crédito inicial de abertura Banrisul RP'});
 }
 return e.contas[uid];
}
function audit(client,tipo,detail){return u.channel(client,C.audit).then(ch=>ecoSend(ch,{embeds:[E('Auditoria financeira • '+tipo,String(detail).slice(0,3800),0x64748b)],allowedMentions:{parse:[]}})).catch(err=>console.error('[economia:audit]',err.message));}
function notify(client,uid,text){return u.dm(client,uid,{embeds:[E('Banrisul RP • Notificação',text)],allowedMentions:{parse:[]}});}
async function reply(i,embed,components=[]){return u.reply(i,{embeds:[embed],components,allowedMentions:{parse:[]}});}
function p38BankPicker(i,registration=false,force=false){
 const real=i.p38Real||i,d=db.read(),e=ensure(d),keys=p38Keys(real.user.id),valid=keys.filter(k=>p38Approved(d.rgs[k])),existing=keys.filter(k=>e.contas[k]?.numero);
 if(!registration&&!force&&valid.length<=1&&existing.length<=1&&existing.length){const key=existing[0];return overview(p38BankScope(real,key,e.contas[key]));}
 if(!registration&&!force&&valid.length<=1&&!existing.length&&valid.length===1)return overview(p38Scope(real,valid[0],`p38open${p38Slot(valid[0])}:`));
 const card=E('🏦 Banrisul RP | Escolher personagem','Cada personagem tem sua própria conta. Selecione o RG para consultar ou abrir uma conta.',0x0759a1),buttons=[];
 for(const key of keys){const r=d.rgs[key],a=e.contas[key],slot=p38Slot(key);const state=a?.numero?`Conta: \`${a.numero}\` • ${locked(a)?'Bloqueada':'Ativa'}`:p38Approved(r)?'Conta ainda não aberta':d.rg_pendentes[key]?'RG em análise':'RG ainda não aprovado';card.addFields({name:`🪪 Personagem ${slot}${r?.nome?' • '+cleanText(r.nome,70):''}`,value:`${r?.numero?'RG: `'+r.numero+'`\n':''}${state}`});if(a?.numero||p38Approved(r))buttons.push(B(`p38choose:${slot}`,a?.numero?`Acessar conta ${slot}`:`Abrir conta ${slot}`,a?.numero?ButtonStyle.Primary:ButtonStyle.Success));}
 return reply(real,card,buttons.length?[R(...buttons)]:[]);
}
function p38ChooseBank(i,slot){const real=i.p38Real||i,key=p38Key(real.user.id,slot),d=db.read(),a=ensure(d).contas[key];if(a?.numero)return overview(p38BankScope(real,key,a));if(!p38Approved(d.rgs[key]))throw Error('Este personagem precisa de RG aprovado.');return overview(p38Scope(real,key,`p38open${slot}:`));}
async function p38OpenBank(i,slot){const real=i.p38Real||i,key=p38Key(real.user.id,slot);const result=db.update(d=>{rg(d,key);const created=!ensure(d).contas[key];return {x:account(d,key,true),created};});const x=result.x;const response=await overview(p38BankScope(real,key,x));if(result.created)await audit(real.client,'abertura bancária',`${p38Mention(key)} • RG ${x.rg} • Conta ${x.numero}`);return response;}
function p38StaffTargets(i,owner,action){
 if(action==='warrant'?!magistrate(i):!adm(i))throw Error('Sem permissão.');
 const e=ensure(db.read()),keys=p38Keys(owner).filter(k=>e.contas[k]?.numero);if(!keys.length)throw Error('Este jogador não possui conta bancária.');
 if(keys.length===1)return p38StaffTarget(i,action,keys[0]);
 return reply(i,E('Selecionar conta do personagem','Escolha a conta que deseja administrar.\n'+keys.map(k=>`**Personagem ${p38Slot(k)}** • ${cleanText(e.contas[k].nome,70)} • ${e.contas[k].numero}`).join('\n')), [R(...keys.map(k=>B(`p38target:${action}:${k}`,`Personagem ${p38Slot(k)}`)))]);
}
function p38StaffTarget(i,action,key){if(action==='warrant'){if(!magistrate(i))throw Error('Sem permissão.');return warrantModal(i,'pessoa',key);}if(!adm(i))throw Error('Sem permissão.');const a=ensure(db.read()).contas[key];if(!a?.numero)throw Error('Conta indisponível.');if(action==='credit')return i.showModal(M('limpoform:'+key,'Crédito administrativo',[['valor','Valor em reais'],['motivo','Justificativa (mínimo 5 caracteres)']]));if(action==='inspect')return v35Select(i,'v35_inspectpick',key);throw Error('Operação inválida.');}

// V43: ranking individual por personagem, sem carteiras de facção ou caixa empresarial.
function rank43Rows(e,mode,now=Date.now()){
 const sums=new Map(Object.entries(e.contas).filter(([,a])=>a?.numero).map(([key,a])=>[key,BigInt(Math.max(0,Math.trunc(mode==='patrimonio'?(a.saldo||0):available(a))))]));
 const add=(key,v)=>{if(sums.has(key))sums.set(key,sums.get(key)+v);};
 if(mode==='patrimonio'){
  for(const asset of Object.values(e.ativos))for(const [key,qty] of Object.entries(asset.holders||{}))if(Number.isSafeInteger(qty)&&qty>0)add(key,BigInt(qty)*BigInt(asset.preco));
  const z=e.v35;if(z){for(const p of Object.values(z.renda||{}))if(p.status==='ativa'&&e.contas[p.uid]?.numero===p.conta)add(p.uid,BigInt(fixedValue(p,now)));for(const [key,wallet] of Object.entries(z.wallets||{}))for(const [ticker,w] of Object.entries(wallet))if(z.coins[ticker]&&Number.isSafeInteger(w.q)&&w.q>0)add(key,BigInt(z.coins[ticker].preco)*BigInt(w.q)/BigInt(CR_SCALE));}
 }
 return [...sums].map(([key,value])=>({key,value,name:cleanText(e.contas[key].nome,70).replace(/[<>\r\n]/g,' ')})).sort((a,b)=>a.value===b.value?a.key.localeCompare(b.key):a.value>b.value?-1:1);
}
const rank43Money=n=>'R$ '+(n/100n).toLocaleString('pt-BR')+','+String(n%100n).padStart(2,'0');
function rank43Panel(i,mode='saldo'){
 if(!['saldo','patrimonio'].includes(mode))throw Error('Ranking inválido.');
 const e=ensure(db.read());v35Account(e,i.user.id);const xs=rank43Rows(e,mode),pos=xs.findIndex(x=>x.key===i.user.id),me=xs[pos];
 const ranking=xs.slice(0,10).map((x,j)=>`${['🥇','🥈','🥉'][j]||('**'+(j+1)+'º**')} **${x.name}** • Personagem ${p38Slot(x.key)}\n👤 <@${p38Owner(x.key)}> • \`${rank43Money(x.value)}\``).join('\n\n');
 const card=E('🏆 Ranking financeiro',`-# Banrisul RP • Os mais ricos de Gramado\n**${mode==='saldo'?'Saldo disponível':'Patrimônio total'}**\n\n${ranking||'Nenhuma conta registrada.'}`,0x0759a1).addFields({name:'👤 Sua classificação',value:me?`**Posição:** \`${pos+1}º lugar\`\n**${mode==='saldo'?'Saldo disponível':'Patrimônio'}:** \`${rank43Money(me.value)}\``:'Sem classificação.'},{name:'Critérios',value:mode==='saldo'?'Saldo pessoal disponível, sem valores bloqueados ou reservados.':'Saldo pessoal total + aplicações + ações e cripto pela cotação atual. Não inclui empresas nem facções.'});
 return reply(i,card,[R(B('rank43:saldo','Ranking de saldo',mode==='saldo'?ButtonStyle.Primary:ButtonStyle.Secondary).setEmoji('💵'),B('rank43:patrimonio','Ranking de patrimônio',mode==='patrimonio'?ButtonStyle.Primary:ButtonStyle.Secondary).setEmoji('📊')),R(B('rank43:refresh:'+mode,'Atualizar',ButtonStyle.Secondary),B('atualizar','Voltar',ButtonStyle.Secondary))]);
}
function overview(i){
 const d=db.read(),e=ensure(d),a=e.contas[i.user.id];
 if(!a){const key=i.user.id,slot=p38Slot(key),r=d.rgs[key];return reply(i,E('🏦 Banrisul RP | Abertura de conta',p38Approved(r)?`**Personagem ${slot}:** ${cleanText(r.nome,70)}\n**RG:** \`${r.numero}\`\nVocê pode abrir uma conta própria para este personagem. Saldo inicial: \`${money(INITIAL_BANK_BALANCE)}\`.`:'Este personagem ainda não possui RG aprovado. Faça o cadastro no painel de RG.'),[R(...(p38Approved(r)?[B(`p38open:${slot}`,'Abrir conta',ButtonStyle.Success)]:[]),B('p38switch','Escolher personagem',ButtonStyle.Secondary))]);}
 const statusBlock=locked(a);
 const fines=pendingFines(d,i.user.id),fineTotal=fines.reduce((n,r)=>n+(r.valor_centavos||0),0);
 const inv=walletStats(e,i.user.id),extraInvest=v35Positions(e,i.user.id);
 // V31: apresentação compacta, sem alterar os cálculos nem o acesso privado.
 const line='━━━━━━━━━━━━━━━━━━━━';
 const desc=[
  `-# Conta digital • Gramado Brasil Roleplay • Personagem ${p38Slot(i.user.id)}`,
  line,
  `**${cleanText(a.nome,80)}**`,
  `-# RG: \`${a.rg}\` • Agência: \`${a.agencia}\`  •  Conta: \`${a.numero}\``,
  `**Chave PIX RP:** \`${a.pix}\``,
  '',
  `**Saldo disponível**  \`${money(available(a))}\``,
  ...(statusBlock?[
   '⛔ **CONTA BLOQUEADA JUDICIALMENTE**',
   `**Saldo total preservado:** \`${money(a.saldo)}\``,
   `**Processo:** ${cleanText(a.judicialBlock?.processo||'Não informado',70)}`,
   '-# PIX, pagamentos, investimentos e movimentações estão suspensos até o desbloqueio. Sua conta permanece disponível para consulta.'
  ]:[
   `**Bloqueado:** \`${money(a.bloqueado||0)}\`  •  **Reservado:** \`${money(a.reservado||0)}\``,
   '-# Situação: conta ativa'
  ]),
  line
 ].join('\n');
 const embed=E('🏦 BANRISUL RP',desc,statusBlock?0xb43138:0x0759a1)
 .addFields(
 {name:'📈 Investimentos BVG',value:`**${money(inv.total)}** em ações\n${walletOutcome(inv)}${inv.parcial?'\n¹ Algumas posições antigas não possuem histórico de aquisição completo.':''}`,inline:false},
 {name:'Resultado total BVG',value:walletTotalOutcome(inv),inline:false},
 {name:'Outros investimentos',value:`Aplicações: **${money(extraInvest.rf)}** • Criptomoedas: **${money(extraInvest.cr)}**`,inline:false},
 {name:'🚨 Multas pendentes',value:`${fines.length} multa(s) • ${money(fineTotal)}`,inline:false}
 ).setFooter({text:'Banrisul RP • Conta GBRP • Painel privado • Gramado Brasil Roleplay'});
 const action=(key,label,emoji,style=ButtonStyle.Secondary)=>B(key,label,style).setEmoji(emoji);
 const components=statusBlock?[
  R(action('extrato','Consultar extrato','📜'),action('multas','Ver multas','🚨')),
  R(action('atualizar','Atualizar','🔄'),action('v35_center','Investimentos','📈'),action('v35_salary','Salários','💵'))
 ]:[
  R(action('pix','Transferir PIX','💸',ButtonStyle.Primary),action('extrato','Meu extrato','📜'),action('atualizar','Atualizar','🔄')),
  R(action('v35_center','Investimentos','📈'),action('multas','Central de multas','🚨'),action('v35_salary','Salários','💵'))
 ];
 components.push(R(action('rank43:saldo','Ranking financeiro','🏆'),action('p38switch','Trocar personagem','🔄')));
 return reply(i,embed,components);
}
// V32 — PIX pessoal: destinatários de contas cadastradas, sem divulgar saldos ou chaves.
function pixCompanyCheck39(c,uid){
 if(!activeCompany(c)||!c.pix||c.statusRp==='suspensa')throw Error('Empresa indisponível ou suspensa.');
 mustUnlocked(c);
 if(p38Owner(c.owner)===p38Owner(uid)&&String(c.owner)!==String(uid))throw Error('Não é permitido transferir para empresa do seu outro personagem.');
 return c;
}
function pixMenu39(i){
 const a=ensure(db.read()).contas[i.user.id];if(!a?.numero)throw Error('Conta bancária indisponível.');mustUnlocked(a);
 return reply(i,E('💸 Banrisul RP | Transferir PIX',`**Saldo disponível:** ${money(available(a))}\nEscolha o tipo de destinatário.`),[R(B('pix_person','Transferir para pessoa',ButtonStyle.Primary).setEmoji('👤'),B('pix_company','Transferir para empresa',ButtonStyle.Primary).setEmoji('🏢')),R(B('pix_manual','Digitar chave PIX',ButtonStyle.Secondary).setEmoji('🔑'),B('atualizar','Voltar',ButtonStyle.Secondary))]);
}
function pixCompanies39(i,page=0){
 const e=ensure(db.read()),a=e.contas[i.user.id];if(!a?.numero)throw Error('Conta bancária indisponível.');mustUnlocked(a);
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página inválida.');
 const list=Object.values(e.empresas).filter(c=>{try{pixCompanyCheck39(c,i.user.id);return true;}catch{return false;}}).sort((a,b)=>String(a.nome).localeCompare(String(b.nome),'pt-BR')||a.id.localeCompare(b.id));
 const pages=Math.max(1,Math.ceil(list.length/25));page=Math.min(page,pages-1);
 const nav=[];if(page>0)nav.push(B('pix_company_page:'+(page-1),'Anterior'));if(page+1<pages)nav.push(B('pix_company_page:'+(page+1),'Próxima'));nav.push(B('pix','Voltar',ButtonStyle.Secondary));
 const rows=[];if(list.length)rows.push(new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:pix_company_recipient').setPlaceholder('Selecione a empresa').addOptions(list.slice(page*25,page*25+25).map(c=>({label:cleanText(c.nome,90)||'Empresa',description:cleanText(c.setor||c.id,100),value:c.id})))));
 rows.push(R(...nav));return reply(i,E('🏢 PIX para empresas',`**Saldo disponível:** ${money(available(a))}\n${list.length?`${list.length} empresa(s) • Página ${page+1}/${pages}`:'Nenhuma empresa disponível para receber PIX.'}`),rows);
}
function pixRecipients(i,page=0){
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página inválida.');
 const e=ensure(db.read()),src=e.contas[i.user.id];
 if(!src?.numero)throw Error('Você não possui conta Banrisul RP.');
 mustUnlocked(src);
 const registered=Object.entries(e.contas).filter(([uid,a])=>p38Owner(uid)!==p38Owner(i.user.id)&&/^\d{15,22}$/.test(uid)&&a?.numero)
  .sort((x,y)=>String(x[1].nome||'').localeCompare(String(y[1].nome||''),'pt-BR')||x[0].localeCompare(y[0]));
 const back=B('pix','Voltar',ButtonStyle.Secondary);
 if(!registered.length)return reply(i,E('💸 BANRISUL RP | Transferir PIX','Nenhuma outra conta bancária está cadastrada no momento.'),[R(back)]);
 const pages=Math.ceil(registered.length/25);page=Math.min(page,pages-1);
 const options=registered.slice(page*25,(page+1)*25).map(([uid,a])=>({
  label:cleanText(a.nome||'Titular sem nome',90).trim()||'Titular sem nome',
  description:cleanText(`Conta ${a.numero}`,100),value:`${uid}:${a.numero}`
 }));
 const menu=new StringSelectMenuBuilder().setCustomId('eco:pix_recipient').setPlaceholder('Selecione o destinatário').addOptions(options);
 const nav=[];
 if(page>0)nav.push(B('pix_page:'+(page-1),'Anterior',ButtonStyle.Secondary));
 if(page<pages-1)nav.push(B('pix_page:'+(page+1),'Próxima',ButtonStyle.Secondary));
 nav.push(B('pix_manual','Digitar chave PIX',ButtonStyle.Secondary),back);
 return reply(i,E('💸 BANRISUL RP | Transferir PIX',`**Saldo disponível:** \`${money(available(src))}\`\n\n**${registered.length} destinatário(s)** • Página ${page+1}/${pages}\nEscolha o titular da conta abaixo. Depois, informe o valor e confirme a transferência.`),[new ActionRowBuilder().addComponents(menu),R(...nav)]);
}
// V20 — consulta e encerramento usam a mesma lista de contas realmente cadastradas.
// Lista paginada de 25 contas por vez para respeitar o limite dos menus do Discord.
function staffAccountsSelect(i,page=0,closing=false){
 if(!adm(i))throw Error('Consulta de saldos exclusiva da staff bancária.');
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página inválida.');
 const e=ensure(db.read());
 const registered=Object.entries(e.contas).filter(([uid,a])=>/^\d{15,22}$/.test(uid)&&a&&typeof a==='object'&&a.numero)
  .sort((x,y)=>String(x[1].nome||'').localeCompare(String(y[1].nome||''),'pt-BR')||x[0].localeCompare(y[0]));
 const title=closing?'Banrisul RP | Remover conta':'Banrisul RP | Consultar contas';
 const pageKey=closing?'staff_close_page:':'staff_accounts_page:';
 if(!registered.length)return reply(i,E(title,'Nenhum jogador possui conta bancária cadastrada.',0x244d86),[R(B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary))]);
 const pages=Math.ceil(registered.length/25);page=Math.min(page,pages-1);
 const entries=registered.slice(page*25,(page+1)*25);
 const options=entries.map(([uid,a])=>({
  label:cleanText(String(a.nome||'Titular sem nome'),75),
  description:cleanText(`Conta ${a.numero} • Personagem ${p38Slot(uid)} • RG ${a.rg}`,99),value:uid
 }));
 const nav=[];
 if(page>0)nav.push(B(pageKey+(page-1),'Anterior',ButtonStyle.Secondary));
 if(page<pages-1)nav.push(B(pageKey+(page+1),'Próxima',ButtonStyle.Secondary));
 nav.push(B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary));
 return reply(i,E(title,`**${registered.length} conta(s) aberta(s)** • Página ${page+1}/${pages}\nA lista inclui somente jogadores com conta Banrisul registrada. ${closing?'Selecione a conta que deseja encerrar. Será exigida justificativa e confirmação. O encerramento é permitido mesmo com saldo, bloqueio judicial, reservas, investimentos ou operações pendentes.':'Selecione um titular para visualizar o saldo bancário e a carteira de facção, separadamente.'}`,0x244d86),[
  new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(closing?'eco:staff_close_select':'eco:staff_account_select').setPlaceholder('Escolha uma conta cadastrada').addOptions(options)),R(...nav)
 ]);
}
async function staffAccountDetails(i,uid){
 if(!adm(i))throw Error('Consulta de saldos exclusiva da staff bancária.');
 if(!/^\d{15,22}$/.test(uid||''))throw Error('Selecione uma pessoa válida.');
 const e=ensure(db.read()),a=e.contas[uid];
 if(!a||!a.numero)throw Error('Este jogador não possui uma conta Banrisul cadastrada.');
 const base=`**Jogador:** ${p38Mention(uid)}\n**Titular:** ${cleanText(a.nome||'Não informado',70)}`;
 const walletRemoved=!!a.carteiraFaccaoRemovidaEm;
 const details=`**Agência:** \`${cleanText(a.agencia||'0001',20)}\` • **Conta:** \`${cleanText(a.numero,30)}\`\n**Situação:** ${locked(a)?'Bloqueio judicial ativo':'Conta cadastrada'}\n\n**Banrisul RP**\nSaldo contabilizado: **${money(a.saldo||0)}**\nDisponível: **${money(available(a))}**\nReservado: ${money(a.reservado||0)} • Bloqueado: ${money(a.bloqueado||0)}\n\n**Carteira de facção RP**\n${walletRemoved?'Situação: **removida pela administração**':`Saldo de facção: **${money(a.sujo||0)}**`}\n\n*Os valores são separados; a consulta não movimenta dinheiro.*`;
 const active=activeWash(e,uid);
 const running=active?`\n\n**Operação RP em andamento:** \`${cleanText(active.id,50)}\` • ${cleanText(active.status,50)} • valor reservado ${money(active.valor||0)}`:'';
 await audit(i.client,'consulta administrativa de saldos',`Staff ${p38Mention(i.user.id)} consultou os saldos de ${p38Mention(uid)} (sem movimentar recursos).`);
 const financialActions=[B('staff_debit:'+uid,'Retirar dinheiro',ButtonStyle.Secondary)];
 if(!walletRemoved)financialActions.push(B('factionwallet_preview:'+uid,'Remover carteira de facção',ButtonStyle.Danger));
 const actions=[R(...financialActions)];
 actions.push(R(B('staffaccounts','Consultar outra conta'),B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary)));
 const p=v35Positions(e,uid);return reply(i,E('Banrisul RP | Conta de jogador',base+'\n'+details+running+`\n\n**Investimentos**\nAplicações: ${money(p.rf)} • Criptomoedas: ${money(p.cr)}`,0x244d86),actions);
}
// Remover carteira de facção NÃO encerra a conta Banrisul e não afeta o saldo limpo.
function staffFactionWalletPreview(i,uid){
 if(!adm(i))throw Error('Remoção de carteira exclusiva da staff bancária.');
 if(!/^\d{15,22}$/.test(uid||''))throw Error('Titular inválido.');
 const e=ensure(db.read()),a=e.contas[uid];
 if(!a||!a.numero)throw Error('Conta Banrisul não encontrada.');
 if(a.carteiraFaccaoRemovidaEm)throw Error('A carteira de facção deste jogador já foi removida.');
 if(activeWash(e,uid))throw Error('Existe uma operação de facção em andamento. Aguarde a conclusão antes de remover a carteira.');
 if(Object.values(e.pendencias).some(p=>p?.tipo==='assalto_recompensa'&&p.status==='pendente'&&p.users?.includes(uid)))throw Error('Há uma recompensa RP pendente para este jogador. Confirme ou cancele a recompensa antes da remoção.');
 return reply(i,E('Administração | Remover carteira de facção',`**Titular:** ${p38Mention(uid)}\n**Dinheiro de facção que será retirado:** ${money(a.sujo||0)}\n**Saldo Banrisul que será preservado:** ${money(a.saldo||0)}\n\n**Atenção:** esta ação zerará a carteira de facção, sem transferir o valor para o banco. A conta, os extratos e o histórico financeiro continuarão existindo. Um futuro pagamento de recompensa de facção poderá reativar a carteira.\n\nPara prosseguir, será exigida a palavra **REMOVER** e uma justificativa.`,0xa34f4f),[
  R(B('factionwallet_modal:'+uid,'Continuar remoção',ButtonStyle.Danger),B('staffaccounts','Cancelar',ButtonStyle.Secondary))
 ]);
}
// V17 — um comunicado por vez, sem apagar o histórico de transações.
function staffCommunications(i,page=0){
 if(!adm(i))throw Error('Gerenciamento de comunicados exclusivo da staff bancária.');
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página inválida.');
 const e=ensure(db.read()),all=[...Object.values(e.alertasFinanceiros),...Object.values(e.casos).filter(activeCase)]
  .sort((a,b)=>(b.em||b.quando||0)-(a.em||a.quando||0));
 if(!all.length)return reply(i,E('Banrisul RP | Gerenciar comunicados','Não há comunicados financeiros ativos.',0x536981),[R(B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary))]);
 const pages=Math.ceil(all.length/25);page=Math.min(page,pages-1);
 const part=all.slice(page*25,(page+1)*25);
 const options=part.map(x=>({label:cleanText(`${x.id} • ${money(x.valor||0)}`,95),description:cleanText(`${fmtDate(x.em||x.quando)} • ${x.empresaNome||x.evento||'Alerta financeiro'}`,98),value:x.id}));
 const buttons=[];
 if(page>0)buttons.push(B(`staff_alert_page:${page-1}`,'Anterior',ButtonStyle.Secondary));
 if(page+1<pages)buttons.push(B(`staff_alert_page:${page+1}`,'Próxima',ButtonStyle.Secondary));
 buttons.push(B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary));
 return reply(i,E('Banrisul RP | Gerenciar comunicados',`**${all.length} comunicado(s)** • Página ${page+1}/${pages}\nSelecione um registro para excluí-lo individualmente. A exclusão não apaga extratos, PIX ou lançamentos financeiros. A ação é auditada.`,0x536981),[
  new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:staff_alert_select').setPlaceholder('Escolha um comunicado').addOptions(options)),R(...buttons)
 ]);
}
function staffCommunicationReview(i,alertId,confirm=false){
 if(!adm(i))throw Error('Gerenciamento de comunicados exclusivo da staff bancária.');
 const e=ensure(db.read()),a=e.alertasFinanceiros[alertId]||(activeCase(e.casos[alertId])?e.casos[alertId]:null);
 if(!a)throw Error('Comunicado já excluído ou não encontrado.');
 const intro=`**Código:** \`${cleanText(alertId,70)}\`\n**Cidadão:** ${p38Mention(a.uid)}\n**Empresa:** ${cleanText(a.empresaNome||e.empresas[a.empresa]?.nome||'Não identificada',90)}\n**Valor sinalizado:** ${money(a.valor||0)}\n**Ocorrência:** ${cleanText(a.evento||'Alerta financeiro',110)}\n**Data:** ${fmtDate(a.em||a.quando)}`;
 const warning=confirm?'**Confirmação final:** excluir este comunicado da lista ativa? A decisão ficará registrada na auditoria.':'Selecione **Continuar exclusão** para confirmar a remoção deste único comunicado.';
 return reply(i,E('Banrisul RP | Excluir comunicado',intro+'\n\n'+warning,0x9b4545),[
  R(B(`${confirm?'staff_alert_delete':'staff_alert_confirm'}:${alertId}`,confirm?'Excluir comunicado':'Continuar exclusão',ButtonStyle.Danger),B('staffalerts','Cancelar',ButtonStyle.Secondary))
 ]);
}
async function staffCommunicationDelete(i,alertId){
 if(!adm(i))throw Error('Gerenciamento de comunicados exclusivo da staff bancária.');
 const entry=db.update(d=>{
  const e=ensure(d),a=e.alertasFinanceiros[alertId]||(activeCase(e.casos[alertId])?e.casos[alertId]:null);
  if(!a)throw Error('Comunicado já excluído ou não encontrado.');
  const data={id:alertId,uid:a.uid||null,empresa:a.empresa||null,em:Date.now(),operador:i.user.id};
  e.exclusoesComunicados??=[];
  e.exclusoesComunicados.push(data);
  if(e.alertasFinanceiros[alertId])delete e.alertasFinanceiros[alertId];
  else {e.casos[alertId].excluidoEm=data.em;e.casos[alertId].excluidoPor=i.user.id;}
  return data;
 });
 await audit(i.client,'comunicado financeiro excluído',`Staff ${p38Mention(i.user.id)} excluiu comunicado \`${cleanText(entry.id,70)}\` vinculado ao cidadão ${entry.uid?`${p38Mention(entry.uid)}`:'não informado'}. Movimentações financeiras preservadas.`);
 return reply(i,E('Banrisul RP | Comunicado removido',`O comunicado \`${cleanText(entry.id,70)}\` saiu da lista ativa. Transações, extratos, registros financeiros e mensagens antigas já publicadas no canal de inteligência não foram apagados.`,0x34735a),[
  R(B('staffalerts','Excluir outro comunicado'),B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary))
 ]);
}

function staffPanel(i){
 if(!adm(i))return u.reply(i,'⛔ Acesso exclusivo da administração autorizada.');
 const e=ensure(db.read()),companies=Object.values(e.empresas).filter(activeCompany),assets=Object.values(e.ativos),fines=Object.values(db.read().policial?.registros||{}).filter(r=>r.tipo==='multa'&&r.situacao==='ativo'),pending=Object.values(e.pendencias).filter(p=>p.tipo==='dividendo'&&p.status==='pendente');
 const embed=E('🛡️ BANRISUL RP | Central Administrativa',
 '💙 **Bem-vindo ao gerenciamento da economia de Gramado.**\nTodos os recursos administrativos estão organizados abaixo. Cada ação é restrita à staff, registrada em auditoria e realizada com saldos do servidor.\n\n━━━━━━━━━━━━━━━━━━━━',0x244d86)
 .addFields(
 {name:'👤 Contas cadastradas',value:`**${Object.keys(e.contas).length}** contas`,inline:true},
 {name:'🏢 Empresas registradas',value:`**${companies.length}** empresas`,inline:true},
 {name:'📈 Ativos na BVG',value:`**${assets.length}** listados`,inline:true},
 {name:'🚔 Multas em aberto',value:`**${fines.length}** registros`,inline:true},
 {name:'🪙 Dividendos pendentes',value:`**${pending.length}** solicitações`,inline:true},
 {name:'🔒 Alertas financeiros',value:`**${Object.keys(e.alertasFinanceiros).length}** comunicados novos`,inline:true},
 {name:'📢 Publicação de registros',value:`**Abertura bancária:** <#${C.registro}>\n**Cadastro de empresas:** ${e.config.canalEmpresas?`<#${e.config.canalEmpresas}>`:'⚠️ Canal ainda não configurado. Use o botão **Configurar canal**.'}`},
 {name:'🧭 Navegação',value:'**Empresas:** cadastro, BVG, dividendos e fiscalização em **Ver empresas**.\n**Tesouraria:** débitos e remoção de carteiras de facção em **Consultar contas**; recompensas RP, créditos e encerramentos no painel principal.\n**Inteligência:** comunicados em gerenciamento individual. Logs no canal de auditoria.'}
 ).setFooter({text:'Equipe administrativa • Gramado Brasil Roleplay • Logs obrigatórios'});
 return reply(i,embed,[
 R(B('painelpublico','Publicar banco'),B('empresaslista','Ver empresas'),B('staffaccounts','Consultar contas')),
 R(B('assalto','Pagar assalto RP'),B('addlimpo','Adicionar dinheiro',ButtonStyle.Success),B('encerrarconta','Remover conta',ButtonStyle.Danger)),
 R(B('staffalerts','Gerenciar comunicados'),B('staffrefresh','Atualizar painel',ButtonStyle.Secondary)),
 R(B('v35_staff','Gerenciar investimentos'),B('v35_salaryadmin','Gerenciar salários'),B('casino_admin','Gerenciar cassino'))
 ]);
}
function v41CompanyView(i,page=0){if(!staff41(i))throw Error('Exclusivo da staff.');const xs=Object.values(ensure(db.read()).empresas).filter(activeCompany).sort((a,b)=>a.nome.localeCompare(b.nome,'pt-BR')),pages=Math.max(1,Math.ceil(xs.length/10));page=Math.max(0,Math.min(pages-1,page));return reply(i,E('🏢 Empresas cadastradas',xs.slice(page*10,page*10+10).map(c=>`**${cleanText(c.nome,70)}** • ${p38Mention(c.owner)}\nSaldo: ${money(c.saldo)} • ${companyStatus(c)}`).join('\n\n')||'Nenhuma empresa.'),[R(B('v41_companylist:'+Math.max(0,page-1),'Anterior').setDisabled(page===0),B('v41_companylist:'+Math.min(pages-1,page+1),'Próxima').setDisabled(page===pages-1),B('empresaAtualizar','Voltar'))]);}
function v41FactionView(i,page=0){if(!staff41(i))throw Error('Exclusivo da staff.');const xs=Object.entries(ensure(db.read()).contas).filter(([k,a])=>!p38IsSecond(k)&&!a.carteiraFaccaoRemovidaEm&&(a.sujo>0||a.carteiraFaccaoAtivadaEm||i.guild?.members?.cache?.get(k)?.roles?.cache?.has(FAC41))),pages=Math.max(1,Math.ceil(xs.length/10));page=Math.max(0,Math.min(pages-1,page));return reply(i,E('🛡️ Consulta administrativa • Carteiras RP',xs.slice(page*10,page*10+10).map(([k,a])=>`${p38Mention(k)} • ${money(a.sujo||0)}`).join('\n')||'Nenhuma carteira com saldo ou ativação registrada.'),[R(B('v41_faclist:'+Math.max(0,page-1),'Anterior').setDisabled(page===0),B('v41_faclist:'+Math.min(pages-1,page+1),'Próxima').setDisabled(page===pages-1))]);}
function companyPanel(i){
 if(!enterprise41(i))return u.reply(i,'Acesso exclusivo a empresários e staff.');
 const e=ensure(db.read()),companies=Object.values(e.empresas).filter(c=>companyCanOperate(c,i.user.id));
 if(!companies.length&&staff41(i))return reply(i,E('Banrisul RP | Empresas','Você pode consultar as empresas cadastradas pela administração.'),[R(B('v41_companylist','Consultar empresas'))]);
 if(!companies.length)return reply(i,E('Banrisul RP | Empresas','Você ainda não possui empresa nem participa de uma organização cadastrada.\n\nO cadastro de novas empresas é realizado pela administração; o proprietário pode adicionar membros em **Gerenciar membros**.'));
 const owned=companies.filter(c=>companyIsOwner(c,i.user.id));
 const content=companies.slice(0,10).map((c,n)=>{
  const owner=companyIsOwner(c,i.user.id);
  return `**${n+1}. ${cleanText(c.nome,60)}** • ${owner?'Proprietário':'Membro'}\nRegistro: \`${c.id}\` • Setor: ${cleanText(c.setor,40)}\n${owner?`Conta empresarial: \`${c.pix}\`\nDisponível: **${money(available(c))}** • Total: ${money(c.saldo)}\n`:''}BVG: ${c.ticker?`\`${c.ticker}\` | ${money(e.ativos[c.ticker]?.preco||0)} por ação`:'Não listada'}\n`;
 }).join('\n');
 const embed=E('BANRISUL RP | Central Empresarial',`Olá, ${p38Mention(i.user.id)}!\nConsulte as empresas que você possui ou das quais faz parte.\n\n${content}`.slice(0,3800),0x125c91)
 .addFields({name:'Membros da organização',value:'O proprietário pode adicionar ou remover pessoas pelo botão **Gerenciar membros**. Membros autorizados podem utilizar esta empresa nas operações financeiras do RP com sua própria conta.',inline:false},
 {name:'Permissões bancárias',value:'**PIX empresarial, dividendos, relatórios e gestão de membros:** exclusivos do proprietário. **Operações de facção:** proprietário ou membro, com a função necessária no servidor e conta bancária própria.',inline:false});
 if(companies.length>10)embed.addFields({name:'Outras participações',value:`Mais ${companies.length-10} empresa(s). A seleção das operações financeiras mostra todas as autorizadas (até 25 por lista).`});
 const controls=[];
 if(owned.length){controls.push(R(B('empix','PIX empresarial'),B('divpedido','Pedir dividendos')));controls.push(R(B('managemembers','Gerenciar membros'),B('companyops','Histórico empresarial'),B('companyreports','Relatórios financeiros')));}
 if(staff41(i))controls.push(R(B('v41_companylist','Consultar empresas')));
 controls.push(R(B('empresaAtualizar','Atualizar painel',ButtonStyle.Secondary)));
 return reply(i,embed,controls);
}
// Fluxo de gestão sem digitação de ID: empresa -> seleção de perfis Discord.
function memberCompanyChoose(i){
 const cs=Object.values(ensure(db.read()).empresas).filter(c=>companyIsOwner(c,i.user.id));
 if(!cs.length)throw Error('Somente o proprietário pode gerenciar os membros de uma empresa.');
 const opts=cs.slice(0,25).map(c=>({label:cleanText(c.nome,95),description:`${companyMemberIds(c).length} de ${COMPANY_MEMBER_LIMIT} membros • ${c.id}`.slice(0,100),value:c.id}));
 return reply(i,E('Empresas RP | Gerenciar membros','Selecione uma empresa que está cadastrada em seu nome. Adicionar pessoas não transfere a propriedade nem libera PIX empresarial.',0x245a83),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:pickmembercompany').setPlaceholder('Selecione sua empresa').addOptions(opts)),R(B('empresaAtualizar','Voltar',ButtonStyle.Secondary))]);
}
function memberCompanyPanel(i,c){
 if(!companyIsOwner(c,i.user.id))throw Error('Somente o proprietário pode gerenciar membros desta empresa.');
 const members=companyMemberIds(c);
 const desc=`**Empresa:** ${cleanText(c.nome,70)}\n**Proprietário:** ${p38Mention(c.owner)}\n**Membros cadastrados:** ${members.length}/${COMPANY_MEMBER_LIMIT}\n\n${members.length?members.map((uid,n)=>`${n+1}. ${p38Mention(uid)}`).join('\n'):'Nenhum membro cadastrado.'}\n\n**Permissões:** membros podem usar a empresa nas operações do RP com a própria conta. PIX empresarial, dividendos e relatórios permanecem exclusivos do proprietário.`;
 return reply(i,E('Empresa RP | Membros da organização',desc.slice(0,3900),0x245a83),[R(B('companyaddmembers:'+c.id,'Adicionar membros',ButtonStyle.Success),B('companyremovemembers:'+c.id,'Remover membros',ButtonStyle.Danger)),R(B('managemembers','Outras empresas',ButtonStyle.Secondary),B('empresaAtualizar','Voltar ao banco',ButtonStyle.Secondary))]);
}

function activeWash(e,uid){return Object.values(e.lavagens).find(x=>x.uid===uid&&isActiveWash(x));}
function factionPanel(i){
 if(!faction41(i))return u.reply(i,'Acesso exclusivo a faccionados registrados e staff.');
 if(!fac(i))return v41FactionView(i);
 const e=ensure(db.read()),a=e.contas[i.user.id];
 if(!a)return u.reply(i,'Você precisa abrir primeiro sua conta no Banrisul RP para usar a carteira de facção.');
 if(a.carteiraFaccaoRemovidaEm)return u.reply(i,'Sua carteira de facção foi removida pela administração. O Banrisul continua ativo. Uma nova recompensa RP concedida pela staff poderá reativar a carteira.');
 const rate=e.config.taxaLavagem,job=activeWash(e,i.user.id);
 const card=E('Facções RP | Central Financeira',
  'Gestão financeira das facções do Gramado Brasil Roleplay. Use empresas próprias ou empresas de organizações das quais você é membro autorizado.',0x753b4a)
 .addFields(
 {name:'Dinheiro sujo disponível',value:money(a.sujo),inline:true},
 {name:'Saldo limpo no Banrisul',value:money(available(a)),inline:true},
 {name:'Operações empresariais',value:'Escolha entre **3, 6, 9 ou 12 parcelas** (15, 30, 45 ou 60 minutos). Cada crédito ocorre a cada 5 minutos. Mais parcelas reduzem o nível de risco calculado, mas nunca o eliminam.'}
 );
 if(job){
  const seconds=Math.max(0,Math.ceil((job.termino-Date.now())/1000));
  const situacao=job.status==='aguardando_desbloqueio'?'Parcela retida por bloqueio judicial':job.status==='aguardando_empresa'?'Parcela retida por medida empresarial':seconds===0?'Liquidando parcelas pendentes':`${Math.ceil(seconds/60)} minuto(s) restante(s)`;
  card.addFields({name:'Operação em andamento',value:`**Empresa:** ${cleanText(job.empresaNome,70)}\n**Valor reservado:** ${money(job.valor)}\n**Crédito previsto:** ${money(job.liquido)}\n**Já liberado:** ${money(job.creditado||0)} (${job.parcelasPagas||0}/${washSteps(job)} parcelas)\n**Ainda pendente:** ${money(job.liquido-(job.creditado||0))}\n**Etapa:** ${washStage(job,Date.now())}\n**Situação:** ${situacao}\n**Conclusão prevista:** <t:${Math.floor(job.termino/1000)}:F>\n**Recibo:** \`${job.id}\``});
 }
 if(locked(a))card.addFields({name:'Bloqueio judicial',value:'A conta permanece apenas para consulta. Operações pendentes aguardam o desbloqueio.'});
 const buttons=job||locked(a)?[R(B('lavarstatus','Acompanhar operação'),B('fahist','Histórico'),B('facinstrucoes','Instruções'),B('facrefresh','Atualizar',ButtonStyle.Secondary))]:[R(B('lavar','Nova operação',ButtonStyle.Success),B('fahist','Histórico'),B('facinstrucoes','Instruções'),B('facrefresh','Atualizar',ButtonStyle.Secondary))];
 if(staff41(i))buttons.push(R(B('v41_faclist','Consulta administrativa')));
 return reply(i,card,buttons);
}

function exchange(i){
 const e=ensure(db.read()),a=e.contas[i.user.id];
 if(!a)return reply(i,E('BVG | Acesso ao mercado','Abra uma conta Banrisul RP para negociar ações.'));
 const ativos=Object.values(e.ativos),r=walletStats(e,i.user.id);
 const deltas=ativos.map(assetDelta).filter(x=>x!==null);
 const media=deltas.length?deltas.reduce((s,n)=>s+n,0)/deltas.length:null;
 const card=E('BVG | Bolsa de Valores de Gramado',
  '**Mercado de investimentos do RP**\nConsulte os preços, compre ações e venda quando desejar. Seus investimentos não têm prazo de validade.',0x12537c)
 .addFields(
 {name:'Valor da carteira',value:`**${money(r.total)}**`,inline:true},
 {name:'Resultado da carteira',value:walletOutcome(r),inline:true},
 {name:'Lucro / prejuízo total BVG',value:walletTotalOutcome(r),inline:true},
 {name:'Saldo para investir',value:money(available(a)),inline:true},
 {name:'Vendas realizadas',value:r.temVendas?`${resultText(r.realizado)}${r.realizadoParcial?' (resultado parcial)':''}`:'Sem vendas registradas',inline:true},
 {name:'Dividendos recebidos',value:money(r.dividendos),inline:true},
 {name:'Variação média das cotações (5 minutos)',value:pctText(media)},
 {name:'Cotações atuais',value:ativos.length?ativos.slice(0,7).map(x=>`**${x.ticker}** · ${cleanText(x.nome,45)}\n${money(x.preco)} por ação · ${x.suspenso?'Negociação suspensa':pctText(assetDelta(x))}`).join('\n\n'):'Ainda não existem empresas listadas.'}
 );
 if(ativos.length>7)card.addFields({name:'Outros ativos',value:`${ativos.length-7} outros ativos disponíveis na seleção de compra.`});
 if(r.parcial)card.addFields({name:'Histórico',value:'Algumas posições antigas não possuem custo de aquisição completo. Os resultados exibidos podem ser parciais.'});
 card.setFooter({text:'Cotações e saldos GBRP • Gramado Brasil Roleplay'});
 return reply(i,card,[...(locked(a)?[R(B('wallet','Minha carteira'),B('bvginstrucoes','Instruções'),B('consultabvg','Atualizar',ButtonStyle.Secondary))]:[R(B('buy','Comprar ações',ButtonStyle.Success),B('sell','Vender ações',ButtonStyle.Danger)),R(B('wallet','Minha carteira'),B('bvginstrucoes','Instruções'),B('orders','Ordens antigas'),B('consultabvg','Atualizar',ButtonStyle.Secondary))]),R(B('v35_center','Voltar aos investimentos',ButtonStyle.Secondary))]);
}
function portfolio(i){
 const e=ensure(db.read()),r=walletStats(e,i.user.id);
 const first=`**Valor atual das ações:** ${money(r.total)}\n**Lucro ou prejuízo total:** ${walletTotalOutcome(r)}\n**Ganho ou perda ainda não realizado:** ${walletOutcome(r)}\n**Resultado de vendas realizadas:** ${r.temVendas?resultText(r.realizado):'Sem vendas'}\n**Dividendos recebidos:** ${money(r.dividendos)}\n\n`;
 const items=r.posicoes.slice(0,16).map(({ativo:x,quantidade:n,atual,custo,confiavel,resultado})=>{
  const percent=confiavel&&custo>0?deltaPct(atual,custo):null;
  return `**${cleanText(x.nome,45)} (${x.ticker})**\n${n} ações · Cotação: ${money(x.preco)} · Valor atual: ${money(atual)}\nVariação da cotação: ${pctText(assetDelta(x))}\n${confiavel?`Custo: ${money(custo)} · **${resultado>=0?'Ganho':'Perda'}: ${resultText(resultado)}**${percent===null?'':` (${pctText(percent)})`}`:'Custo histórico indisponível; resultado não calculado.'}`;
 });
 const tail=r.posicoes.length>16?`\n\nExibindo 16 de ${r.posicoes.length} posições.`:'';
 return reply(i,E('BVG | Minha carteira',(first+(items.length?items.join('\n\n'):'Você ainda não possui ações.')+tail).slice(0,3800),0x12537c),[R(B('consultabvg','Voltar à Bolsa',ButtonStyle.Secondary),B('bvginstrucoes','Instruções'))]);
}
function showOrders(i){const e=ensure(db.read()),xs=Object.values(e.ordens).filter(o=>o.uid===i.user.id&&o.status==='aberta');return reply(i,E('📑 BVG | Ordens antigas pendentes',xs.length?'Estas são ordens do sistema anterior que ainda aguardam execução. Você pode cancelá-las para liberar valores reservados.\n\n'+xs.slice(0,15).map(o=>`\`${o.id}\` ${o.lado.toUpperCase()} ${o.ticker} • ${o.resto} restantes • limite ${money(o.preco)}`).join('\n'):'✅ Você não tem ordens antigas aguardando.'),xs.length?[R(B('cancelorder','Cancelar ordem antiga'),B('consultabvg','Voltar à Bolsa'))]:[R(B('consultabvg','Voltar à Bolsa'))]);}
function selectAsset(i,side){
 const e=ensure(db.read()),ac=e.contas[i.user.id];if(!ac)throw Error('Abra sua conta bancária antes de investir.');mustUnlocked(ac);
 const all=Object.values(e.ativos).filter(x=>!x.suspenso&&(side==='buy'||(x.holders?.[i.user.id]||0)>0));
 if(!all.length)return u.reply(i,side==='buy'?'Não há ativos disponíveis para compra neste momento.':'Você não possui ações disponíveis para vender.');
 const opts=all.slice(0,25).map(x=>({label:`${x.ticker} • ${cleanText(x.nome,60)}`.slice(0,100),description:`${money(x.preco)} por ação${side==='sell'?` • Você possui ${x.holders[i.user.id]}`:''}`.slice(0,100),value:x.ticker}));
 const menu=new StringSelectMenuBuilder().setCustomId('eco:chooseasset:'+side).setPlaceholder(side==='buy'?'Selecione a empresa para comprar':'Selecione suas ações para vender').addOptions(opts);
 return u.reply(i,{embeds:[E(side==='buy'?'BVG | Comprar ações':'BVG | Vender ações',`Selecione ${side==='buy'?'a empresa':'as ações da sua carteira'} na lista e informe a quantidade.\n${all.length>25?'Exibindo os primeiros 25 ativos.':''}`,0x12537c)],components:[new ActionRowBuilder().addComponents(menu)],allowedMentions:{parse:[]}});
}
function economyCompanyFor(i,cid,isAdmin=false){
 const c=ensure(db.read()).empresas[cid];
 if(!activeCompany(c)||(isAdmin?!adm(i):c.owner!==i.user.id))throw Error('Empresa não encontrada ou sem permissão.');
 return c;
}
// === V8: relatório financeiro empresarial fundamentado nos registros existentes ===
function companyRecords(e,c,periodDays=30){
 const since=Date.now()-periodDays*86400000;
 return e.movimentos.filter(x=>x.empresa===c.id&&(x.em||0)>=since).sort((a,b)=>(b.em||0)-(a.em||0));
}
function corporateReport(i,c){
 const isAdmin=adm(i),isOwner=c.owner===i.user.id;
 if(!isAdmin&&!isOwner)throw Error('Relatórios empresariais são restritos ao proprietário e à administração. O acesso policial aos lançamentos exige mandado, pela investigação.');
 const e=ensure(db.read()),rows=companyRecords(e,c),wash=Object.values(e.lavagens).filter(x=>x.empresa===c.id);
 const cashIn=rows.filter(x=>x.tipo==='comissao_empresa_rp').reduce((v,x)=>v+x.valor,0);
 const costs=rows.filter(x=>x.tipo==='manutencao_empresa').reduce((v,x)=>v-Math.min(0,x.valor),0);
 const pixOut=rows.filter(x=>x.tipo==='pix_empresa').reduce((v,x)=>v-Math.min(0,x.valor),0);
 const pixIn=rows.filter(x=>x.tipo==='pix_empresa_recebido').reduce((v,x)=>v+x.valor,0);
 const delivered=rows.filter(x=>x.tipo==='lavagem_parcela').reduce((v,x)=>v+x.valor,0);
 const pending=wash.filter(isActiveWash),totals=wash.reduce((v,x)=>v+x.valor,0);
 const friendly={lavagem_reservada:'Reserva de operação',lavagem_parcela:'Crédito operacional associado',comissao_empresa_rp:'Comissão de serviço',manutencao_empresa:'Manutenção empresarial',pix_empresa:'PIX empresarial enviado',pix_empresa_recebido:'PIX empresarial recebido',liberacao_empresarial_rp:'Liberação administrativa'};
 const lines=rows.slice(0,7).map(x=>`**${friendly[x.tipo]||cleanText(x.tipo.replace(/_/g,' '),38)}** • ${money(x.valor)}\n${fmtDate(x.em)} • Referência \`${x.id}\``).join('\n\n')||'Nenhuma movimentação vinculada à empresa nos últimos 30 dias.';
 const embed=E('Banrisul RP | Relatório empresarial',`**${cleanText(c.nome,80)}**\nTitular: ${p38Mention(c.owner)}  •  Registro: \`${c.id}\`\nSituação: **${companyStatus(c)}**  •  Atividade: **${level(c).nome}**\n\n━━━━━━━━━━━━━━━━━━━━\n**Visão financeira • últimos 30 dias**\nConsolidado dos registros do Banrisul RP.`,0x225a85)
 .addFields(
  {name:'Saldo e disponibilidade',value:`**Saldo atual:** ${money(c.saldo||0)}\n**Disponível:** ${money(available(c))}\n**Manutenção pendente:** ${money(c.dividaManutencao||0)}`,inline:true},
  {name:'Entradas e saídas',value:`**Comissões creditadas:** ${money(cashIn)}\n**Manutenção debitada:** ${money(costs)}\n**PIX enviados:** ${money(pixOut)}\n**PIX recebidos:** ${money(pixIn)}`,inline:true},
  {name:'Atividade empresarial',value:`**Solicitações:** ${wash.length}\n**Em processamento:** ${pending.length}\n**Volume reservado histórico:** ${money(totals)}\n**Créditos pessoais associados (30 dias):** ${money(delivered)}`},
  {name:'Últimas movimentações',value:lines.slice(0,1024)},
  {name:'Informações do relatório',value:'Os dados representam lançamentos vinculados ao cadastro empresarial. Créditos em contas pessoais não são considerados receita do caixa da empresa.'});
 const buttons=isAdmin?[R(B('backcompanyadmin:'+c.id,'Voltar à gestão',ButtonStyle.Secondary),B('inspectionpanel:'+c.id,'Fiscalizações'))]:[R(B('companyops','Voltar às empresas',ButtonStyle.Secondary))];
 return reply(i,embed,buttons);
}
function inspectionPanel(i,c){
 if(!adm(i))throw Error('Fiscalizações são exclusivas da administração.');
 const e=ensure(db.read()),ev=Object.values(e.eventosRp).filter(x=>x.empresa===c.id).sort((a,b)=>b.em-a.em),open=ev.filter(x=>x.status==='pendente');
 const recent=ev.slice(0,8).map(x=>`\`${x.id}\` • ${fmtDate(x.em)}\n${cleanText(x.tipo,70)} • ${cleanText(x.status||'registrada',40)}${x.resultado?` • ${cleanText(x.resultado,30)}`:''}${x.alertaId?` • Alerta \`${x.alertaId}\``:''}${x.conclusao?`\nConclusão: ${cleanText(x.conclusao,160)}`:(x.nota?`\n${cleanText(x.nota,140)}`:'')}`).join('\n\n')||'Sem fiscalizações registradas.';
 return reply(i,E('Fiscalização empresarial RP | Controle',`**${cleanText(c.nome,70)}** • \`${c.id}\`\n**Fiscalizações pendentes:** ${open.length} • **Total:** ${ev.length}\n\n${recent}`.slice(0,3800),0x715c43),[
 R(B('inspectionnew:'+c.id,'Abrir fiscalização'),B('inspectionfinish:'+c.id,'Concluir fiscalização')),
 R(B('companyreport:'+c.id,'Relatório financeiro'),B('backcompanyadmin:'+c.id,'Voltar',ButtonStyle.Secondary))]);
}
function dossierPanel(i,caseId){
 if(!investigator(i)&&!adm(i))throw Error('Dossiê sigiloso: exclusivo PC/PF e administração.');
 const e=ensure(db.read()),x=e.casos[caseId];if(!activeCase(x))throw Error('Investigação não encontrada ou excluída.');
 const c=e.empresas[x.empresa];
 const inspections=Object.values(e.eventosRp).filter(ev=>ev.empresa===x.empresa).sort((a,b)=>a.em-b.em);
 const steps=[`Abertura do caso: ${fmtDate(x.quando)}`,x.responsavel?`Responsável: ${p38Mention(x.responsavel)}`:'Aguardando responsável',x.relatorioEm?`Relatório registrado em ${fmtDate(x.relatorioEm)}`:'Relatório ainda não apresentado',`Mandado bancário: ${bankWarrantStatus(x)}`];
 const observations=inspections.slice(-8).map(ev=>`${fmtDate(ev.em)} • ${cleanText(ev.tipo,55)} • ${cleanText(ev.status||'registrada',40)}`).join('\n')||'Nenhuma fiscalização relacionada.';
 const card=E('Inteligência financeira | Dossiê de investigação',`**Protocolo:** \`${x.id}\` • **Acesso:** PC/PF\n**Cidadão:** ${p38Mention(x.uid)}\n**Empresa:** ${c?cleanText(c.nome,75):'Cadastro indisponível'}\n**Evento:** ${cleanText(x.evento||'Ocorrência financeira RP',100)}\n\nO alerta inicial é um indício, não uma comprovação de culpa. A consulta aos lançamentos bancários exige mandado registrado pelo Judiciário.`,0x536981)
 .addFields(
  {name:'Linha do tempo',value:steps.join('\n').slice(0,1024)},
  {name:'Fiscalizações relacionadas',value:observations.slice(0,1024)},
  {name:'Relatório do policial',value:cleanText(x.relatorio||'Ainda não registrado.',950)},
  {name:'Evidências registradas',value:(x.evidencias||[]).slice(-4).map(ev=>`${cleanText(ev.tipo,35)} • ${p38Mention(ev.autor)}\n${cleanText(ev.url,160)}`).join('\n')||'Nenhuma evidência anexada.'});
 return reply(i,card,[R(B('caseback:'+x.id,'Voltar ao caso',ButtonStyle.Secondary))]);
}
async function bankMovementsPanel(i,caseId){
 const e=ensure(db.read()),x=e.casos[caseId];if(!activeCase(x))throw Error('Investigação inexistente ou excluída.');
 checkBankWarrant(i,x);
 const c=e.empresas[x.empresa];if(!c)throw Error('Empresa vinculada ao mandado não encontrada.');
 // Consulta limitada aos lançamentos atribuídos à empresa do caso, últimos 30 dias.
 // Não incluir movimentações bancárias de outras contas/empresas.
 const rows=companyRecords(e,c,30);
 const lines=rows.slice(0,15).map(r=>`${fmtDate(r.em)} • ${cleanText(r.tipo,40)} • ${money(r.valor)}\nRegistro: \`${r.id}\``).join('\n\n')||'Nenhum lançamento bancário associado no período.';
 const card=E('Inteligência financeira | Extrato autorizado',`**Mandado:** ${cleanText(x.mandadoBancario.numero,90)}\n**Investigação:** \`${x.id}\`\n**Empresa:** ${cleanText(c.nome,70)}\n**Autorização registrada por:** ${p38Mention(x.mandadoBancario.juiz)}\n**Validade:** ${fmtDate(x.mandadoBancario.ate)}\n**Período consultado:** últimos 30 dias\n\n**Lançamentos bancários da empresa**\n${lines}`.slice(0,3900),0x365d7b);
 await audit(i.client,'consulta de extrato com mandado',`Policial ${p38Mention(i.user.id)} consultou empresa ${c.id} do caso ${x.id} • mandado ${x.mandadoBancario.numero}.`);
 return reply(i,card,[R(B('caseback:'+x.id,'Voltar à investigação',ButtonStyle.Secondary))]);
}
function companyHistoryPanel(i,c){
 const e=ensure(db.read());
 const jobs=Object.values(e.lavagens).filter(x=>x.empresa===c.id).sort((a,b)=>b.inicio-a.inicio).slice(0,12);
 const corpo=jobs.length?jobs.map(x=>`**${x.id}** • ${fmtDate(x.inicio)}\n${money(x.valor)} solicitados • ${money(x.creditado||0)}/${money(x.liquido)} creditados • ${cleanText(x.status,45)}`).join('\n\n'):'Sem operações empresariais registradas.';
 const corporateMov=e.movimentos.filter(x=>x.empresa===c.id&&['comissao_empresa_rp','manutencao_empresa'].includes(x.tipo)).slice(-6).reverse().map(x=>`• ${fmtDate(x.em)}: ${cleanText(x.tipo,30)} ${money(x.valor)}`).join('\n');
 return reply(i,E('Empresa RP | Histórico',`**${cleanText(c.nome,65)}**\n**Atividade:** ${level(c).nome} • **Situação:** ${companyStatus(c)}\n**Total processado:** ${money(c.volumeLavagemRp||0)} • **Operações:** ${c.lavagensRp||0}\n**Manutenção semanal:** ${money(level(c).manutencao)} • **Débito pendente:** ${money(c.dividaManutencao||0)}\n\n${corpo}${corporateMov?'\n\n**Caixa empresarial (últimos registros):**\n'+corporateMov:''}`.slice(0,3800),0x275576),[R(B('companyreport:'+c.id,'Relatório financeiro'),B('empresaAtualizar','Voltar à empresa',ButtonStyle.Secondary))]);
}

// Exclusões administrativas: os registros completos continuam no JSON para auditoria;
// em menus, empresas/casos marcados como excluídos deixam de aparecer.
function companyDeletionCheck(e,c){
 const issues=[];
 if(!activeCompany(c))return ['Empresa inexistente ou já excluída.'];
 if((c.saldo||0)!==0||(c.reservado||0)!==0||(c.bloqueado||0)!==0)issues.push(`Caixa empresarial não zerado (${money(c.saldo||0)}).`);
 if((c.dividaManutencao||0)>0)issues.push('Manutenção empresarial pendente.');
 if(c.judicialBlock?.active)issues.push('Empresa interditada judicialmente.');
 if(Object.values(e.lavagens).some(j=>j.empresa===c.id&&isActiveWash(j)))issues.push('Há operações financeiras em processamento.');
 if(Object.values(e.pendencias).some(p=>p.empresa===c.id&&p.tipo==='dividendo'&&['pendente','agendado'].includes(p.status)))issues.push('Há dividendos pendentes ou agendados.');
 if(Object.values(e.eventosRp).some(v=>v.empresa===c.id&&v.status==='pendente'))issues.push('Há fiscalizações em andamento.');
 
 if(Object.values(e.autorizacoesBancarias||{}).some(a=>validAuthorization(a)&&a.tipo==='empresa'&&a.alvo===c.id))issues.push('Existe autorização judicial vigente para extrato bancário desta empresa.');
 const asset=c.ticker&&e.ativos[c.ticker];
 if(asset){
  if(Object.entries(asset.holders||{}).some(([uid,qty])=>uid!==c.owner&&qty>0))issues.push('Existem ações de investidores externos; regularize-as antes da exclusão.');
  if(e.movimentos.some(t=>t.ticker===asset.ticker&&['compra_bvg','venda_bvg','dividendo'].includes(t.tipo)))issues.push('O ativo possui histórico de negociações ou dividendos. A exclusão exige encerramento financeiro específico para preservar os investidores.');
  if(Object.values(e.ordens).some(o=>o.ticker===asset.ticker&&o.status==='aberta'))issues.push('Existem ordens BVG abertas.');
  if(Object.values(e.pendencias).some(p=>p.ticker===asset.ticker&&p.tipo==='trade_simples'&&p.status==='pendente'))issues.push('Existem negociações BVG aguardando confirmação.');
 }
 return issues;
}
// V13 — Exclusão definitiva dos PAINÉIS ATIVOS mediante comando de administrador.
// Não bloqueia por saldo/mandado/ações. Encerra compromissos abertos, liquida posições
// existentes com moeda do RP e elimina casos, alertas e fiscalizações vinculados.
// Conserva recibos financeiros históricos e o protocolo administrativo para auditoria.
function creditOnDeletion(e,uid,amount,kind,meta){
 if(!Number.isSafeInteger(amount)||amount<0)throw Error('Valor monetário inválido na baixa administrativa.');
 if(amount===0)return false;
 const a=e.contas[uid];
 if(a&&Number.isSafeInteger((a[kind]||0)+amount))a[kind]=(a[kind]||0)+amount;
 else{
  const pending=e.creditosPendentesExclusao[uid]??={saldo:0,sujo:0};
  if(!Number.isSafeInteger(pending[kind]+amount))throw Error('Limite monetário de crédito pendente atingido.');
  pending[kind]+=amount;
 }
 if(kind==='saldo')ledger(e,'resgate_bvg_exclusao_empresa',uid,amount,meta);
 else ledger(e,'estorno_operacao_empresarial_encerrada',uid,amount,{...meta,moeda:'suja'});
 return Boolean(a&&Number.isSafeInteger(a[kind]));
}
// V21 — Encerramento forçado de conta RP. Não depende de regularização prévia.
function forceCloseAccount(e,p){
 const uid=p.dest,a=e.contas[uid],now=Date.now();
 if(!a)throw Error('Esta conta não existe ou já foi encerrada.');
 if(p.conta!==a.numero)throw Error('A conta selecionada mudou ou a confirmação é antiga. Abra Remover conta novamente.');
 const saldoRemovido=a.saldo||0,sujoRemovido=a.sujo||0;
 if(!Number.isSafeInteger(saldoRemovido)||saldoRemovido<0||!Number.isSafeInteger(sujoRemovido)||sujoRemovido<0)throw Error('Dados monetários inconsistentes. Nada foi alterado.');
 const summary={pendencias:0,ordens:0,operacoes:0,acoes:0,ativos:0,mandados:0,reservas:a.reservado||0,bloqueado:a.bloqueado||0,bloqueioJudicial: a.judicialBlock?{...a.judicialBlock}:null,creditosPendentes:e.creditosPendentesExclusao[uid]?{...e.creditosPendentesExclusao[uid]}:null,operacoesIds:[],pendenciasIds:[],ordensIds:[],posicoes:[],mandadosIds:[]};
 // Cancelar confirmações e dividendos associados à conta, sem tocar em saldos de terceiros.
 for(const [key,x] of Object.entries(e.pendencias)){
  if(x===p||!['pendente','agendado','preenchendo'].includes(x.status))continue;
  const pessoal=['pix','trade_simples','dividendo'].includes(x.tipo)&&x.uid===uid;
  if(!pessoal&&x.dest!==uid&&!(Array.isArray(x.users)&&x.users.includes(uid)))continue;
  if(x.tipo==='dividendo'&&x.status==='agendado'){
   const c=e.empresas[x.empresa];if(c)c.reservado=Math.max(0,(c.reservado||0)-(x.valor||0));
  }
  x.status='cancelado';x.canceladoEm=now;x.canceladoPor=p.uid;x.motivoCancelamento='encerramento_conta';summary.pendencias++;summary.pendenciasIds.push(key);
 }
 for(const [key,o] of Object.entries(e.ordens))if(o.uid===uid&&o.status==='aberta'){
  release(e,o);o.status='cancelada';o.canceladoEm=now;o.canceladoPor=p.uid;o.motivo='encerramento_conta';summary.ordens++;summary.ordensIds.push(key);
 }
 for(const [key,x] of Object.entries(e.lavagens))if(x.uid===uid&&isActiveWash(x)){
  x.status='cancelada_exclusao_conta';x.canceladoEm=now;x.canceladoPor=p.uid;x.motivoCancelamento=p.motivo;summary.operacoes++;summary.operacoesIds.push(key);
 }
 // As ações retornam ao estoque da BVG sem resgate para a conta excluída.
 // A empresa e as participações dos outros investidores continuam intactas.
 for(const asset of Object.values(e.ativos)){
  const qty=asset.holders?.[uid]||0;if(!qty)continue;
  if(!Number.isSafeInteger(qty)||qty<0||!Number.isSafeInteger((asset.sistema||0)+qty))throw Error('Dados de ações inconsistentes. Nada foi alterado.');
  asset.sistema=(asset.sistema||0)+qty;delete asset.holders[uid];
  summary.acoes+=qty;summary.ativos++;summary.posicoes.push({ticker:asset.ticker,quantidade:qty});
  ledger(e,'baixa_bvg_encerramento',uid,0,{ticker:asset.ticker,quantidade:qty,admin:p.uid,motivo:p.motivo});
 }
 for(const [key,x] of Object.entries(e.autorizacoesBancarias))if(x.tipo==='pessoa'&&x.alvo===uid&&x.ativo){
  x.ativo=false;x.revogadoEm=now;x.revogadoPor=p.uid;x.motivoRevogacao='Encerramento administrativo da conta: '+p.motivo;summary.mandados++;summary.mandadosIds.push(key);
 }
 close35(e,uid,summary,p.uid);
 delete e.creditosPendentesExclusao[uid];
 const tx=ledger(e,'encerramento_conta',uid,-saldoRemovido,{admin:p.uid,motivo:p.motivo,conta:a.numero,saldoBanrisulRemovido:saldoRemovido,saldoFaccaoRemovido:sujoRemovido,encerramentoForcado:true,resumo:summary});
 e.contasEncerradas[uid]={em:now,admin:p.uid,motivo:p.motivo,rg:a.rg,numero:a.numero,saldoBanrisulRemovido:saldoRemovido,saldoFaccaoRemovido:sujoRemovido,recibo:tx.id,resumo:summary};
 e.exclusoesAdministrativas.push({id:id('EXC'),tipo:'conta',alvo:uid,por:p.uid,motivo:p.motivo,em:now,recibo:tx.id,resultado:summary});
 delete e.contas[uid];p.status='concluido';p.finalizadoEm=now;
 return {p,tx,saldoRemovido,sujoRemovido,summary};
}
function deleteCompanyCascade(e,c,adminId,reason,now){
 if(!activeCompany(c))throw Error('Empresa inexistente ou já excluída.');
 const cid=c.id,ticker=c.ticker;
 const summary={ticker,ordens:0,dividendos:0,negociacoes:0,operacoes:0,acoes:0,acionistas:0,indenizado:0,casos:0,alertas:0,fiscalizacoes:0,mandados:0};
 // Todas as ordens abertas deixam de operar; compras têm valores reservados liberados.
 for(const o of Object.values(e.ordens))if(o.ticker===ticker&&ticker&&o.status==='aberta'){
  release(e,o);o.status='cancelada';o.canceladoEm=now;o.motivo='empresa_excluida';summary.ordens++;
 }
 for(const p of Object.values(e.pendencias)){
  if(p.empresa===cid&&p.tipo==='dividendo'&&['pendente','agendado'].includes(p.status)){
   if(p.status==='agendado')c.reservado=Math.max(0,(c.reservado||0)-p.valor);
   p.status='cancelado';p.canceladoEm=now;p.motivo='empresa_excluida';summary.dividendos++;
  }else if(ticker&&p.ticker===ticker&&p.tipo==='trade_simples'&&p.status==='pendente'){
   p.status='cancelado';p.canceladoEm=now;p.motivo='empresa_excluida';summary.negociacoes++;
  }
 }
 for(const p of Object.values(e.lavagens))if(p.empresa===cid&&isActiveWash(p)){
  // Parcela ainda não processada devolvida ao saldo de origem (moeda RP do jogo).
  const n=washSteps(p),paid=Math.max(0,Math.min(n,Number(p.parcelasPagas)||0));
  const returned=Math.max(0,(p.valor||0)-Math.floor((p.valor||0)*paid/n));
  creditOnDeletion(e,p.uid,returned,'sujo',{empresa:cid,operacao:p.id});
  p.status='cancelada_exclusao_empresa';p.canceladoEm=now;p.motivoCancelamento=reason;summary.operacoes++;
 }
 const asset=ticker&&e.ativos[ticker];
 if(asset&&asset.empresa===cid){
  // Resgate compulsório RP pela última cotação; não deixa ações fantasmas em carteiras.
  // Participações e lançamentos originais ficam somente no arquivo de auditoria.
  const held=Object.entries(asset.holders||{}).filter(([,qty])=>Number.isSafeInteger(qty)&&qty>0);
  for(const [uid,qty] of held){
   const amount=qty*asset.preco;
   if(!Number.isSafeInteger(amount)||amount<0)throw Error('Cotação/participação supera o limite monetário seguro; corrija o dado antes de encerrar.');
   creditOnDeletion(e,uid,amount,'saldo',{ticker,empresa:cid,quantidade:qty,origem:'resgate_bvg_administrativo'});
   summary.indenizado+=amount;summary.acionistas++;summary.acoes+=qty;
  }
  e.ativosEncerrados[ticker]={...asset,encerradoEm:now,encerradoPor:adminId,empresa:cid,encerramentoMotivo:reason,encerramentoTipo:'exclusao_empresa',resgateRpCentavos:summary.indenizado};
  delete e.ativos[ticker];
 }
 // A polícia investiga no RP: os registros financeiros de investigação são eliminados,
 // sem tocar nos movimentos bancários históricos de cidadãos não relacionados.
 for(const [key,x] of Object.entries(e.casos))if(x?.empresa===cid){delete e.casos[key];summary.casos++;}
 for(const [key,x] of Object.entries(e.alertasFinanceiros))if(x?.empresa===cid){delete e.alertasFinanceiros[key];summary.alertas++;}
 for(const [key,x] of Object.entries(e.eventosRp))if(x?.empresa===cid){delete e.eventosRp[key];summary.fiscalizacoes++;}
 for(const [key,a] of Object.entries(e.autorizacoesBancarias))if(a?.tipo==='empresa'&&a.alvo===cid){delete e.autorizacoesBancarias[key];summary.mandados++;}
 c.membros=[];c.statusRp='encerrada';c.excluidoEm=now;c.excluidoPor=adminId;c.exclusaoMotivo=reason;
 return summary;
}
// Retirada da BVG não é exclusão da empresa. O ativo fica arquivado e
// os registros de compras/vendas/dividendos permanecem íntegros.
function bvgDelistingCheck(e,c,asset){
 const issues=[];
 if(!activeCompany(c)||!asset||asset.empresa!==c.id||c.ticker!==asset.ticker)issues.push('Empresa ou ativo indisponível para retirada.');
 if(!asset||!c)return issues;
 const outside=Object.entries(asset.holders||{}).filter(([uid,n])=>uid!==c.owner&&Number(n)>0);
 if(outside.length)issues.push(`Há ${outside.length} investidor(es) externo(s) com ações. Os titulares precisam vender suas posições antes da retirada.`);
 if(Object.values(e.ordens).some(o=>o.ticker===asset.ticker&&o.status==='aberta'))issues.push('Existem ordens antigas abertas para este ativo. Cancele-as primeiro.');
 if(Object.values(e.pendencias).some(p=>p.ticker===asset.ticker&&((p.tipo==='dividendo'&&['pendente','agendado'].includes(p.status))||(p.tipo==='trade_simples'&&p.status==='pendente'))))issues.push('Há dividendos ou negociações pendentes. Regularize-os antes de retirar o ativo.');
 if(c.judicialBlock?.active)issues.push('A empresa está interditada judicialmente.');
 return issues;
}
function bvgDelistList(i){
 if(!adm(i))throw Error('Acesso restrito à administração.');
 const e=ensure(db.read()),listed=Object.values(e.empresas).filter(c=>activeCompany(c)&&c.ticker&&e.ativos[c.ticker]);
 if(!listed.length)return reply(i,E('BVG | Retirar empresa','Não há empresas listadas para retirar.',0x9c513a),[R(B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary))]);
 return reply(i,E('BVG | Retirar empresa','Selecione a empresa pelo nome. A retirada encerra a negociação do ativo, mas **não exclui a empresa nem apaga seu histórico**. Para proteger investidores, é necessário resolver posições externas e operações pendentes.',0x9c513a),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosebvgdelist').setPlaceholder('Empresa listada na BVG').addOptions(listed.slice(0,25).map(c=>({label:cleanText(c.nome,90),description:`Ativo: ${c.ticker} • Proprietário: ${c.owner}`.slice(0,100),value:c.id})))),R(B('staffrefresh','Voltar',ButtonStyle.Secondary))]);
}
function bvgDelistPreview(i,cid){
 if(!adm(i))throw Error('Somente a administração pode retirar ativos da BVG.');
 const e=ensure(db.read()),c=e.empresas[cid],a=c?.ticker?e.ativos[c.ticker]:null;
 if(!activeCompany(c)||!a)throw Error('Empresa não está listada na BVG.');
 const issues=bvgDelistingCheck(e,c,a);
 const msg=`**Empresa:** ${cleanText(c.nome,70)}\n**Proprietário:** ${p38Mention(c.owner)}\n**Ativo:** ${a.ticker}\n**Cotação atual:** ${money(a.preco)}\n**Ações em carteira de terceiros:** ${Object.entries(a.holders||{}).filter(([uid,n])=>uid!==c.owner&&n>0).reduce((s,[,n])=>s+Number(n),0)}\n\nA empresa continuará cadastrada no Banrisul. Os dados do ativo serão arquivados para auditoria, sem excluir negociações antigas.`;
 return reply(i,E('BVG | Confirmar retirada',msg+(issues.length?'\n\n**Pendências:**\n'+issues.map(x=>'• '+x).join('\n'):'\n\n**Sem pendências.**'),issues.length?0xb18a45:0x9c513a),issues.length?[R(B('bvgdelist','Voltar à lista',ButtonStyle.Secondary))]:[R(B('bvgdelistform:'+cid,'Continuar',ButtonStyle.Danger),B('bvgdelist','Cancelar',ButtonStyle.Secondary))]);
}
function caseDeletionCheck(e,c){
 const issues=[];
 if(!activeCase(c))return ['Investigação inexistente ou já excluída.'];
 if(validBankWarrant(c))issues.push('Há mandado bancário vigente; procure o juiz para revogá-lo antes da exclusão.');
 if(c.pedido?.status==='pendente')issues.push('Há medida judicial pendente vinculada ao caso.');
 if(c.pedido?.tipo==='EMPRESA'&&c.pedido?.status==='aprovado'&&e.empresas[c.empresa]?.judicialBlock?.active)issues.push('Há interdição judicial empresarial vigente vinculada ao caso.');
 return issues;
}
function deletionPreview(i,kind,item){
 if(!adm(i))throw Error('Apenas administradores autorizados podem excluir cadastros.');
 const e=ensure(db.read()),company=kind==='empresa',obj=company?e.empresas[item]:e.casos[item];
 if(!(company?activeCompany(obj):activeCase(obj)))throw Error('Registro não encontrado ou já excluído.');
 const issues=company?companyDeletionCheck(e,obj):caseDeletionCheck(e,obj);
 if(company){
  const related=Object.values(e.casos).filter(x=>x.empresa===obj.id).length;
  const alerts=Object.values(e.alertasFinanceiros).filter(x=>x.empresa===obj.id).length;
  const desc=`**Empresa:** ${cleanText(obj.nome,80)}\n**Proprietário:** ${p38Mention(obj.owner)}\n**Saldo empresarial:** ${money(obj.saldo||0)}\n**BVG:** ${obj.ticker||'Não listada'}\n\n**Exclusão administrativa forçada**: pode continuar independentemente de saldo, investigações, fiscalizações, mandados ou posições na BVG.\n\n**Efeitos imediatos:** empresa sai dos painéis; casos, alertas, fiscalizações e autorizações vinculados são removidos; ordens e operações abertas são canceladas; ativo BVG é retirado e posições dos acionistas são resgatadas pela última cotação. Saldo empresarial encerrado não é transferido ao proprietário.\n\n**Registros encontrados:** ${related} caso(s) antigo(s) e ${alerts} alerta(s).${issues.length?'\n\n**Pendências que serão tratadas automaticamente:**\n'+issues.map(x=>'• '+x).join('\n'):''}\n\nRecibos financeiros e protocolo de exclusão permanecem na auditoria.`;
  return reply(i,E('Administração | Excluir empresa',desc.slice(0,3900),0xa33434),[R(B('companydelform:'+item,'Continuar exclusão',ButtonStyle.Danger),B('empresaslista','Cancelar',ButtonStyle.Secondary))]);
 }
 const desc=`**Caso:** \`${obj.id}\`\n**Investigado:** ${p38Mention(obj.uid)}\n**Responsável:** ${obj.responsavel?`${p38Mention(obj.responsavel)}`:'Não assumido'}\n**Mandado:** ${bankWarrantStatus(obj)}\n\nO caso deixará as listas ativas; histórico administrativo preservado.`;
 return reply(i,E('Inteligência financeira | Excluir caso',desc+(issues.length?'\n\n**Pendências que impedem excluir:**\n'+issues.map(x=>'• '+x).join('\n'):'\n\n**Sem pendências impeditivas.**'),issues.length?0xa47731:0xa33434),issues.length?[R(B('investigacoes','Voltar',ButtonStyle.Secondary))]:[R(B('casedelform:'+item,'Continuar exclusão',ButtonStyle.Danger),B('investigacoes','Cancelar',ButtonStyle.Secondary))]);
}
function companyAdminPanel(i,c){
 return reply(i,E('Fiscalização empresarial RP',`**Empresa:** ${cleanText(c.nome,70)}\n**Registro:** \`${c.id}\`\n**Proprietário:** ${p38Mention(c.owner)}\n**Tipo RP:** ${c.tipoRp||'normal'}\n**Atividade:** ${level(c).nome}\n**Capacidade diária:** ${money(level(c).limite)}\n**Estado:** ${companyStatus(c)}\n**Manutenção semanal:** ${money(level(c).manutencao)}\n**Débitos:** ${money(c.dividaManutencao||0)}\n**Volume histórico:** ${money(c.volumeLavagemRp||0)}\n**Indicador interno de suspeita:** ${riskOfCompany(c)}/100\n\nSomente a equipe autorizada pode alterar classificação e suspensão administrativa. Decisões judiciais não podem ser desfeitas aqui.`,0x6b5c43),[R(B('configurecompany:'+c.id,'Configurar atividade/estado'),B('inspectionpanel:'+c.id,'Fiscalizações')),R(B('companyreport:'+c.id,'Relatório financeiro'),B('companydelpreview:'+c.id,'Excluir empresa',ButtonStyle.Danger),B('fiscalempresas','Outras empresas',ButtonStyle.Secondary))]);
}
function companyListPanel(i,isAdmin){
 const e=ensure(db.read()),companies=Object.values(e.empresas).filter(c=>activeCompany(c)&&(isAdmin||c.owner===i.user.id));
 if(!companies.length)return u.reply(i,'Nenhuma empresa cadastrada.');
 const menu=new StringSelectMenuBuilder().setCustomId(isAdmin?'eco:choosecompanyadmin':'eco:choosecompanyhistory').setPlaceholder('Selecione uma empresa').addOptions(companies.slice(0,25).map(c=>({value:c.id,label:cleanText(c.nome,95),description:`${level(c).nome} • ${companyStatus(c)}`.slice(0,100)})));
 return reply(i,E(isAdmin?'Administração | Fiscalização de empresas':'Empresas | Histórico financeiro',isAdmin?'Selecione a empresa para consultar atividade, manutenção, auditoria e situação administrativa.':'Selecione sua empresa para consultar as operações registradas.',0x225a85),[new ActionRowBuilder().addComponents(menu)]);
}
function companyDeletionList(i){
 if(!adm(i))throw Error('Acesso restrito à administração.');
 const cs=Object.values(ensure(db.read()).empresas).filter(activeCompany).sort((a,b)=>(b.criado||0)-(a.criado||0));
 if(!cs.length)return reply(i,E('Administração | Excluir empresa','Não há empresas ativas para excluir.'),[R(B('staffrefresh','Voltar',ButtonStyle.Secondary))]);
 return reply(i,E('Administração | Excluir empresa','Selecione a empresa pelo nome. A exclusão administrativa não será bloqueada por dívidas, fiscalizações, mandados ou ações na BVG. Pendências serão encerradas, e o ativo sairá da Bolsa.',0xa33434),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosecompanydelete').setPlaceholder('Escolha a empresa').addOptions(cs.slice(0,25).map(c=>({label:cleanText(c.nome,95),description:`${c.id} • ${c.ticker||'Não listada'}`.slice(0,100),value:c.id})))),R(B('empresaslista','Voltar às empresas',ButtonStyle.Secondary))]);
}
function casePanel(i,x,judicial=false){
 if(!activeCase(x))throw Error('Investigação excluída ou inexistente.');
 const evid=(x.evidencias||[]).slice(-4).map(ev=>`• ${cleanText(ev.tipo||'Prova',25)} por ${p38Mention(ev.autor)}: ${cleanText(ev.url,130)}`).join('\n')||'Ainda não registradas';
 const content=`**Caso:** \`${x.id}\`\n**Investigado:** ${p38Mention(x.uid)}\n**Empresa:** \`${x.empresa||'Não definida'}\`\n**Situação:** ${cleanText(x.status||'aguardando',70)}\n**Policial responsável:** ${x.responsavel?`${p38Mention(x.responsavel)}`:'Não assumido'}\n**Evento:** ${cleanText(x.evento||'Movimentação suspeita',100)}\n**Mandado para extrato:** ${bankWarrantStatus(x)}\n\n**Provas:**\n${evid}\n\n**Relatório:** ${cleanText(x.relatorio||'Ainda não apresentado',500)}`;
 const rows=[];
 if(!judicial&&(investigator(i)||adm(i))){
  if(investigator(i))rows.push(R(B('caseclaim:'+x.id,'Assumir caso'),B('caseevidence:'+x.id,'Adicionar prova'),B('casereport:'+x.id,'Relatório')));
  const second=[B('casedossier:'+x.id,'Ver dossiê')];
  if(investigator(i)&&validBankWarrant(x)&&x.responsavel===i.user.id)second.push(B('casebankrecords:'+x.id,'Ver extrato autorizado'));
  second.push(B('investigacoes','Voltar',ButtonStyle.Secondary));rows.push(R(...second));
  if(adm(i))rows.push(R(B('casedelpreview:'+x.id,'Excluir caso',ButtonStyle.Danger)));
 }
 if(judicial){
  if(magistrate(i)){
   rows.push(R(B('casewarrant:'+x.id,'Registrar mandado bancário'),B('caserevokewarrant:'+x.id,'Revogar mandado',ButtonStyle.Danger)));
  }
  rows.push(R(B('judicialprocessos','Voltar',ButtonStyle.Secondary)));
 }
 return reply(i,E(judicial?'Judiciário RP | Registro de mandados':'Inteligência financeira | Investigação',content.slice(0,3800),judicial?0x685575:0x4e6376),rows);
}
function caseListPanel(i,judicial=false){
 if(judicial&&!judge(i))throw Error('Acesso judicial restrito.');
 if(!judicial&&!investigator(i)&&!adm(i))throw Error('Somente Polícia Civil, Polícia Federal e administração.');
 const scope=ensure(db.read());
 // O procedimento de solicitação e a decisão ocorrem fora do bot. No painel judicial
 // apenas são registrados mandados já emitidos no RP para casos existentes.
 const list=Object.values(scope.casos).filter(activeCase).sort((a,b)=>(b.quando||0)-(a.quando||0));
 if(!list.length)return reply(i,E(judicial?'Judiciário RP | Registro de mandados':'Inteligência financeira | Investigações','Nenhum caso registrado neste momento.'));
 const opts=list.slice(0,25).map(x=>({label:`${x.id} • ${cleanText(x.status||'aguardando',40)}`.slice(0,100),description:`Empresa ${cleanText(x.empresa||'?',45)} • ${judicial?bankWarrantStatus(x):'Investigação'}`.slice(0,100),value:x.id}));
 return reply(i,E(judicial?'Judiciário RP | Registro de mandados':'Inteligência financeira | Casos sigilosos',judicial?'Selecione um caso para registrar ou revogar um mandado bancário já concedido durante o RP. Pedidos e decisões judiciais não são feitos pelo bot.':'Selecione um caso para consultar as evidências e os relatórios. Extratos bancários exigem mandado judicial registrado.',0x52677c),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(judicial?'eco:pickcourtcase':'eco:pickcase').setPlaceholder('Escolha um caso').addOptions(opts))]);
}
function chooseUser(i,action){
 if(!adm(i))return u.reply(i,'Acesso exclusivo da administração.');
 if(action==='debitolimpo')return staffAccountsSelect(i);
 if(action==='encerrarconta')return staffAccountsSelect(i,0,true);
 const titles={addlimpo:'Adicionar dinheiro limpo',empresaadd:'Registrar empresa'};
 const menu=new UserSelectMenuBuilder().setCustomId('eco:chooseuser:'+action).setPlaceholder('Selecione uma pessoa do servidor').setMinValues(1).setMaxValues(1);
 return reply(i,E('Administração | '+titles[action],'Selecione o cidadão diretamente pelo perfil do Discord. Não é necessário copiar nem digitar o ID.',0x244d86),[new ActionRowBuilder().addComponents(menu)]);
}
function chooseCrimeMembers(i){
 if(!adm(i))return u.reply(i,'Acesso exclusivo da administração.');
 const menu=new UserSelectMenuBuilder().setCustomId('eco:chooseusers:assalto').setPlaceholder('Selecione de 1 a 25 participantes').setMinValues(1).setMaxValues(25);
 return reply(i,E('Administração | Recompensa do RP','Selecione um ou vários participantes e avance para informar o valor total e o tipo do crime.',0x244d86),[new ActionRowBuilder().addComponents(menu)]);
}
function chooseCompany(i){
 if(!adm(i))return u.reply(i,'Acesso exclusivo da administração.');
 const companies=Object.values(ensure(db.read()).empresas).filter(c=>activeCompany(c)&&!c.ticker&&c.tipoRp!=='fantasma');
 if(!companies.length)return reply(i,E('BVG | Cadastrar empresa','Não há empresas registradas aguardando listagem na BVG.'));
 const options=companies.slice(0,25).map(c=>({label:cleanText(c.nome,95),description:('Proprietário: '+(c.owner||'não definido')).slice(0,100),value:c.id}));
 return reply(i,E('Administração | Listagem na BVG','Selecione a empresa cadastrada. Depois informe o ticker, preço, quantidade e percentual de ações disponíveis.',0x244d86),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosecompany:listar').setPlaceholder('Escolha a empresa').addOptions(options))]);
}
async function select(i){
 if(i.customId?.startsWith('eco:'))economyGate41(i,i.customId.slice(4));
 if(i.customId.startsWith('eco:v35_'))return v35Select(i,i.customId.slice(4));
 if(i.customId==='eco:pix_company_recipient'){
  const e=ensure(db.read()),c=e.empresas[String(i.values?.[0]||'')],a=e.contas[i.user.id];
  if(!a?.numero)throw Error('Conta bancária indisponível.');mustUnlocked(a);pixCompanyCheck39(c,i.user.id);
  return i.showModal(M('pixform:empresa:'+c.id,'PIX para '+cleanText(c.nome,30),[['valor','Valor em R$']]));
 }
 if(i.customId==='eco:pix_recipient'){
  const [uid,numero,...extra]=String(i.values?.[0]||'').split(':'),e=ensure(db.read()),src=e.contas[i.user.id],dst=e.contas[uid];
  if(!src?.numero)throw Error('Você não possui conta Banrisul RP.');
  if(extra.length||!/^\d{15,22}$/.test(uid)||p38Owner(uid)===p38Owner(i.user.id)||!numero||!dst||String(dst.numero)!==numero)throw Error('Conta selecionada indisponível. Abra novamente o menu de transferência.');
  mustUnlocked(src);mustUnlocked(dst);
  return i.showModal(M(`pixform:${uid}:${numero}`,'PIX para '+(cleanText(dst.nome||'Cidadão',35).trim()||'Cidadão'),[['valor','Valor em R$']]));
 }
 if(['eco:pickcase','eco:pickcourtcase'].includes(i.customId))throw Error('Os casos internos foram desativados. Use o painel de autorizações bancárias.');
 if(i.customId.startsWith('eco:chooseuser:')){
  if(!adm(i))throw Error('Acesso exclusivo da administração.');
  const action=i.customId.split(':')[2],uid=i.values?.[0];
  if(!/^\d{15,22}$/.test(uid||''))throw Error('Selecione um usuário válido.');
  if(!['addlimpo','debitolimpo','encerrarconta','empresaadd'].includes(action))throw Error('Ação administrativa desconhecida.');
  if(action==='empresaadd')return i.showModal(M('empresaaddform:'+uid,'Cadastro empresarial',[['nome','Nome da empresa'],['setor','Setor da empresa'],['categoria','Tipo RP: NORMAL ou FANTASMA',true]]));
  // Menus antigos passam a seguir o fluxo V19, sem selecionar usuários sem conta.
  if(action==='encerrarconta')return staffAccountsSelect(i,0,true);
  if(action==='debitolimpo')return staffAccountsSelect(i);
  return p38StaffTargets(i,uid,'credit');
 }
 if(i.customId==='eco:staff_account_select'||i.customId==='eco:staff_close_select'){
  if(!adm(i))throw Error('Gerenciamento de contas exclusivo da administração.');
  const uid=i.values?.[0],e=ensure(db.read());
  if(!/^\d{15,22}$/.test(uid||'')||!e.contas[uid]?.numero)throw Error('A conta selecionada não existe ou foi encerrada. Atualize a lista.');
  if(i.customId==='eco:staff_close_select')return i.showModal(M('encerrarform:'+uid,'Encerrar conta bancária',[['motivo','Justificativa (mínimo 5 caracteres)']]));
  return staffAccountDetails(i,uid);
 }
 if(i.customId==='eco:staff_alert_select'){
  if(!adm(i))throw Error('Gerenciamento de comunicados exclusivo da administração.');
  const key=i.values?.[0];
  if(!key||key.length>80)throw Error('Selecione um comunicado válido.');
  return staffCommunicationReview(i,key);
 }
 if(i.customId==='eco:chooseusers:assalto'){
  if(!adm(i))throw Error('Acesso exclusivo da administração.');
  const users=[...new Set(i.values||[])];
  if(!users.length||users.length>25||users.some(x=>!/^\d{15,22}$/.test(x)))throw Error('Selecione de 1 a 25 membros válidos.');
  const key=db.update(d=>{const e=ensure(d),k=id('ESC');e.pendencias[k]={id:k,tipo:'selecionar_crime',uid:i.user.id,users,status:'preenchendo',criado:Date.now()};return k;});
  return i.showModal(M('assaltoform:'+key,'Pagamento de crime RP',[['total','Valor total do crime em R$'],['crime','Tipo de crime no RP']]));
 }
 if(i.customId==='eco:pickmembercompany'){
  const cid=i.values?.[0],co=ensure(db.read()).empresas[cid];
  return memberCompanyPanel(i,co);
 }
 if(i.customId.startsWith('eco:memberaddselect:')){
  const cid=i.customId.slice('eco:memberaddselect:'.length);
  const uids=[...new Set(i.values||[])];
  if(!uids.length||uids.length>10||uids.some(uid=>!/^[0-9]{15,22}$/.test(uid)))throw Error('Selecione de 1 a 10 usuários válidos.');
  const out=db.update(d=>{
   const co=ensure(d).empresas[cid];
   if(!companyIsOwner(co,i.user.id))throw Error('Somente o proprietário pode adicionar membros.');
   const before=companyMemberIds(co),next=[...before];
   for(const uid of uids){if(uid===co.owner)continue;if(!next.includes(uid))next.push(uid);}
   if(next.length>COMPANY_MEMBER_LIMIT)throw Error(`Limite de ${COMPANY_MEMBER_LIMIT} membros por empresa atingido.`);
   co.membros=next;co.membrosModificadosEm=Date.now();
   return {nome:co.nome,adicionados:next.filter(uid=>!before.includes(uid)),cid};
  });
  await audit(i.client,'membros da empresa adicionados',`Proprietário ${p38Mention(i.user.id)} • ${cid} • membros: ${out.adicionados.map(uid=>`${p38Mention(uid)}`).join(', ')||'nenhum (já constavam)'}`);
  for(const uid of out.adicionados)await notify(i.client,uid,`Você foi adicionado(a) à empresa **${cleanText(out.nome,70)}** no Gramado Brasil Roleplay. Consulte sua participação em \`/empresa banco\`. Operações do RP exigem conta bancária e cargo Faccionado.`);
  return reply(i,E('Empresa RP | Membros adicionados',out.adicionados.length?`**${cleanText(out.nome,70)}**\nAdicionados: ${out.adicionados.map(uid=>`${p38Mention(uid)}`).join(', ')}\n\nAs operações financeiras continuam sujeitas às permissões do servidor.`:'Esses perfis já estavam cadastrados na empresa.'),[R(B('companymembers:'+cid,'Voltar aos membros',ButtonStyle.Secondary))]);
 }
 if(i.customId.startsWith('eco:memberremoveselect:')){
  const cid=i.customId.slice('eco:memberremoveselect:'.length),uid=i.values?.[0];
  if(!/^[0-9]{15,22}$/.test(uid||''))throw Error('Selecione um membro válido.');
  const out=db.update(d=>{
   const co=ensure(d).empresas[cid];
   if(!companyIsOwner(co,i.user.id))throw Error('Somente o proprietário pode remover membros.');
   const before=companyMemberIds(co);
   if(!before.includes(uid))throw Error('Este usuário não é membro desta empresa.');
   co.membros=before.filter(x=>x!==uid);co.membrosModificadosEm=Date.now();
   return {nome:co.nome,cid,uid};
  });
  await audit(i.client,'membro removido da empresa',`Proprietário ${p38Mention(i.user.id)} • ${cid} • removido ${p38Mention(uid)}`);
  await notify(i.client,uid,`Seu acesso como membro à empresa **${cleanText(out.nome,70)}** foi removido pelo proprietário. Operações do RP já iniciadas seguem o encerramento normal.`);
  return reply(i,E('Empresa RP | Membro removido',`**${cleanText(out.nome,70)}**\nO acesso de ${p38Mention(uid)} a novas operações nessa empresa foi revogado.`),[R(B('companymembers:'+cid,'Voltar aos membros',ButtonStyle.Secondary))]);
 }
 if(i.customId==='eco:choosecompany:listar'){
  if(!adm(i))throw Error('Acesso exclusivo da administração.');
  const cid=i.values?.[0],c=ensure(db.read()).empresas[cid];
  if(!activeCompany(c)||c.ticker)throw Error('A empresa não está disponível para listagem.');
  return i.showModal(M('listarform:'+cid,'Cadastrar na Bolsa BVG',[['ticker','Código na Bolsa (ex.: TEST3)'],['preco','Preço inicial por ação'],['acoes','Quantidade total de ações'],['float','Percentual público (máx. 75)']]));
 }
 if(i.customId.startsWith('eco:choosewashsteps:')){
  if(!fac(i))throw Error('Somente faccionados.');
  const cid=i.customId.slice('eco:choosewashsteps:'.length),steps=Number(i.values?.[0]);
  if(!WASH_OPTIONS.includes(steps))throw Error('Selecione 3, 6, 9 ou 12 parcelas.');
  const e=ensure(db.read()),co=e.empresas[cid],acct=e.contas[i.user.id];
  if(!companyCanOperate(co,i.user.id)||!companyReady(co))throw Error('Empresa não disponível ou você não é membro autorizado.');
  if(!acct)throw Error('Abra sua conta no Banrisul.');mustUnlocked(acct);
  if(activeWash(e,i.user.id)||Object.values(e.lavagens).some(x=>x.empresa===cid&&isActiveWash(x)))throw Error('Já existe uma operação em andamento.');
  return i.showModal(M('lavarform:'+cid+':'+steps,'Operação RP • '+steps+' parcelas',[['valor','Dinheiro sujo a processar (R$)']]));
 }
 if(i.customId==='eco:choosecompanyreport'){
  const c=economyCompanyFor(i,i.values?.[0],false);return corporateReport(i,c);
 }
 if(i.customId.startsWith('eco:pickinspectionfinish:')){
  if(!adm(i))throw Error('Apenas a administração.');
  const cid=i.customId.slice('eco:pickinspectionfinish:'.length),eventId=i.values?.[0],e=ensure(db.read()),ev=e.eventosRp[eventId];
  if(!ev||ev.empresa!==cid||ev.status!=='pendente'||!activeCompany(e.empresas[cid]))throw Error('Fiscalização indisponível ou já encerrada.');
  return i.showModal(M('inspectionfinishform:'+eventId,'Conclusão de fiscalização RP',[['resultado','REGULAR, IRREGULAR ou ENCAMINHAR'],['motivo','Conclusão fundamentada'],['url','Evidência (https) opcional',true]]));
 }
 if(i.customId==='eco:choosecompanyhistory'){
  const company=economyCompanyFor(i,i.values?.[0],false);
  return companyHistoryPanel(i,company);
 }
 if(i.customId==='eco:choosebvgdelist'){
  if(!adm(i))throw Error('Somente a administração pode retirar ativos da BVG.');
  return bvgDelistPreview(i,i.values?.[0]);
 }
 if(i.customId==='eco:choosecompanydelete'){
  if(!adm(i))throw Error('Acesso restrito à administração.');
  return deletionPreview(i,'empresa',i.values?.[0]);
 }
 if(i.customId==='eco:choosecompanyadmin'){
  if(!adm(i))throw Error('Acesso exclusivo da administração.');
  const company=ensure(db.read()).empresas[i.values?.[0]];
  if(!activeCompany(company))throw Error('Empresa não encontrada.');
  return companyAdminPanel(i,company);
 }
 if(i.customId==='eco:pickcase'||i.customId==='eco:pickcourtcase'){
  const judicial=i.customId==='eco:pickcourtcase';
  if(judicial&&!judge(i))throw Error('Apenas juiz e administração autorizada.');
  if(!judicial&&!investigator(i)&&!adm(i))throw Error('Exclusivo PC/PF e administração.');
  const caseData=ensure(db.read()).casos[i.values?.[0]];
  if(!activeCase(caseData))throw Error('Caso inexistente ou excluído.');
  return casePanel(i,caseData,judicial);
 }
 if(i.customId==='eco:jud_choose_user'){
  if(!magistrate(i))throw Error('Somente juízes podem registrar mandados.');
  return p38StaffTargets(i,i.values?.[0],'warrant');
 }
 if(i.customId==='eco:jud_company_select'){
  if(!magistrate(i))throw Error('Somente juízes podem registrar mandados.');
  return warrantModal(i,'empresa',i.values?.[0]);
 }
 if(i.customId==='eco:jud_revoke_select'){
  if(!magistrate(i))throw Error('Somente juízes podem revogar mandados.');
  const auth=ensure(db.read()).autorizacoesBancarias[i.values?.[0]];
  if(!validAuthorization(auth))throw Error('Mandado não encontrado ou não vigente.');
  return i.showModal(M('jud_revoke_form:'+auth.id,'Revogar mandado',[['motivo','Justificativa da revogação']]));
 }
 if(i.customId.startsWith('eco:finance_company_select:')){
  const m=/^eco:finance_company_select:(\d+)$/.exec(i.customId);
  if(!m)throw Error('Seleção cadastral inválida.');
  return policeCompanyDetailsPanel(i,i.values?.[0],Number(m[1]));
 }
 if(i.customId==='eco:finance_choose_auth'){
  if(!investigator(i))throw Error('Apenas PC e PF podem consultar extratos.');
  return policeStatementResponse(i,i.values?.[0],0);
 }
 if(i.customId==='eco:choosewashcompany'){
  if(!fac(i))throw Error('Somente faccionados.');
  const e=ensure(db.read()),company=e.empresas[i.values?.[0]],a=e.contas[i.user.id];
  if(!companyCanOperate(company,i.user.id))throw Error('Empresa não encontrada ou você não é membro autorizado.');
  if(!companyReady(company))throw Error('A empresa está suspensa, interditada ou possui manutenção pendente. Consulte a staff.');
  if(!a)throw Error('Conta não encontrada.');mustUnlocked(a);
  if(activeWash(e,i.user.id))throw Error('Você já possui uma operação em andamento.');
  const options=WASH_OPTIONS.map(n=>({label:`${n} parcelas • ${n*5} minutos`,value:String(n),description:n===3?'Processamento mais curto no RP':n===12?'Processamento mais longo, risco menor':'Créditos a cada cinco minutos'}));
  return reply(i,E('Operação empresarial | Parcelamento RP',`**Empresa:** ${cleanText(company.nome,75)}\nEscolha em quantas parcelas o valor líquido cairá na sua conta. Todas as opções liberam uma parcela a cada cinco minutos.\n\nMais parcelas reduzem moderadamente a chance de eventos simulados, mas nunca deixam o risco em zero.`,0x753b4a),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosewashsteps:'+company.id).setPlaceholder('Selecione a quantidade de parcelas').addOptions(options))]);
 }
 if(i.customId==='eco:choosefine'){const code=i.values?.[0],d=db.read(),r=d.policial?.registros?.[code],ac=ensure(d).contas[i.user.id];if(!r||r.tipo!=='multa'||r.uid!==i.user.id||r.situacao!=='ativo')throw Error('Multa não encontrada ou já paga.');if(!ac)throw Error('Conta inexistente.');mustUnlocked(ac);if(!Number.isSafeInteger(r.valor_centavos)||r.valor_centavos<=0)throw Error('Multa sem valor válido. Solicite à corporação a correção pelo /policial editar.');if(saldo(ac)<r.valor_centavos)throw Error('Você não tem saldo suficiente para pagar esta multa.');return reply(i,E('✅ Confirmar pagamento de multa',`🚔 **Infração:** ${cleanText(r.descricao,240)}\n**Registro:** \`${r.id}\`\n**Valor:** **${money(r.valor_centavos)}**\n**Saldo após pagamento:** ${money(available(ac)-r.valor_centavos)}\n\nConfirma o desconto da sua conta Banrisul RP?`,0xc08a36),[R(B('fineconfirm:'+r.id,'Confirmar pagamento',ButtonStyle.Success),B('multas','Voltar',ButtonStyle.Secondary))]);}
 if(!i.customId.startsWith('eco:chooseasset:'))return false;
 const side=i.customId.split(':')[2],ticker=i.values?.[0];if(!['buy','sell'].includes(side)||!ticker)throw Error('Escolha inválida.');
 const e=ensure(db.read()),a=e.ativos[ticker],ac=e.contas[i.user.id];if(!a||a.suspenso||!ac)throw Error('Ativo indisponível.');mustUnlocked(ac);
 if(side==='sell'&&!(a.holders?.[i.user.id]>0))throw Error('Você não possui ações deste ativo.');
 return i.showModal(M('instantform:'+side+':'+ticker,(side==='buy'?'Comprar':'Vender')+' • '+ticker,[['quantidade',side==='sell'?'Quantidade ou TUDO (todas as ações)':'Quantidade de ações (ex.: 10)']]));
}
function instantTrade(d,e,request){
 const {uid,ticker,lado,qty,preco}=request,a=e.ativos[ticker],c=e.contas[uid];
 if(!c||!a||a.suspenso)throw Error('Ativo ou conta indisponível.');mustUnlocked(c);
 if(a.preco!==preco)throw Error('A cotação mudou antes da confirmação. Abra a Bolsa e tente novamente com o preço atualizado.');
 if(lado==='compra'&&saldo(c)<preco*qty)throw Error('Saldo bancário insuficiente para comprar essa quantidade.');
 const priorSellOrders=Object.values(e.ordens).filter(o=>o.uid===uid&&o.ticker===ticker&&o.lado==='venda'&&o.status==='aberta');
 const reservedSell=priorSellOrders.reduce((n,o)=>n+o.resto,0);
 if(lado==='venda'){
  if((a.holders[uid]||0)<qty)throw Error('Você não possui essa quantidade de ações.');
  if((a.holders[uid]||0)-reservedSell<qty)for(const oldOrder of priorSellOrders){oldOrder.status='cancelada';oldOrder.canceladoEm=Date.now();oldOrder.motivo='substituida_por_venda_imediata';}
 }
 const statsAntes=lado==='venda'?positionStats(e,a,uid):null;
 const saldoAnterior=c.saldo;
 const o={id:id('ORD'),uid,ticker,lado,preco,quantidade:qty,resto:qty,criado:Date.now(),expira:null,status:'aberta',simples:true};
 e.ordens[o.id]=o;
 if(lado==='compra')c.reservado+=preco*qty;
 match(d,e,a,o);
 if(lado==='venda'&&o.resto){
  // A BVG recompra todo o restante usando emissão de moeda estritamente do RP.
  // Não há limite de liquidez, mas há verificação contra estouro de inteiros.
  const amount=o.resto*preco,quantity=o.resto;
  if(!Number.isSafeInteger(amount)||!Number.isSafeInteger(c.saldo+amount)||c.saldo+amount<0||!Number.isSafeInteger(a.sistema+quantity))throw Error('Valor acima do limite monetário seguro. Reduza a quantidade.');
  a.holders[uid]-=quantity;a.sistema+=quantity;c.saldo+=amount;
  e.bvgRecompras.total+=amount;e.bvgRecompras.acoes+=quantity;
  if(!Number.isSafeInteger(e.bvgRecompras.total)||!Number.isSafeInteger(e.bvgRecompras.acoes))throw Error('Limite de registros monetários da BVG atingido.');
  ledger(e,'venda_bvg',uid,amount,{ticker:a.ticker,quantidade:quantity,comprador:'BVG_RP',origemMoeda:'emissao_ficticia'});
  o.resto=0;
 }
 if(o.resto===qty){delete e.ordens[o.id];if(lado==='compra')release(e,o);throw Error('Não há ações disponíveis para compra. Nenhum dinheiro foi debitado.');}
 if(o.resto)release(e,o);
 o.status=o.resto?'parcial':'executada';
 o.canceladoEm=o.resto?Date.now():null;
 const recebido=lado==='venda'?c.saldo-saldoAnterior:saldoAnterior-c.saldo;
 let lucroRealizado=null;
 if(lado==='venda'&&statsAntes?.confiavel&&statsAntes.quantidade>=qty){const custoVendido=statsAntes.quantidade===qty?statsAntes.custo:Math.round(statsAntes.custo*qty/statsAntes.quantidade);lucroRealizado=recebido-custoVendido;}
 return {id:o.id,executadas:qty-o.resto,restantes:o.resto,valorEfetivo:recebido,lado,ticker,lucroRealizado};
}
function movementHistory(i,filter){const e=ensure(db.read()),rs=e.movimentos.filter(x=>x.uid===i.user.id&&!x.creditoCaixaV39&&p38HistoryCurrent(e,i.user.id,x)&&(filter==='todos'?!['comissao_empresa_rp','manutencao_empresa'].includes(x.tipo):(filter==='fac'?['lavagem','lavagem_parcela','assalto'].includes(x.tipo):false))).slice(-15).reverse();return reply(i,E('📜 Histórico financeiro',rs.length?rs.map(x=>`\`${x.id}\` • ${x.tipo} • ${money(x.valor)} • ${new Date(x.em).toLocaleString('pt-BR')}`).join('\n'):'Sem movimentações registradas.'));}

async function publishCompany(client,company){
 if(!activeCompany(company))return false;
 const e=ensure(db.read()),chId=e.config.canalEmpresas;if(!chId)return false;
 try{
  const ch=await u.channel(client,chId);
  const opt={embeds:[E('🏢 Registro de Empresa | Gramado Brasil RP',`**${cleanText(company.nome,70)}**\n\n📑 **Registro:** \`${company.id}\`\n👤 **Proprietário:** ${p38Mention(company.owner)}\n🏷️ **Setor:** ${cleanText(company.setor,60)}\n📅 **Cadastro:** ${fmtDate(company.criado)}\n📈 **Bolsa de Valores:** ${company.ticker?`✅ Listada na BVG como **${company.ticker}**`:'⏳ Empresa não listada'}\n\n💙 Empresa cadastrada pela administração do Gramado Brasil Roleplay.`,0x147cae).setFooter({text:'Cadastro administrativo • Registro empresarial'})],allowedMentions:{parse:[]}};
  let m=null;if(company.registryMessageId&&company.registryChannelId===chId){try{m=await ch.messages.fetch(company.registryMessageId);await ecoEdit(m,opt);}catch{m=null;}}
  if(!m)m=await ecoSend(ch,opt);
  db.update(d=>{const x=ensure(d).empresas[company.id];if(x){x.registryMessageId=m.id;x.registryChannelId=chId;}});
  return true;
 }catch(err){console.error('[economia:registro-empresas]',err.message);return false;}
}
async function publishAllCompanies(client){const es=Object.values(ensure(db.read()).empresas).filter(activeCompany);let success=0;for(const c of es){if(await publishCompany(client,c))success++;}return {success,total:es.length};}
function listCompanies(i){
 if(!adm(i))return u.reply(i,'Acesso exclusivo da administração.');
 const e=ensure(db.read()),list=Object.values(e.empresas).filter(activeCompany).sort((a,b)=>(b.criado||0)-(a.criado||0));
 const resumo=list.length?list.slice(0,14).map(c=>`**${cleanText(c.nome,60)}** • \`${c.id}\`\nProprietário: ${p38Mention(c.owner)} • BVG: ${c.ticker||'Não listada'}`).join('\n\n'):'Nenhuma empresa cadastrada.';
 const card=E('Banrisul RP | Gestão de empresas',`**${list.length} empresa(s) ativa(s)**\n\nEscolha uma função abaixo. Todos os controles empresariais estão reunidos aqui.\n\n${resumo}`.slice(0,3800),0x176a9e);
 if(list.length>14)card.addFields({name:'Outras empresas',value:`Mais ${list.length-14} empresa(s) não exibidas no resumo. Use as opções de gestão para selecioná-las.`});
 return reply(i,card,[
  R(B('empresaadd','Registrar empresa'),B('listar','Cadastrar na BVG'),B('bvgdelist','Retirar da BVG',ButtonStyle.Danger),B('excluirempresa','Excluir empresa',ButtonStyle.Danger)),
  R(B('staffdiv','Dividendos'),B('fiscalempresas','Fiscalizar empresas'),B('suspenderativo','Fiscalizar BVG')),
  R(B('configempresas','Configurar canal'),B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary))
 ]);
}

async function command(i){if(i.commandName==='banco')return p38BankPicker(i);if(i.commandName==='empresa')return companyPanel(i);if(i.commandName==='faccao')return factionPanel(i);if(i.commandName==='cassino')return casinoPanel(i);if(i.commandName==='painel')return staffPanel(i);if(i.commandName==='judicial'){if(!judge(i))return u.reply(i,'⛔ Exclusivo para juízes e administradores autorizados.');const n=i.options.getSubcommand();if(n==='processos')return judicialWarrantsPanel(i);const uid=p38Target(i,i.options.getUser('pessoa'),'banco');if(n==='bloquear-conta')return i.showModal(M('freeze:'+uid,'Bloqueio integral de conta',[['processo','Número do processo RP'],['motivo','Justificativa']]));if(n==='desbloquear-conta')return i.showModal(M('unfreeze:'+uid,'Desbloqueio integral de conta',[['processo','Número do processo RP'],['motivo','Justificativa']]));}return false;}
async function button(i){if(!i.customId.startsWith('eco:'))return false;const k=i.customId.slice(4);economyGate41(i,k);
if(k.startsWith('rank43:refresh:'))return rank43Panel(i,k.slice('rank43:refresh:'.length));
if(k.startsWith('rank43:'))return rank43Panel(i,k.slice(7));
if(k==='v41_companylist'||k.startsWith('v41_companylist:'))return v41CompanyView(i,Number(k.split(':')[1])||0);
if(k==='v41_faclist'||k.startsWith('v41_faclist:'))return v41FactionView(i,Number(k.split(':')[1])||0);
if(k.startsWith('casino_'))return casinoButton(i,k);
if(k.startsWith('v35_'))return v35Button(i,k);
if(k==='assumircaso'||/^(?:case|casedossier:|casedelpreview:|casedelform:)/.test(k))throw Error('A gestão de casos foi retirada do bot. As investigações acontecem no RP. Use /policial financeiro para alertas e extratos autorizados.');

if(k==='jud_new')return judicialTargetPanel(i);
if(k==='jud_person'){
 if(!magistrate(i))throw Error('Somente juízes podem registrar mandados.');
 return reply(i,E('Mandado bancário | Cidadão','Selecione a pessoa diretamente pelo perfil do Discord, sem digitar IDs.',0x524c70),[new ActionRowBuilder().addComponents(new UserSelectMenuBuilder().setCustomId('eco:jud_choose_user').setPlaceholder('Selecione o titular da conta'))]);
}
if(k==='jud_company')return judicialCompanySelect(i);
if(k==='jud_revoke')return judicialRevokePanel(i);
if(k==='staffaccounts')return staffAccountsSelect(i);
if(k.startsWith('staff_accounts_page:')){const page=Number(k.slice('staff_accounts_page:'.length));return staffAccountsSelect(i,page);}
if(k.startsWith('staff_close_page:')){const page=Number(k.slice('staff_close_page:'.length));return staffAccountsSelect(i,page,true);}
if(k.startsWith('staff_debit:')){
 if(!adm(i))throw Error('Retirada exclusiva da staff bancária.');
 const uid=k.slice('staff_debit:'.length),a=ensure(db.read()).contas[uid];
 if(!/^\d{15,22}$/.test(uid)||!a?.numero)throw Error('Conta Banrisul não encontrada. Atualize a consulta.');
 mustUnlocked(a);
 if(available(a)<=0)throw Error('Esta conta não possui saldo disponível para retirada.');
 return i.showModal(M('debitoform:'+uid,'Retirada administrativa',[['valor','Valor em reais'],['motivo','Justificativa (mínimo 5 caracteres)']]));
}
if(k.startsWith('factionwallet_preview:'))return staffFactionWalletPreview(i,k.slice('factionwallet_preview:'.length));
if(k.startsWith('factionwallet_modal:')){const uid=k.slice('factionwallet_modal:'.length);if(!adm(i))throw Error('Sem permissão.');const e=ensure(db.read());if(!e.contas[uid]||e.contas[uid].carteiraFaccaoRemovidaEm||activeWash(e,uid))throw Error('A carteira está indisponível para remoção.');return i.showModal(M('factionwallet_remove:'+uid,'Remover carteira de facção', [['confirmacao','Digite REMOVER para confirmar'],['motivo','Justificativa da remoção']]));}
if(k==='staffalerts')return staffCommunications(i);
if(k.startsWith('staff_alert_page:')){
 const page=Number(k.slice('staff_alert_page:'.length));
 if(!Number.isSafeInteger(page)||page<0)throw Error('Página de comunicados inválida.');
 return staffCommunications(i,page);
}
if(k.startsWith('staff_alert_confirm:'))return staffCommunicationReview(i,k.slice('staff_alert_confirm:'.length),true);
if(k.startsWith('staff_alert_delete:'))return staffCommunicationDelete(i,k.slice('staff_alert_delete:'.length));
if(k==='finance_refresh')return policeFinancePanel(i);
if(k==='finance_alerts')return financeAlertsPanel(i);
if(k==='finance_companies')return policeCompanyListPanel(i);
if(k.startsWith('finance_company_page:')){
 const m=/^finance_company_page:(\d+)$/.exec(k);
 if(!m)throw Error('Página cadastral inválida.');
 return policeCompanyListPanel(i,Number(m[1]));
}
if(k.startsWith('finance_page:')){
 if(!investigator(i))throw Error('Apenas PC e PF podem consultar extratos.');
 const m=/^finance_page:([A-Z0-9-]+):(\d+)$/.exec(k);
 if(!m)throw Error('Página ou mandado inválido.');
 return policeStatementResponse(i,m[1],Number(m[2]));
}
if(k==='p38switch')return p38BankPicker(i,false,true);
if(/^p38choose:[12]$/.test(k))return p38ChooseBank(i,Number(k.slice(-1)));
if(/^p38open:[12]$/.test(k))return p38OpenBank(i,Number(k.slice(-1)));
if(k.startsWith('p38target:')){const [,action,key]=k.split(':');return p38StaffTarget(i,action,key);}
if(k==='registrar')return p38BankPicker(i,true,true);

if(k==='pix')return pixMenu39(i);
if(k==='pix_person')return pixRecipients(i);
if(k==='pix_company')return pixCompanies39(i);
if(k.startsWith('pix_company_page:'))return pixCompanies39(i,Number(k.split(':')[1]));
if(k.startsWith('pix_page:'))return pixRecipients(i,Number(k.slice('pix_page:'.length)));
if(k==='pix_manual'){const src=ensure(db.read()).contas[i.user.id];if(!src?.numero)throw Error('Você não possui conta Banrisul RP.');mustUnlocked(src);return i.showModal(M('pixform','Transferência PIX RP',[['chave','Chave PIX do destinatário'],['valor','Valor em R$']]));}
if(k==='managemembers')return memberCompanyChoose(i);
if(k.startsWith('companymembers:')){
 const co=ensure(db.read()).empresas[k.slice('companymembers:'.length)];
 return memberCompanyPanel(i,co);
}
if(k.startsWith('companyaddmembers:')){
 const cid=k.slice('companyaddmembers:'.length),co=ensure(db.read()).empresas[cid];
 if(!companyIsOwner(co,i.user.id))throw Error('Somente o proprietário pode adicionar membros.');
 if(companyMemberIds(co).length>=COMPANY_MEMBER_LIMIT)throw Error('Esta empresa atingiu o limite de membros. Remova um membro antes de adicionar outro.');
 return reply(i,E('Empresa RP | Adicionar membros',`**${cleanText(co.nome,70)}**\nSelecione de 1 a 10 pessoas pelo perfil do Discord. Elas poderão utilizar esta empresa nas operações de facção do RP, mas não poderão enviar PIX do caixa empresarial ou solicitar dividendos.`,0x276d59),[new ActionRowBuilder().addComponents(new UserSelectMenuBuilder().setCustomId('eco:memberaddselect:'+cid).setPlaceholder('Selecione os membros da organização').setMinValues(1).setMaxValues(10)),R(B('companymembers:'+cid,'Cancelar',ButtonStyle.Secondary))]);
}
if(k.startsWith('companyremovemembers:')){
 const cid=k.slice('companyremovemembers:'.length),co=ensure(db.read()).empresas[cid];
 if(!companyIsOwner(co,i.user.id))throw Error('Somente o proprietário pode remover membros.');
 const members=companyMemberIds(co);
 if(!members.length)return reply(i,E('Empresa RP | Remover membros','Esta empresa ainda não possui membros cadastrados.'),[R(B('companymembers:'+cid,'Voltar',ButtonStyle.Secondary))]);
 return reply(i,E('Empresa RP | Remover membro',`**${cleanText(co.nome,70)}**\nSelecione quem deseja remover. O acesso para iniciar novas operações será revogado imediatamente.`,0xa35454),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:memberremoveselect:'+cid).setPlaceholder('Escolha um membro').addOptions(members.map(uid=>({label:`Membro ${uid}`,description:'Clique para remover este usuário da organização',value:uid})))),R(B('companymembers:'+cid,'Cancelar',ButtonStyle.Secondary))]);
}
if(k==='facrefresh')return factionPanel(i);if(k==='extrato')return movementHistory(i,'todos');if(k==='fahist')return movementHistory(i,'fac');if(k==='atualizar')return overview(i);if(k==='empresaAtualizar')return companyPanel(i);if(k==='staffrefresh')return staffPanel(i);if(k==='bankinfo')return reply(i,E('📖 Como funciona o Banrisul RP','🪪 **Primeiro:** obtenha seu RG aprovado.\n🏦 **Depois:** crie sua conta pelo botão de registro.\n💸 **PIX RP:** selecione uma conta cadastrada ou informe a chave GRP gerada pelo bot.\n📈 **BVG:** compre e venda ações de empresas do RP.\n🚔 **Multas:** consulte e quite infrações registradas pelo sistema policial.\n\n🔐 Apenas você pode ver o resultado de suas consultas.\n⚠️ Serviços exclusivos do Gramado Brasil Roleplay.'));if(k==='invest'||k==='consultabvg')return exchange(i);if(k==='wallet')return portfolio(i);if(k==='orders')return showOrders(i);
if(k==='facinstrucoes'){
 if(!fac(i))return u.reply(i,'Somente faccionados podem consultar estas instruções.');
 const taxa=ensure(db.read()).config.taxaLavagem;
 return reply(i,E('Facções RP | Instruções',`**Como funciona**\n1. A staff distribui recompensas de atividades de RP em dinheiro sujo.\n2. A staff registra empresas. O proprietário pode adicionar membros da organização em **/empresa banco** > Gerenciar membros.\n3. Proprietários e membros autorizados podem escolher a empresa em **Nova operação**, informar as parcelas e o valor da própria conta.\n4. O dinheiro sujo fica reservado em três fases, durante **15, 30, 45 ou 60 minutos**, conforme a escolha.\n5. O crédito é liberado em parcelas a cada **cinco minutos**. Mais parcelas reduzem o risco, mas nunca o anulam. O progresso persiste após reinícios.\n6. Cada empresa tem limite diário de processamento, custo periódico e uma classificação de atividade configurada pela staff.\n\n**Taxas do jogo:** empresa normal: ${taxa}%; empresa fantasma: ${Math.min(95,taxa+5)}%. Todas as operações pertencem ao RP.\n**Atenção:** apenas uma operação por jogador por vez. Movimentações podem gerar investigação policial sigilosa no RP. Bloqueios judiciais retêm as próximas parcelas. Fiscalizações e investigações são sigilosas.`,0x753b4a),[R(B('facrefresh','Voltar à facção',ButtonStyle.Secondary))]);
}
if(k==='bvginstrucoes')return reply(i,E('📖 BVG | Instruções para investir',`**🟢 Comprar**\nAbra **Comprar ações**, selecione uma empresa, informe quantas ações deseja e confirme.\n\n**🔴 Vender**\nAbra **Vender ações**, selecione uma posição da sua carteira, escolha a quantidade e confirme. Você decide quando vender: **as ações não possuem vencimento**.\n\n**📈 Valorização da Bolsa**\nA porcentagem ao lado de cada cotação compara o preço atual ao da atualização anterior (5 minutos). Os preços são definidos pela BVG e podem subir ou cair.\n\n**💼 Lucro e prejuízo**\nA carteira compara o valor atual das ações com seu custo médio de aquisição. O resultado é **não realizado** enquanto você não vender. Se o histórico antigo não for suficiente, o valor ficará indisponível em vez de ser estimado.\n\n**⚠️ Atenção**\nAs compras dependem de ações disponíveis; vendas rápidas de ações livres têm recompra garantida pelo mecanismo da BVG. Ativos podem ser suspensos pela staff. Tudo ocorre apenas com moeda do servidor.`,0x125f9b),[R(B('consultabvg','Voltar à Bolsa',ButtonStyle.Secondary))]);
if(k==='buy'||k==='sell')return selectAsset(i,k);
if(k==='cancelorder')return i.showModal(M('cancelorderform','Cancelar ordem',[['codigo','ID da ordem BVG']]));
if(k==='lavar'){
 if(!fac(i))return u.reply(i,'Somente faccionados.');
 const e=ensure(db.read()),a=e.contas[i.user.id];if(!a)throw Error('Conta não encontrada.');mustUnlocked(a);
 if(activeWash(e,i.user.id))throw Error('Você já possui uma operação em andamento.');
 if(a.sujo<=0)throw Error('Você não possui dinheiro sujo disponível.');
 const companies=Object.values(e.empresas).filter(c=>companyCanOperate(c,i.user.id)&&companyReady(c));
  if(!companies.length)return reply(i,E('Facções RP | Empresas','Você precisa ser proprietário ou membro autorizado de uma empresa ativa. Peça ao proprietário para adicionar seu perfil em **/empresa banco** > Gerenciar membros.',0x753b4a));
 const options=companies.slice(0,25).map(c=>({label:cleanText(c.nome,95),description:`${c.tipoRp==='fantasma'?'Fantasma RP':'Normal RP'} • ${level(c).nome} • limite ${money(level(c).limite)}`.slice(0,100),value:c.id}));
 return reply(i,E('Facções RP | Escolha a empresa','Selecione a empresa e, depois, o número de parcelas (3, 6, 9 ou 12). Cada parcela leva cinco minutos; o risco segue as regras financeiras do servidor.',0x753b4a),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosewashcompany').setPlaceholder('Escolha uma empresa do RP').addOptions(options))]);
}
if(k==='companyops')return companyListPanel(i,false);
if(k==='companyreports'){
 const companies=Object.values(ensure(db.read()).empresas).filter(c=>activeCompany(c)&&c.owner===i.user.id);
 if(!companies.length)return u.reply(i,'Você não possui empresas cadastradas.');
 const opts=companies.slice(0,25).map(c=>({label:cleanText(c.nome,95),value:c.id,description:`${level(c).nome} • ${companyStatus(c)}`.slice(0,100)}));
 return reply(i,E('Empresa RP | Relatórios financeiros','Selecione uma empresa para consultar o resumo financeiro e as operações registradas nos últimos 30 dias.',0x225a85),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosecompanyreport').setPlaceholder('Selecione uma empresa').addOptions(opts))]);
}
if(k.startsWith('companyreport:')){
 const c=ensure(db.read()).empresas[k.slice('companyreport:'.length)];if(!activeCompany(c)||(!adm(i)&&c.owner!==i.user.id))throw Error('Empresa indisponível ou sem autorização.');
 return corporateReport(i,c);
}
if(k.startsWith('backcompanyadmin:')){
 if(!adm(i))throw Error('Acesso administrativo obrigatório.');const c=ensure(db.read()).empresas[k.slice('backcompanyadmin:'.length)];if(!activeCompany(c))throw Error('Empresa não encontrada.');return companyAdminPanel(i,c);
}
if(k.startsWith('inspectionpanel:')){
 if(!adm(i))throw Error('Somente a administração.');const c=ensure(db.read()).empresas[k.slice('inspectionpanel:'.length)];if(!activeCompany(c))throw Error('Empresa não encontrada.');return inspectionPanel(i,c);
}
if(k.startsWith('inspectionnew:')){
 if(!adm(i))throw Error('Somente a administração.');const cid=k.slice('inspectionnew:'.length);if(!activeCompany(ensure(db.read()).empresas[cid]))throw Error('Empresa não encontrada.');
 return i.showModal(M('inspectionnewform:'+cid,'Abrir fiscalização no RP',[['motivo','Motivo da fiscalização (RP)'],['url','Link de prova (https), opcional',true]]));
}
if(k.startsWith('inspectionfinish:')){
 if(!adm(i))throw Error('Somente a administração.');const cid=k.slice('inspectionfinish:'.length),e=ensure(db.read());if(!activeCompany(e.empresas[cid]))throw Error('Empresa não encontrada.');
 const list=Object.values(e.eventosRp).filter(ev=>ev.empresa===cid&&ev.status==='pendente').sort((a,b)=>b.em-a.em);
 if(!list.length)return u.reply(i,'Não há fiscalizações pendentes nesta empresa.');
 const opts=list.slice(0,25).map(ev=>({label:`${ev.id} • ${cleanText(ev.tipo,60)}`.slice(0,100),description:fmtDate(ev.em),value:ev.id}));
 return reply(i,E('Concluir fiscalização RP','Escolha uma fiscalização pendente. Você deverá registrar um resultado e fundamentá-lo.',0x715c43),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:pickinspectionfinish:'+cid).setPlaceholder('Escolha a fiscalização').addOptions(opts))]);
}
if(k.startsWith('casedossier:'))return dossierPanel(i,k.slice('casedossier:'.length));
if(k.startsWith('casebankrecords:'))return bankMovementsPanel(i,k.slice('casebankrecords:'.length));
if(k.startsWith('casepetition:')||k.startsWith('casejudgeapprove:')||k.startsWith('casejudgedeny:'))throw Error('Pedidos e decisões judiciais são realizados diretamente no RP. Este botão foi desativado.');
if(k.startsWith('caseback:')){
 if(!investigator(i)&&!adm(i))throw Error('Exclusivo PC/PF e administração.');const x=ensure(db.read()).casos[k.slice('caseback:'.length)];if(!activeCase(x))throw Error('Caso não encontrado ou excluído.');return casePanel(i,x,false);
}
if(k==='bvgdelist')return bvgDelistList(i);
if(k.startsWith('bvgdelistpreview:'))return bvgDelistPreview(i,k.slice('bvgdelistpreview:'.length));
if(k.startsWith('bvgdelistform:')){
 if(!adm(i))throw Error('Somente a administração.');
 const cid=k.slice('bvgdelistform:'.length),e=ensure(db.read()),c=e.empresas[cid],a=c?.ticker?e.ativos[c.ticker]:null;
 if(!activeCompany(c)||!a)throw Error('A empresa não está mais listada.');
 const issues=bvgDelistingCheck(e,c,a);if(issues.length)throw Error('Retirada bloqueada: '+issues.join(' '));
 return i.showModal(M('bvgdelistfinal:'+cid,'Retirar empresa da BVG',[["confirmacao","Digite RETIRAR para confirmar"],["motivo","Justificativa (obrigatória)"]]));
}
if(k==='excluirempresa')return companyDeletionList(i);
if(k.startsWith('companydelpreview:'))return deletionPreview(i,'empresa',k.slice('companydelpreview:'.length));
if(k.startsWith('casedelpreview:'))return deletionPreview(i,'caso',k.slice('casedelpreview:'.length));
if(k.startsWith('companydelform:')||k.startsWith('casedelform:')){
 if(!adm(i))throw Error('Somente a administração pode excluir registros.');
 const company=k.startsWith('companydelform:'),target=k.slice(company?'companydelform:'.length:'casedelform:'.length),e=ensure(db.read()),obj=company?e.empresas[target]:e.casos[target];
 const problems=company?companyDeletionCheck(e,obj):caseDeletionCheck(e,obj);
 if(!company&&problems.length)throw Error('Exclusão indisponível: '+problems.join(' '));
 if(company&&!activeCompany(obj))throw Error('Empresa inexistente ou já excluída.');
 return i.showModal(M((company?'companydeletefinal:':'casedeletefinal:')+target,company?'Excluir empresa':'Excluir investigação',[["confirmacao","Digite EXCLUIR para confirmar"],["motivo","Justificativa (obrigatória)"]]));
}
if(k==='fiscalempresas'){if(!adm(i))throw Error('Somente administração.');return companyListPanel(i,true);}
if(k==='judicialprocessos')return judicialWarrantsPanel(i);
if(k==='lavarstatus')return factionPanel(i);
if(k==='multas'){
 const d=db.read(),a=ensure(d).contas[i.user.id];if(!a)throw Error('Abra sua conta antes de consultar multas.');
 const rows=Object.values(d.policial?.registros||{}).filter(x=>x.tipo==='multa'&&String(x.uid)===String(i.user.id)).sort((a,b)=>(b.criado_em||0)-(a.criado_em||0));
 const pending=rows.filter(x=>x.situacao==='ativo');
 const card=E('🚔 Banrisul RP | Central de Multas',`📋 **Consulte suas infrações e pague sem digitar códigos!**\n\n🔴 **Multas pendentes:** ${pending.length}\n💵 **Total a pagar:** ${money(pending.reduce((sum,x)=>sum+(x.valor_centavos||0),0))}\n\n${rows.length?rows.slice(0,9).map(x=>`**${x.id}** • ${x.situacao==='ativo'?'🔴 Pendente':'✅ '+x.situacao} • ${money(x.valor_centavos||0)}\n${cleanText(x.descricao,100)}`).join('\n\n'):'✅ Nenhuma multa registrada.'}\n\n💡 **Como pagar:** selecione a multa na lista abaixo e confirme. O código serve apenas como identificação do registro.`,0xc08a36);
 const components=[];
 if(pending.length&&!locked(a)){
   const opts=pending.slice(0,25).map(x=>({label:`${x.id} • ${money(x.valor_centavos||0)}`.slice(0,100),description:cleanText(x.descricao,95)||'Multa policial',value:x.id}));
   components.push(new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:choosefine').setPlaceholder('Selecione qual multa deseja pagar').addOptions(opts)));
 }
 components.push(R(B('atualizar','Voltar ao banco',ButtonStyle.Secondary)));
 if(pending.length>25)card.addFields({name:'ℹ️ Mais multas',value:'Exibindo as 25 primeiras pendentes. As demais permanecem no seu histórico.'});
 if(locked(a))card.addFields({name:'⛔ Conta bloqueada',value:'Você pode consultar as multas, mas não pagá-las até o desbloqueio judicial.'});
 return reply(i,card,components);
}
if(k==='pagarmulta')return button(Object.assign(Object.create(i),{customId:'eco:multas'}));
if(k==='empix')return i.showModal(M('empixform','PIX da empresa',[['empresa','ID da empresa'],['chave','Chave PIX destino'],['valor','Valor (R$)']]));
if(k==='divpedido')return i.showModal(M('divpedidoform','Solicitar dividendos',[['empresa','ID da empresa'],['total','Valor total a distribuir (R$)'],['horario','Horário Brasília (HH:MM)']]));
if(k==='painelpublico'){if(!adm(i))return u.reply(i,'⛔ Somente administradores.');const ch=await u.channel(i.client,C.registro),old=ensure(db.read()).registroMsg;let msg;const opts={embeds:[publicBankCard()],components:[R(B('registrar','Abrir minha conta',ButtonStyle.Success),B('bankinfo','Como funciona',ButtonStyle.Secondary))],allowedMentions:{parse:[]}};if(old){try{msg=await ch.messages.fetch(old);await ecoEdit(msg,opts);}catch{msg=null;}}if(!msg)msg=await ecoSend(ch,opts);db.update(d=>{ensure(d).registroMsg=msg.id;});await audit(i.client,'painel público',`Staff ${p38Mention(i.user.id)} atualizou cadastro bancário no canal <#${ch.id}>`);return u.reply(i,`✅ Painel bancário completo publicado ou atualizado em <#${ch.id}>!\n**Mensagem:** ${msg.url||msg.id}`);}
if(k==='suspenderativo'){if(!adm(i))return u.reply(i,'Sem permissão.');return i.showModal(M('suspenderform','Controle de ativo BVG',[['ticker','Ticker do ativo'],['estado','SUSPENDER ou REABRIR'],['motivo','Motivo obrigatório']]));}
if(k==='configempresas'){if(!adm(i))return u.reply(i,'Sem permissão.');return i.showModal(M('configempresasform','Canal de registro empresarial',[['canal','ID do canal de empresas do Discord']]));}
if(k==='empresaslista')return listCompanies(i);
if(k==='auditoriaresumo'){if(!adm(i))throw Error('Sem permissão.');return reply(i,E('Auditoria financeira','O resumo foi retirado do painel. Consulte os registros no canal de auditoria financeira.'),[R(B('staffrefresh','Voltar ao painel',ButtonStyle.Secondary))]);}
if(k==='debitolimpo')return staffAccountsSelect(i); // botão antigo
if(k==='encerrarconta')return staffAccountsSelect(i,0,true);
if(k==='addlimpo')return chooseUser(i,'addlimpo');
if(k==='empresaadd')return chooseUser(i,'empresaadd');
if(k==='listar')return chooseCompany(i);
if(k==='assalto')return chooseCrimeMembers(i);
if(k==='staffdiv'){if(!adm(i))return u.reply(i,'Sem permissão.');const p=Object.values(ensure(db.read()).pendencias).filter(x=>x.tipo==='dividendo'&&x.status==='pendente');return reply(i,E('Dividendos aguardando aprovação',p.length?p.slice(0,15).map(x=>`\`${x.id}\` • ${x.empresa} • ${money(x.valor)} • ${x.horario}`).join('\n'):'Nenhuma solicitação.'),p.length?[R(B('aprovardiv','Aprovar por ID'),B('negardiv','Rejeitar por ID',ButtonStyle.Danger))]:[]);}
if(k==='aprovardiv'||k==='negardiv'){if(!adm(i))return u.reply(i,'Sem permissão.');return i.showModal(M('decidirdiv:'+k,'Decisão sobre dividendos',[['codigo','ID da solicitação']]));}
if(k==='investigacoes')return financeAlertsPanel(i);
if(k==='assumircaso'){if(!investigator(i))return u.reply(i,'Apenas PC/PF podem assumir investigações.');return i.showModal(M('assumircasoform','Assumir investigação',[['codigo','Código INV da investigação']]));}

if(k.startsWith('configurecompany:')){
 if(!adm(i))throw Error('Somente administração.');
 const cid=k.slice('configurecompany:'.length);economyCompanyFor(i,cid,true);
 return i.showModal(M('configurecompanyform:'+cid,'Configuração empresarial RP',[["atividade","Atividade: BAIXA, MEDIA ou ALTA"],["estado","Estado: ATIVA ou SUSPENSA"],["motivo","Justificativa da alteração"]]));
}

if(k.startsWith('casewarrant:')){
 if(!magistrate(i))throw Error('Somente o cargo de juiz pode registrar mandados bancários.');
 const cid=k.slice('casewarrant:'.length),x=ensure(db.read()).casos[cid];
 if(!activeCase(x)||!x.empresa)throw Error('Caso ou empresa indisponível.');
 if(validBankWarrant(x))throw Error('Este caso já possui mandado vigente. Revogue-o antes de registrar outro.');
 return i.showModal(M('casewarrantform:'+cid,'Mandado já autorizado no RP',[["numero","Número do mandado judicial"],["dias","Validade em dias (1 a 30)"],["motivo","Fundamentação da autorização"]]));
}
if(k.startsWith('caserevokewarrant:')){
 if(!magistrate(i))throw Error('Somente o cargo de juiz pode revogar mandados bancários.');
 const cid=k.slice('caserevokewarrant:'.length),x=ensure(db.read()).casos[cid];
 if(!activeCase(x)||!validBankWarrant(x))throw Error('Este caso não possui mandado vigente.');
 return i.showModal(M('caserevokewarrantform:'+cid,'Revogar mandado bancário',[["motivo","Motivo da revogação"]]));
}
if(k.startsWith('caseclaim:')){
 if(!investigator(i))throw Error('Somente PC/PF pode assumir uma investigação.');
 const cid=k.slice('caseclaim:'.length);
 const x=db.update(d=>{const c=ensure(d).casos[cid];if(!activeCase(c))throw Error('Caso inexistente ou excluído.');if(c.responsavel&&c.responsavel!==i.user.id)throw Error('O caso já possui investigador responsável.');c.responsavel=i.user.id;c.status='em investigação';return c;});
 await audit(i.client,'investigação assumida',`${cid} • policial ${p38Mention(i.user.id)}`);
 return casePanel(i,x,false);
}
if(k.startsWith('caseevidence:')||k.startsWith('casereport:')){
 if(!investigator(i))throw Error('Apenas PC/PF podem alterar investigações.');
 const [action,code]=k.split(':');const c=ensure(db.read()).casos[code];if(!activeCase(c))throw Error('Caso inexistente ou excluído.');
 if(c.responsavel!==i.user.id)throw Error('Assuma a investigação para registrar informações.');
 if(action==='caseevidence')return i.showModal(M('caseevidenceform:'+code,'Prova da investigação',[['url','Link da evidência (https)'],['tipo','Tipo: print, vídeo ou log']]));
 return i.showModal(M('casereportform:'+code,'Relatório policial',[['motivo','Resumo da investigação e provas']]));
}
if(k.startsWith('caserelease:')){
 if(!judge(i))throw Error('Somente autoridades judiciais RP.');
 const cid=k.slice('caserelease:'.length),x=ensure(db.read()).casos[cid];
 if(!x||x.pedido?.tipo!=='EMPRESA'||x.pedido.status!=='aprovado'||!ensure(db.read()).empresas[x.empresa]?.judicialBlock?.active)throw Error('Não há interdição empresarial ativa neste caso.');
 return i.showModal(M('casereleaseform:'+cid,'Liberação judicial da empresa RP',[["motivo","Fundamentação da liberação RP"]]));
}
if(k.startsWith('assaltook:')||k.startsWith('assaltono:')||k.startsWith('limpook:')||k.startsWith('limpono:')||k.startsWith('debitook:')||k.startsWith('debitono:')||k.startsWith('encerrarok:')||k.startsWith('encerrarno:')){
 if(!adm(i))return u.reply(i,'⛔ Somente administradores.');
 const key=k.split(':')[1],cancel=k.startsWith('assaltono:')||k.startsWith('limpono:')||k.startsWith('debitono:')||k.startsWith('encerrarno:');
 const result=db.update(d=>{const e=ensure(d),p=e.pendencias[key];if(!p||p.status!=='pendente'||p.uid!==i.user.id||Date.now()-p.criado>300000)throw Error('Solicitação expirada, já concluída ou não autorizada.');
 if(cancel){p.status='cancelado';return {cancelled:true,p};}
 if(p.tipo==='assalto_recompensa'){
  const q=Math.floor(p.total/p.users.length),rem=p.total%p.users.length;
  for(const uid of p.users)if(!e.contas[uid])throw Error(`Conta de ${uid} indisponível. Nenhum pagamento realizado.`);
  p.users.forEach((uid,j)=>{const amount=q+(j<rem?1:0);const a=e.contas[uid];a.sujo=(a.sujo||0)+amount;delete a.carteiraFaccaoRemovidaEm;delete a.carteiraFaccaoRemovidaPor;ledger(e,'assalto',uid,amount,{codigo:p.id,crime:p.crime,admin:p.uid});});
  p.status='concluido';p.finalizadoEm=Date.now();return {p,amount:q,participants:p.users};
 }
 if(p.tipo==='credito_staff'){
  const a=e.contas[p.dest];if(!a)throw Error('Conta destino indisponível.');if(!Number.isSafeInteger(a.saldo+p.valor))throw Error('Saldo ultrapassaria o limite de segurança.');a.saldo+=p.valor;const tx=ledger(e,'credito_staff',p.dest,p.valor,{admin:p.uid,motivo:p.motivo});
  p.status='concluido';p.finalizadoEm=Date.now();return {p,tx,participants:[p.dest]};
 }
 if(p.tipo==='debito_staff'){
  const a=e.contas[p.dest];if(!a)throw Error('Conta não existe.');mustUnlocked(a);
  if(saldo(a)<p.valor)throw Error('Saldo disponível insuficiente para o débito. Valores bloqueados e reservados não podem ser retirados.');
  a.saldo-=p.valor;const tx=ledger(e,'debito_staff',p.dest,-p.valor,{admin:p.uid,motivo:p.motivo});
  p.status='concluido';p.finalizadoEm=Date.now();return {p,tx};
 }
 if(p.tipo==='encerramento_conta')return forceCloseAccount(e,p);

 throw Error('Tipo de solicitação inválido.');
 });
 if(result.cancelled)return u.reply(i,'✅ Operação cancelada. Nenhum saldo foi alterado.');
 if(result.p.tipo==='debito_staff'){
  await u.reply(i,`✅ Débito administrativo confirmado: **${money(result.p.valor)}** retirados da conta de ${p38Mention(result.p.dest)}. Recibo \`${result.tx.id}\`.`);
  await audit(i.client,'débito administrativo',`Staff ${p38Mention(i.user.id)} retirou ${money(result.p.valor)} de ${p38Mention(result.p.dest)}. Motivo: ${result.p.motivo}. Recibo: ${result.tx.id}`);
  await notify(i.client,result.p.dest,`💸 Débito administrativo de **${money(result.p.valor)}** realizado na sua conta RP.\n**Motivo:** ${result.p.motivo}\n**Recibo:** ${result.tx.id}`);
  return true;
 }
 if(result.p.tipo==='encerramento_conta'){
  const valores=`Saldo Banrisul descartado: **${money(result.saldoRemovido)}**\nSaldo de facção descartado: **${money(result.sujoRemovido)}**\nPendências canceladas: **${result.summary.pendencias}** • Ordens: **${result.summary.ordens}** • Operações: **${result.summary.operacoes}**\nAções devolvidas à BVG: **${result.summary.acoes}** • Autorizações bancárias revogadas: **${result.summary.mandados}**\nAplicações descartadas (principal): **${money(result.summary.aplicacoesRemovidas||0)}** • Tipos de cripto descartados: **${result.summary.criptoRemovida?.length||0}**`;
  await u.reply(i,`✅ Conta de ${p38Mention(result.p.dest)} encerrada com sucesso.\n${valores}\nRecibo: \`${result.tx.id}\`. O RG e os históricos de auditoria foram preservados.`);
  await audit(i.client,'encerramento de conta',`Staff ${p38Mention(i.user.id)} encerrou a conta de ${p38Mention(result.p.dest)}.\n${valores}\nMotivo: ${result.p.motivo} • Recibo: ${result.tx.id}`);
  await notify(i.client,result.p.dest,`🗑️ Sua conta bancária do RP foi encerrada pela administração.\n${valores}\n**Motivo:** ${result.p.motivo}\n**Recibo:** ${result.tx.id}\nO registro de RG não foi apagado.`);
  return true;
 }
 if(result.p.tipo==='credito_staff'){
  await u.reply(i,`✅ Crédito confirmado: **${money(result.p.valor)}** para ${p38Mention(result.p.dest)}. Recibo \`${result.tx.id}\`.`);
  await audit(i.client,'dinheiro limpo administrativo',`Staff ${p38Mention(i.user.id)} → ${p38Mention(result.p.dest)}: ${money(result.p.valor)}; motivo: ${result.p.motivo}`);
  await notify(i.client,result.p.dest,`💵 Você recebeu um crédito administrativo RP de **${money(result.p.valor)}**.\n**Motivo:** ${result.p.motivo}\n**Recibo:** ${result.tx.id}`);
  return true;
 }
 await u.reply(i,`✅ Recompensa RP concluída! ${result.participants.length} participante(s) receberam dinheiro sujo. Total: ${money(result.p.total)}.`);
 await audit(i.client,'recompensa RP',`Staff ${p38Mention(i.user.id)} • ${result.p.crime} • ${result.participants.map(uid=>`${p38Mention(uid)}`).join(', ')} • Total ${money(result.p.total)} • ${result.p.id}`);
 for(const uid of result.participants)await notify(i.client,uid,`💰 Você recebeu sua participação em **${result.p.crime}** como dinheiro sujo do RP. Confira em \`/faccao consultar\`.`);
 return true;
}

if(k.startsWith('tradeok:')||k.startsWith('tradeno:')){
 const key=k.slice(8),cancel=k.startsWith('tradeno:');
 const res=db.update(d=>{const e=ensure(d),p=e.pendencias[key];if(!p||p.tipo!=='trade_simples'||p.uid!==i.user.id||p.status!=='pendente'||Date.now()-p.criado>300000)throw Error('Confirmação expirada ou já utilizada. Abra a Bolsa novamente.');
  if(cancel){p.status='cancelado';return {cancel:true};}
  const out=instantTrade(d,e,{uid:p.uid,ticker:p.ticker,lado:p.side==='buy'?'compra':'venda',qty:p.qty,preco:p.preco});p.status='concluido';p.finalizado=Date.now();return {p,out};});
 if(res.cancel)return u.reply(i,'✅ Operação cancelada, sem alterações em sua carteira.');
 const {out,p}=res;
 await u.reply(i,`**${p.side==='buy'?'Compra':'Venda'} realizada na BVG**\n**Ativo:** ${p.ticker}\n**Quantidade negociada:** ${out.executadas} de ${p.qty} ações\n**Valor ${p.side==='buy'?'pago':'recebido'}:** ${money(out.valorEfetivo)}\n${out.restantes?`**Não negociadas:** ${out.restantes} ações por indisponibilidade no mercado.\n`:''}${p.side==='sell'?`**Lucro ou prejuízo desta venda:** ${out.lucroRealizado===null?'Custo histórico não disponível':resultText(out.lucroRealizado)}\n`:''}**Recibo:** \`${out.id}\``);
 await audit(i.client,'negociação BVG',`${p38Mention(i.user.id)} ${p.side==='buy'?'comprou':'vendeu'} ${out.executadas} de ${p.qty} ações ${p.ticker}. Ordem ${out.id}.`);
 return true;
}
if(k.startsWith('fineconfirm:')){
 const code=k.slice('fineconfirm:'.length);
 const x=db.update(d=>{const e=ensure(d),r=d.policial.registros[code],a=e.contas[i.user.id];if(!r||r.tipo!=='multa'||r.uid!==i.user.id||r.situacao!=='ativo')throw Error('Multa não está mais pendente.');if(!a)throw Error('Conta bancária não encontrada.');mustUnlocked(a);if(!Number.isSafeInteger(r.valor_centavos)||r.valor_centavos<=0)throw Error('Multa sem valor válido.');if(saldo(a)<r.valor_centavos)throw Error('Saldo insuficiente para quitar esta multa.');a.saldo-=r.valor_centavos;r.situacao='encerrado';r.pago_em=Date.now();return ledger(e,'multa',i.user.id,-r.valor_centavos,{codigo:code});});
 await u.reply(i,`✅ **Multa paga com sucesso!**\nRegistro: \`${code}\`\nRecibo bancário: \`${x.id}\`\nConsulte o histórico em \`/banco consultar\`.`);
 await audit(i.client,'multa quitada',`${p38Mention(i.user.id)} pagou a multa ${code}. Recibo ${x.id}.`);
 return true;
}
if(k.startsWith('pixok:')){
 const key=k.slice(6);const result=db.update(d=>{
  const e=ensure(d),p=e.pendencias[key];if(!p||p.tipo!=='pix'||p.uid!==i.user.id||p.status!=='pendente'||Date.now()-p.criado>300000||!Number.isSafeInteger(p.valor)||p.valor<=0)throw Error('PIX inexistente, expirado ou já processado.');
  const src=e.contas[p.uid],business=p.destTipo==='empresa',dst=business?e.empresas[p.dest]:e.contas[p.dest];
  if(!src||!dst||(p.contaOrigem&&p.contaOrigem!==src.numero)||(p.contaDestino&&p.contaDestino!==(business?dst.pix:dst.numero)))throw Error('Conta indisponível ou substituída. Inicie uma nova transferência.');
  if(business)pixCompanyCheck39(dst,p.uid);else if(p38Owner(p.uid)===p38Owner(p.dest))throw Error('Transferências entre os próprios personagens não são permitidas.');
  mustUnlocked(src);mustUnlocked(dst);if(saldo(src)<p.valor)throw Error('Saldo insuficiente.');if(!Number.isSafeInteger(dst.saldo+p.valor))throw Error('Saldo de destino excede o limite permitido.');
  src.saldo-=p.valor;dst.saldo+=p.valor;p.status='concluido';
  const t=ledger(e,'pix',p.uid,-p.valor,{para:p.dest,ref:p.id,...(business?{destinoEmpresa:p.dest}:{})});
  ledger(e,business?'pix_empresa_recebido':'pix_recebido',business?dst.owner:p.dest,p.valor,{de:p.uid,ref:p.id,...(business?{empresa:dst.id,creditoCaixaV39:true}:{})});
  let alert=null;if(p.valor>=PIX_ALERT_THRESHOLD){alert={id:id('ALR'),uid:p.uid,empresa:business?dst.id:null,valor:p.valor,evento:'Transferência PIX de valor atípico',em:Date.now(),origem:'monitoramento_pix',transacao:t.id};e.alertasFinanceiros[alert.id]=alert;}
  return {p,t,novo:dst.saldo,alert,business,recipient:business?dst.owner:p.dest,nome:dst.nome};
 });
 await Promise.allSettled([audit(i.client,'PIX',`${result.t.id} • ${p38Mention(result.p.uid)} → ${result.business?result.nome+' ('+result.p.dest+')':p38Mention(result.p.dest)} • ${money(result.p.valor)}`),notify(i.client,result.recipient,`💸 PIX ${result.business?'empresarial ':''}recebido!\n**Remetente:** ${p38Mention(result.p.uid)}\n**Valor:** ${money(result.p.valor)}\n**Código:** ${result.t.id}\n${result.business?'**Empresa:** '+cleanText(result.nome,90):'**Novo saldo:** '+money(result.novo)}`)]);
 if(result.alert)await confidentialAlert(i.client,result.alert);return u.reply(i,`✅ PIX concluído! Código \`${result.t.id}\`. Transferido ${money(result.p.valor)}${result.business?' para '+cleanText(result.nome,90):''}.`);
}
if(k.startsWith('pixno:')){db.update(d=>{const p=ensure(d).pendencias[k.slice(6)];if(p&&p.uid===i.user.id&&p.status==='pendente')p.status='cancelado';});return u.reply(i,'Transferência cancelada.');}
return u.reply(i,'Botão financeiro não reconhecido.');}
async function modalHandler(i){if(!i.customId.startsWith('eco:'))return false;const k=i.customId.slice(4);economyGate41(i,k);if(k.startsWith('casino_'))return casinoModal(i,k);if(k.startsWith('v35_'))return v35Modal(i,k);let message='', log=null, dm=null, companyToPublish=null, policeAlert=null;
if(k==='assumircasoform'||/^(?:case|casedeletefinal:)/.test(k))throw Error('Os casos policiais internos não são mais usados. Investigue no RP; o juiz registra apenas o mandado bancário.');

if(k.startsWith('factionwallet_remove:')){
 if(!adm(i))throw Error('Remoção de carteira exclusiva da staff bancária.');
 if(V(i,'confirmacao').toUpperCase()!=='REMOVER')throw Error('Digite REMOVER para confirmar.');
 const motivo=cleanText(V(i,'motivo'),250);
 if(motivo.length<8)throw Error('A justificativa precisa ter ao menos 8 caracteres.');
 const uid=k.slice('factionwallet_remove:'.length);
 if(!/^\d{15,22}$/.test(uid))throw Error('Titular inválido.');
 const result=db.update(d=>{
  const e=ensure(d),a=e.contas[uid];
  if(!a||!a.numero)throw Error('Conta Banrisul não encontrada.');
  if(a.carteiraFaccaoRemovidaEm)throw Error('Carteira de facção já removida.');
  if(activeWash(e,uid))throw Error('Existe uma operação de facção em andamento. Não é possível remover a carteira agora.');
  if(Object.values(e.pendencias).some(p=>p?.tipo==='assalto_recompensa'&&p.status==='pendente'&&p.users?.includes(uid)))throw Error('Existe uma recompensa RP pendente. Confirme ou cancele antes da remoção.');
  const old=a.sujo||0;
  if(!Number.isSafeInteger(old)||old<0)throw Error('Saldo de facção inconsistente. Nada foi alterado.');
  a.sujo=0;
  a.carteiraFaccaoRemovidaEm=Date.now();a.carteiraFaccaoRemovidaPor=i.user.id;
  const tx=ledger(e,'remocao_carteira_faccao',uid,-old,{admin:i.user.id,motivo,saldoBanrisulPreservado:a.saldo||0});
  e.remocoesCarteirasFaccao??=[];
  e.remocoesCarteirasFaccao.push({uid,admin:i.user.id,motivo,em:a.carteiraFaccaoRemovidaEm,valor:old,recibo:tx.id});
  return {old,saldo:a.saldo||0,tx};
 });
 await u.reply(i,`Carteira de facção de ${p38Mention(uid)} removida. Valor retirado: **${money(result.old)}**. Saldo Banrisul preservado: **${money(result.saldo)}**. Recibo: \`${result.tx.id}\`. A operação foi registrada em auditoria.`);
 await audit(i.client,'carteira de facção removida',`Staff ${p38Mention(i.user.id)} removeu a carteira de facção de ${p38Mention(uid)}. Retirados ${money(result.old)} • Banrisul preservado ${money(result.saldo)} • Recibo ${result.tx.id} • Justificativa: ${motivo}`);
 await notify(i.client,uid,`Sua carteira de facção no Gramado Brasil Roleplay foi removida pela administração. O saldo Banrisul continua preservado. Uma nova recompensa RP poderá reativar a carteira.`);
 return true;
}
if(k.startsWith('bvgdelistfinal:')){
 if(!adm(i))throw Error('Retirada restrita à administração.');
 if(V(i,'confirmacao').toUpperCase()!=='RETIRAR')throw Error('Para confirmar, digite RETIRAR.');
 const motivo=cleanText(V(i,'motivo'),300);if(motivo.length<8)throw Error('Justificativa deve ter no mínimo 8 caracteres.');
 const cid=k.slice('bvgdelistfinal:'.length);
 const result=db.update(d=>{
  const e=ensure(d),c=e.empresas[cid],a=c?.ticker?e.ativos[c.ticker]:null;
  const issues=bvgDelistingCheck(e,c,a);if(issues.length)throw Error('Retirada bloqueada: '+issues.join(' '));
  const now=Date.now(),ticker=a.ticker,record={id:id('RET'),tipo:'retirada_bvg',alvo:cid,ticker,por:i.user.id,motivo,em:now};
  // Manter todas as participações históricas e lançamentos, sem movimentar dinheiro.
  e.ativosEncerrados[ticker]={...a,encerradoEm:now,encerradoPor:i.user.id,encerramentoMotivo:motivo,empresa:cid};
  delete e.ativos[ticker];c.ultimoTickerBvg=ticker;c.ticker=null;c.retiradoBvgEm=now;c.retiradoBvgPor=i.user.id;
  e.exclusoesAdministrativas.push(record);
  return {record,ticker,nome:c.nome,companyId:c.id};
 });
 await u.reply(i,{content:`Ativo **${result.ticker}** retirado da BVG. A empresa **${cleanText(result.nome,70)}** continua cadastrada; negociações e histórico foram preservados. Protocolo: \`${result.record.id}\`.`,allowedMentions:{parse:[]}});
 await audit(i.client,'retirada de ativo da BVG',`Empresa ${cid} • Ativo ${result.ticker} • Administração ${p38Mention(i.user.id)} • Motivo: ${motivo} • Protocolo ${result.record.id}`);
 await publishQuotes(i.client);
 const company=ensure(db.read()).empresas[result.companyId];if(company)await publishCompany(i.client,company);
 return true;
}
if(k.startsWith('companydeletefinal:')||k.startsWith('casedeletefinal:')){
 if(!adm(i))throw Error('Exclusão restrita aos administradores.');
 if(V(i,'confirmacao').toUpperCase()!=='EXCLUIR')throw Error('Para confirmar, digite EXCLUIR exatamente.');
 const reason=cleanText(V(i,'motivo'),300);if(reason.length<8)throw Error('Justificativa deve ter ao menos 8 caracteres.');
 const company=k.startsWith('companydeletefinal:'),target=k.slice(company?'companydeletefinal:'.length:'casedeletefinal:'.length);
 const result=db.update(d=>{
  const e=ensure(d),obj=company?e.empresas[target]:e.casos[target];
  if(!obj||obj.excluidoEm)throw Error('Empresa ou registro inexistente ou já excluído.');
  if(!company){const issues=caseDeletionCheck(e,obj);if(issues.length)throw Error('Exclusão bloqueada: '+issues.join(' '));}
  const now=Date.now();
  const summary=company?deleteCompanyCascade(e,obj,i.user.id,reason,now):null;
  if(!company){obj.excluidoEm=now;obj.excluidoPor=i.user.id;obj.exclusaoMotivo=reason;}
  const record={id:id('EXC'),tipo:company?'empresa':'investigacao',alvo:target,por:i.user.id,motivo:reason,em:now,resultado:summary};
  e.exclusoesAdministrativas.push(record);
  return {record,summary,ticker:company?obj.ticker:null,nome:company?obj.nome:obj.id,owner:company?obj.owner:null,registryId:company?obj.registryMessageId:null,registryChannel:company?obj.registryChannelId:null};
 });
 const s=result.summary;
 await u.reply(i,{content:company?`Empresa **${cleanText(result.nome,75)}** excluída dos painéis ativos e da BVG. **${s.casos} caso(s)**, **${s.alertas} alerta(s)**, **${s.fiscalizacoes} fiscalização(ões)** e **${s.mandados} autorização(ões) bancária(s)** vinculados removidos. **${s.ordens} ordem(ns)**, **${s.dividendos} dividendo(s)** e **${s.negociacoes} negociação(ões)** cancelados. **${s.acionistas} acionista(s)** resgatado(s) pela última cotação BVG: **${money(s.indenizado)}** em moeda RP. Recibos bancários preservados. Protocolo: \`${result.record.id}\`.`:`Registro **${cleanText(result.nome,75)}** excluído dos painéis ativos. Protocolo: \`${result.record.id}\`.`,allowedMentions:{parse:[]}});
 await audit(i.client,company?'exclusão completa de empresa':'exclusão de investigação',`Protocolo ${result.record.id} • ${target} • Administração ${p38Mention(i.user.id)} • Motivo: ${reason}${s?' • Resumo: '+JSON.stringify(s):''}`);
 if(company){
  if(result.registryId&&result.registryChannel){
   try{const ch=await u.channel(i.client,result.registryChannel);const msg=await ch.messages.fetch(result.registryId);await msg.delete();}
   catch(err){await audit(i.client,'aviso de publicação empresarial',`Cadastro ${target} encerrado, mas mensagem pública anterior não pôde ser removida: ${cleanText(err.message,160)}`);}
  }
  if(result.ticker)await publishQuotes(i.client);
 }
 return true;
}
if(k.startsWith('jud_new_form:')){
 if(!magistrate(i))throw Error('Somente juízes podem registrar mandados.');
 const match=/^jud_new_form:(pessoa|empresa):([A-Za-z0-9-]+)$/.exec(k);
 if(!match)throw Error('Alvo inválido.');
 const tipo=match[1],alvo=match[2],numero=V(i,'numero').trim(),periodo=parseBankPeriod(V(i,'periodo'));
 const horas=Number(V(i,'validade').replace(',','.'));
 const corporacao=V(i,'corporacao').trim().toUpperCase(),motivo=cleanText(V(i,'motivo'),300);
 if(!/^[\p{L}\p{N} .\/_-]{3,90}$/u.test(numero))throw Error('Número de mandado inválido. Informe 3 a 90 caracteres.');
 if(!Number.isSafeInteger(horas)||horas<1||horas>720)throw Error('Validade de acesso deve ser entre 1 e 720 horas. Exemplo: 48.');
 if(!['PC','PF','AMBAS'].includes(corporacao))throw Error('Corporação deve ser PC, PF ou AMBAS.');
 if(motivo.length<10)throw Error('Informe a fundamentação da decisão já concedida no RP (mínimo 10 caracteres).');
 const auth=db.update(d=>{
  const e=ensure(d);
  if(tipo==='pessoa'&&!e.contas[alvo])throw Error('O cidadão não possui conta bancária.');
  if(tipo==='empresa'&&!activeCompany(e.empresas[alvo]))throw Error('A empresa não está cadastrada ou foi encerrada.');
  if(Object.values(e.autorizacoesBancarias).some(a=>a.numero.toUpperCase()===numero.toUpperCase()))throw Error('Já existe mandado com este número registrado.');
  const now=Date.now(),x={id:id('AUT'),numero,juiz:i.user.id,tipo,alvo,corporacao,inicioPeriodo:periodo.inicio,fimPeriodo:periodo.fim,periodoTexto:periodo.descricao,em:now,ate:now+horas*3600000,ativo:true,motivo};
  e.autorizacoesBancarias[x.id]=x;
  return x;
 });
 await u.reply(i,{content:`Mandado **${cleanText(auth.numero,90)}** registrado para ${tipo==='empresa'?'empresa':'conta pessoal'} **${tipo==='empresa'?cleanText(ensure(db.read()).empresas[alvo]?.nome,70):`${p38Mention(alvo)}`}**.\nPeríodo autorizado: **${auth.periodoTexto}**.\nCorporação: **${auth.corporacao}**.\nAcesso até: **${fmtDate(auth.ate)}**.\nA solicitação e a decisão judicial ocorreram no RP; este registro apenas controla o acesso aos extratos.`,allowedMentions:{parse:[]}});
 await audit(i.client,'mandado bancário registrado',`Juiz ${p38Mention(i.user.id)} • mandado ${numero} • ${tipo} ${alvo} • ${auth.corporacao} • período ${auth.periodoTexto} • até ${fmtDate(auth.ate)} • fundamento: ${motivo}`);
 return true;
}
if(k.startsWith('jud_revoke_form:')){
 if(!magistrate(i))throw Error('Somente juízes podem revogar mandados.');
 const authId=k.slice('jud_revoke_form:'.length),motivo=cleanText(V(i,'motivo'),300);
 if(motivo.length<10)throw Error('Descreva o motivo da revogação (mínimo 10 caracteres).');
 const x=db.update(d=>{
  const a=ensure(d).autorizacoesBancarias[authId];
  if(!validAuthorization(a))throw Error('Mandado não está vigente ou já foi revogado.');
  a.ativo=false;a.revogadoEm=Date.now();a.revogadoPor=i.user.id;a.motivoRevogacao=motivo;
  return {...a};
 });
 await u.reply(i,{content:`Mandado **${cleanText(x.numero,90)}** revogado. A consulta de extratos protegidos foi imediatamente bloqueada.`,allowedMentions:{parse:[]}});
 await audit(i.client,'mandado bancário revogado',`Juiz ${p38Mention(i.user.id)} • mandado ${x.numero} • ${x.tipo} ${x.alvo} • ${motivo}`);
 return true;
}
if(k==='pixform'||k.startsWith('pixform:')){
 const amount=cent(V(i,'valor')),selected=k!=='pixform',parts=k.split(':'),key=selected?null:V(i,'chave').toUpperCase();
 const p=db.update(d=>{
  const e=ensure(d),src=account(d,i.user.id);if(!src)throw Error('Você não possui conta.');
  let recipient,business=false;
  if(selected&&parts[1]==='empresa'){if(parts.length!==3)throw Error('Destinatário inválido.');recipient=e.empresas[parts[2]];business=true;}
  else if(selected){recipient=e.contas[parts[1]];if(parts.length!==3||!/^\d{15,22}$/.test(parts[1])||String(recipient?.numero)!==parts[2])throw Error('Conta indisponível ou encerrada.');}
  else {recipient=Object.values(e.contas).find(x=>String(x.pix||'').toUpperCase()===key);if(!recipient){recipient=Object.values(e.empresas).find(x=>activeCompany(x)&&String(x.pix||'').toUpperCase()===key);business=true;}}
  if(!recipient)throw Error('Destinatário inválido ou conta encerrada.');
  if(business)pixCompanyCheck39(recipient,i.user.id);else if(p38Owner(recipient.uid)===p38Owner(i.user.id))throw Error('Transferências entre os próprios personagens não são permitidas.');
  mustUnlocked(src);mustUnlocked(recipient);if(saldo(src)<amount)throw Error('Saldo insuficiente.');
  const x={id:id('PIX'),tipo:'pix',uid:i.user.id,dest:business?recipient.id:recipient.uid,destTipo:business?'empresa':'pessoa',contaOrigem:src.numero,contaDestino:business?recipient.pix:recipient.numero,valor:amount,status:'pendente',criado:Date.now()};e.pendencias[x.id]=x;
  return {p:x,nome:recipient.nome,numero:business?recipient.id:recipient.numero,after:saldo(src)-amount,business};
 });
 return reply(i,E('Confirme seu PIX RP',`**${p.business?'Empresa':'Destinatário'}:** ${cleanText(p.nome,90)}\n**${p.business?'Registro':'Conta'}:** \`${p.numero}\`\n**Valor:** ${money(amount)}\n**Saldo disponível depois:** ${money(p.after)}\nConfirma a transferência?`),[R(B('pixok:'+p.p.id,'Confirmar PIX',ButtonStyle.Success),B('pixno:'+p.p.id,'Cancelar',ButtonStyle.Danger))]);
}
if(k.startsWith('inspectionnewform:')){
 if(!adm(i))throw Error('Somente a administração.');
 const cid=k.slice('inspectionnewform:'.length),reason=cleanText(V(i,'motivo'),300),url=V(i,'url');
 if(reason.length<12)throw Error('Descreva o motivo da fiscalização com pelo menos 12 caracteres.');
 if(url&&!/^https:\/\/[^\s<>]{6,400}$/i.test(url))throw Error('A evidência deve ser um link HTTPS válido.');
 const ev=db.update(d=>{const e=ensure(d),co=e.empresas[cid];if(!activeCompany(co))throw Error('Empresa inexistente.');const x={id:id('FISC'),empresa:cid,tipo:'Fiscalização administrativa RP',natureza:'manual',status:'pendente',em:Date.now(),responsavel:i.user.id,nota:reason,evidencia:url||null,casoId:null};e.eventosRp[x.id]=x;return x;});
 message=`Fiscalização RP \`${ev.id}\` aberta em **${cid}**. Use **Fiscalizações → Concluir** após análise.`;
 log=['fiscalização empresarial iniciada',`${p38Mention(i.user.id)} abriu ${ev.id} na empresa ${cid}. Motivo: ${reason}`];
}
else if(k.startsWith('inspectionfinishform:')){
 if(!adm(i))throw Error('Somente a administração.');
 const eventId=k.slice('inspectionfinishform:'.length),result=V(i,'resultado').toUpperCase(),reason=cleanText(V(i,'motivo'),350),url=V(i,'url');
 if(!['REGULAR','IRREGULAR','ENCAMINHAR'].includes(result)||reason.length<12)throw Error('Escolha REGULAR, IRREGULAR ou ENCAMINHAR e descreva a decisão.');
 if(url&&!/^https:\/\/[^\s<>]{6,400}$/i.test(url))throw Error('A evidência deve ser um link HTTPS válido.');
 const out=db.update(d=>{const e=ensure(d),event=e.eventosRp[eventId];if(!event||event.status!=='pendente')throw Error('Fiscalização já concluída ou não encontrada.');const co=e.empresas[event.empresa];if(!activeCompany(co))throw Error('Empresa inexistente.');event.status=result==='ENCAMINHAR'?'encaminhada':'concluida';event.resultado=result;event.conclusao=reason;event.encerradoEm=Date.now();event.encerradoPor=i.user.id;if(url)event.evidenciaFinal=url;
 if(result==='IRREGULAR')co.riscoRp=Math.min(100,riskOfCompany(co)+8);
 if(result==='ENCAMINHAR'){
  const recent=Object.values(e.lavagens).filter(p=>p.empresa===co.id).sort((a,b)=>b.inicio-a.inicio)[0];
  const alert={id:id('ALR'),uid:co.owner,empresa:co.id,empresaNome:co.nome,valor:recent?.valor||0,evento:`Fiscalização encaminhada: ${event.id}`,origem:'fiscalizacao_manual',eventoId:event.id,em:Date.now()};
  e.alertasFinanceiros[alert.id]=alert;event.alertaId=alert.id;
  return {event,alert};
 }
 return {event,alert:null};});
 policeAlert=out.alert;
 message=`Fiscalização \`${eventId}\` concluída: **${result}**.${out.alert?` Comunicado reservado \`${out.alert.id}\` enviado à PC/PF.`:''}`;
 log=['fiscalização empresarial concluída',`${p38Mention(i.user.id)} concluiu ${eventId} (${result}). Justificativa: ${reason}${out.alert?' • Alerta '+out.alert.id:''}`];
}
else if(k==='suspenderform'){if(!adm(i))throw Error('Somente administração.');const ticker=V(i,'ticker').toUpperCase(),state=V(i,'estado').toUpperCase(),reason=V(i,'motivo');if(!['SUSPENDER','REABRIR'].includes(state)||reason.length<5)throw Error('Estado ou justificativa inválidos.');db.update(d=>{const a=ensure(d).ativos[ticker];if(!a)throw Error('Ativo não encontrado.');a.suspenso=state==='SUSPENDER';a.motivo=reason;a.responsavel=i.user.id;});message=`✅ Ativo ${ticker}: ${state.toLowerCase()}.`;log=['fiscalização BVG',`${ticker}: ${state}, por ${p38Mention(i.user.id)}, motivo: ${reason}`];}
else if(k==='empresaaddform'||k.startsWith('empresaaddform:')){if(!adm(i))throw Error('Somente a administração.');const name=V(i,'nome'),owner=k.startsWith('empresaaddform:')?k.split(':')[1]:V(i,'dono'),sector=V(i,'setor');let categoria='NORMAL';try{categoria=V(i,'categoria').trim().toUpperCase()||'NORMAL';}catch{}if(!['NORMAL','FANTASMA'].includes(categoria))throw Error('Categoria RP inválida: informe NORMAL ou FANTASMA.');if(!/^\d{15,22}$/.test(owner)||name.length<3)throw Error('Dono ou nome inválido.');const item=db.update(d=>{rg(d,owner);const e=ensure(d),x={id:id('EMP'),nome:name.slice(0,70),owner,setor:sector.slice(0,60),tipoRp:categoria.toLowerCase(),pix:id('EMPPIX'),membros:[],saldo:0,bloqueado:0,reservado:0,ticker:null,criado:Date.now()};e.empresas[x.id]=x;return x;});companyToPublish=item.id;message=`✅ Empresa **${item.nome}** registrada! ID: \`${item.id}\` • Proprietário: ${p38Mention(owner)} • PIX: \`${item.pix}\`.\n📣 Registro empresarial: ${ensure(db.read()).config.canalEmpresas?`será sincronizado em <#${ensure(db.read()).config.canalEmpresas}>`:'configure o canal pelo painel administrativo para publicar automaticamente'}.`;log=['cadastro empresa',`${item.id} ${name} • Proprietário ${p38Mention(owner)} • Staff ${p38Mention(i.user.id)}`];dm=[owner,`Sua empresa **${name}** foi cadastrada pela administração. ID: \`${item.id}\`.`];}
else if(k==='listarform'||k.startsWith('listarform:')){
 if(!adm(i))throw Error('Somente administradores podem listar empresas.');
 const companyInput=k.startsWith('listarform:')?k.split(':')[1]:V(i,'empresa'),ticker=V(i,'ticker').toUpperCase().replace(/\s+/g,''),price=cent(V(i,'preco'));
 const shares=Number(V(i,'acoes').replace(/\s/g,'').replace(/\./g,'')),fl=Number(V(i,'float').replace('%','').trim().replace(',','.'));
 if(!/^[A-Z][A-Z0-9]{2,7}$/.test(ticker))throw Error('Ticker inválido. Informe de 3 a 8 letras/números, começando com letra. Exemplo: GRAM3.');
 if(!Number.isSafeInteger(shares)||shares<2||shares>10000000)throw Error('Quantidade de ações inválida. Informe um inteiro de 2 a 10.000.000. Ex.: 10000.');
 if(!Number.isFinite(fl)||fl<=0||fl>75)throw Error('Percentual de ações inválido. Informe um número maior que zero e até 75. Ex.: 75.');
 const a=db.update(d=>{
  const e=ensure(d),c=findCompany(e,companyInput);
  if(c.tipoRp==='fantasma')throw Error('Empresas fantasmas não são listadas na BVG.');
  if(c.ticker)throw Error(`A empresa ${c.nome} já está listada na BVG como ${c.ticker}.`);
  if(e.ativos[ticker]||e.ativosEncerrados[ticker])throw Error(`Ticker ${ticker} já foi utilizado; escolha outro código para preservar o histórico.`);
  const offered=Math.floor(shares*fl/100);
  if(offered<1)throw Error('O percentual informado deve disponibilizar pelo menos uma ação. Aumente a quantidade ou o percentual.');
  const x={ticker,nome:c.nome,empresa:c.id,preco:price,precoInicial:price,total:shares,mercado:offered,sistema:offered,holders:{[c.owner]:shares-offered},custoInicial:{[c.owner]:{quantidade:shares-offered,valor:(shares-offered)*price}},reserva:0,suspenso:false,ultima:Date.now(),proximoDiv:null};
  e.ativos[ticker]=x;c.ticker=ticker;return {asset:x,companyId:c.id};
 });
 message=`✅ **${ticker} foi listado na BVG!**\n🏢 Empresa: ${a.asset.nome}\n💵 Preço inicial: ${money(price)}\n📈 Total: ${shares.toLocaleString('pt-BR')} ações\n📊 No mercado: ${a.asset.sistema.toLocaleString('pt-BR')} (${fl}%)\n🆔 Empresa: \`${a.companyId}\``;
 log=['listagem BVG',`${ticker}, empresa ${a.companyId}, ${shares} ações, ${fl}% por ${p38Mention(i.user.id)}`];companyToPublish=a.companyId;
}
else if(k==='assaltoform'||k.startsWith('assaltoform:')){
 if(!adm(i))throw Error('Somente a administração pode distribuir recompensas RP.');
 const selected=k.startsWith('assaltoform:')?ensure(db.read()).pendencias[k.split(':')[1]]:null;
 if(k.startsWith('assaltoform:')&&(!selected||selected.uid!==i.user.id||selected.tipo!=='selecionar_crime'||selected.status!=='preenchendo'||Date.now()-selected.criado>300000))throw Error('Seleção de participantes expirada. Escolha novamente.');
 const raw=selected?selected.users.join(',') :V(i,'participantes'),users=selected?selected.users:[...new Set((raw.match(/\d{15,22}/g)||[]))],total=cent(V(i,'total')),crime=cleanText(V(i,'crime'),80);
 if(!users.length||users.length>30||!crime||users.some(x=>!/^[0-9]{15,22}$/.test(x)))throw Error('Informe de 1 a 30 IDs Discord válidos e o tipo do crime RP.');
 const leftover=raw.replace(/<@!?\d{15,22}>|\d{15,22}|[,;\s]+/g,'');if(leftover)throw Error('IDs inválidos no campo de participantes. Separe os IDs por vírgula ou espaço.');
 const p=db.update(d=>{const e=ensure(d);if(selected&&e.pendencias[selected.id]?.status!=='preenchendo')throw Error('Seleção cancelada. Escolha novamente.');for(const uid of users)if(!e.contas[uid])throw Error(`Jogador ${uid} ainda não possui conta Banrisul RP.`);
 const key=id('RPG');const x={id:key,tipo:'assalto_recompensa',users,total,crime,uid:i.user.id,status:'pendente',criado:Date.now()};e.pendencias[key]=x;return x;});
 return reply(i,E('⚠️ Confirme a recompensa RP',`**Crime:** ${p.crime}\n**Participantes:** ${users.length}\n**Total do RP:** ${money(total)}\n**Recebimento:** Dinheiro sujo (não será creditado como saldo limpo).\n**Divisão:** ${money(Math.floor(total/users.length))} por participante${total%users.length?' (centavos restantes distribuídos sem perda).':''}\n\n🔒 *Apenas confirme após verificar os participantes e o valor.*`,0xc28e35),[R(B('assaltook:'+p.id,'Confirmar pagamento',ButtonStyle.Success),B('assaltono:'+p.id,'Cancelar',ButtonStyle.Danger))]);
}
else if(k==='debitoform'||k==='encerrarform'||k.startsWith('debitoform:')||k.startsWith('encerrarform:')){
 if(!adm(i))throw Error('Somente administradores.');
 const uid=k.includes(':')?k.split(':')[1]:(V(i,'destinatario').match(/\d{15,22}/)||[])[0],motivo=cleanText(V(i,'motivo'),180);
 if(!uid||motivo.length<5)throw Error('Informe um ID Discord válido e justificativa com pelo menos cinco caracteres.');
 const amount=k.startsWith('debitoform')?cent(V(i,'valor')):0,kind=k.startsWith('debitoform')?'debito_staff':'encerramento_conta';
 const p=db.update(d=>{const e=ensure(d),a=e.contas[uid];if(!a)throw Error('Conta não encontrada.');if(kind==='debito_staff')mustUnlocked(a);
 if(kind==='debito_staff'&&saldo(a)<amount)throw Error('Saldo disponível insuficiente.');
 const code=id(kind==='debito_staff'?'DEB':'ENC');const x={id:code,tipo:kind,uid:i.user.id,dest:uid,valor:amount,motivo,status:'pendente',criado:Date.now(),...(kind==='encerramento_conta'?{conta:a.numero,saldoPrevisto:a.saldo||0,sujoPrevisto:a.sujo||0}:{})};e.pendencias[code]=x;return x;});
 const closing=kind==='encerramento_conta';
 return reply(i,E(closing?'⚠️ CONFIRMAR ENCERRAMENTO DE CONTA':'⚠️ CONFIRMAR DÉBITO ADMINISTRATIVO',`**Cidadão:** ${p38Mention(uid)}\n${closing?'**Ação:** remover a conta bancária e a carteira de facção (sem apagar RG ou auditoria).\n**Saldo Banrisul atual:** '+money(p.saldoPrevisto)+'\n**Saldo de facção atual:** '+money(p.sujoPrevisto):'**Valor a retirar:** '+money(amount)}\n**Motivo:** ${motivo}\n\n⛔ ${closing?'Todo saldo existente no momento da confirmação será descartado, sem transferência ou devolução. Bloqueios e reservas não impedem a exclusão. Operações e ordens pendentes serão canceladas, ações voltarão ao estoque da BVG sem pagamento, aplicações e criptomoedas serão descartadas, e autorizações bancárias pessoais serão revogadas. Empresas e históricos independentes serão preservados.':'Não é possível retirar dinheiro bloqueado, reservado ou indisponível.'}\n\nVocê confirma?`,closing?0xa53738:0xb87922),[R(B((closing?'encerrarok:':'debitook:')+p.id,closing?'Encerrar conta':'Confirmar retirada',closing?ButtonStyle.Danger:ButtonStyle.Success),B((closing?'encerrarno:':'debitono:')+p.id,'Cancelar',ButtonStyle.Secondary))]);
}
else if(k==='limpoform'||k.startsWith('limpoform:')){
 if(!adm(i))throw Error('Somente administração.');const uid=k.includes(':')?k.split(':')[1]:(V(i,'destinatario').match(/\d{15,22}/)||[])[0],amount=cent(V(i,'valor')),motivo=cleanText(V(i,'motivo'),160);
 if(!uid||motivo.length<5)throw Error('Informe um ID Discord válido e justificativa com pelo menos cinco caracteres.');
 const p=db.update(d=>{const e=ensure(d);if(!e.contas[uid])throw Error('Cidadão sem conta Banrisul RP.');const key=id('CRD');const x={id:key,tipo:'credito_staff',uid:i.user.id,dest:uid,valor:amount,motivo,status:'pendente',criado:Date.now()};e.pendencias[key]=x;return x;});
 return reply(i,E('⚠️ Confirme o crédito administrativo',`**Destinatário:** ${p38Mention(uid)}\n**Valor de dinheiro limpo:** ${money(amount)}\n**Motivo:** ${p.motivo}\n\n🛡️ O crédito será registrado na auditoria financeira.`,0x1b8765),[R(B('limpook:'+p.id,'Confirmar crédito',ButtonStyle.Success),B('limpono:'+p.id,'Cancelar',ButtonStyle.Danger))]);
}
else if(k==='configempresasform'){
 if(!adm(i))throw Error('Somente administração.');const raw=V(i,'canal'),channelId=(raw.match(/\d{15,22}/)||[])[0];if(!channelId)throw Error('Cole o ID numérico de um canal de texto.');
 const channel=await u.channel(i.client,channelId);if(channel.guildId!==i.guildId)throw Error('O canal precisa pertencer ao mesmo servidor.');
 db.update(d=>{ensure(d).config.canalEmpresas=channelId;});
 message=`✅ Canal de registro empresarial configurado: <#${channelId}>.\nOs registros existentes serão publicados/atualizados.`;
 log=['canal empresarial',`Staff ${p38Mention(i.user.id)} definiu canal <#${channelId}>`];
}
else if(k.startsWith('configurecompanyform:')){
 if(!adm(i))throw Error('Administração apenas.');
 const cid=k.slice('configurecompanyform:'.length),activity=levelKey(V(i,'atividade'));
 const state=V(i,'estado').toUpperCase(),reason=cleanText(V(i,'motivo'),250);
 if(!activity||!['ATIVA','SUSPENSA'].includes(state)||reason.length<5)throw Error('Informe BAIXA/MEDIA/ALTA, ATIVA/SUSPENSA e justificativa de 5 caracteres.');
 const c=db.update(d=>{const x=ensure(d).empresas[cid];if(!activeCompany(x))throw Error('Empresa não localizada.');x.atividadeRp=activity;x.statusRp=state.toLowerCase();x.modificadoPor=i.user.id;x.modificadoEm=Date.now();return x;});
 message=`Empresa **${cleanText(c.nome,60)}** atualizada. Atividade ${level(c).nome}; situação administrativa ${c.statusRp}. Decisões judiciais permanecem válidas.`;
 log=['fiscalização empresarial',`${p38Mention(i.user.id)} atualizou ${c.id}: ${level(c).nome}, ${c.statusRp}. Motivo: ${reason}`];
}
else if(k.startsWith('casewarrantform:')){
 if(!magistrate(i))throw Error('Registro de mandado exclusivo dos juízes.');
 const cid=k.slice('casewarrantform:'.length),numero=V(i,'numero').slice(0,90),dias=Number(V(i,'dias')),motivo=cleanText(V(i,'motivo'),300);
 if(!/^[\p{L}\p{N} .\/_-]{3,90}$/u.test(numero))throw Error('Informe o número/identificador do mandado já emitido no RP.');
 if(!Number.isInteger(dias)||dias<1||dias>30)throw Error('A validade deve ser entre 1 e 30 dias.');
 if(motivo.length<10)throw Error('A fundamentação deve ter pelo menos 10 caracteres.');
 const w=db.update(d=>{
  const e=ensure(d),x=e.casos[cid];if(!activeCase(x)||!x.empresa)throw Error('Caso ou empresa não encontrada.');
  if(validBankWarrant(x))throw Error('Já existe mandado bancário vigente neste caso.');
  const now=Date.now();x.mandadoBancario={numero,juiz:i.user.id,empresa:x.empresa,em:now,ate:now+dias*86400000,ativo:true,motivo};
  return x.mandadoBancario;
 });
 message=`Mandado bancário \`${numero}\` registrado para o caso \`${cid}\` até ${fmtDate(w.ate)}. O mandado deve ter sido autorizado previamente no RP; nenhuma solicitação é gerada aqui.`;
 log=['mandado bancário registrado',`Juiz ${p38Mention(i.user.id)} • caso ${cid} • mandado ${numero} • válido até ${fmtDate(w.ate)} • ${motivo}`];
}
else if(k.startsWith('caserevokewarrantform:')){
 if(!magistrate(i))throw Error('Revogação de mandado exclusiva dos juízes.');
 const cid=k.slice('caserevokewarrantform:'.length),motivo=cleanText(V(i,'motivo'),300);
 if(motivo.length<10)throw Error('Informe uma justificativa de pelo menos 10 caracteres.');
 const numero=db.update(d=>{
  const x=ensure(d).casos[cid];if(!activeCase(x)||!validBankWarrant(x))throw Error('Não existe mandado ativo para revogar.');
  x.mandadoBancario.ativo=false;x.mandadoBancario.revogadoEm=Date.now();x.mandadoBancario.revogadoPor=i.user.id;x.mandadoBancario.motivoRevogacao=motivo;
  return x.mandadoBancario.numero;
 });
 message=`Mandado \`${numero}\` revogado para o caso \`${cid}\`. O extrato bancário voltou a ficar indisponível à polícia.`;
 log=['mandado bancário revogado',`Juiz ${p38Mention(i.user.id)} • caso ${cid} • mandado ${numero} • ${motivo}`];
}
else if(k.startsWith('caseevidenceform:')){
 if(!investigator(i))throw Error('Apenas PC/PF.');
 const cid=k.slice('caseevidenceform:'.length),url=V(i,'url'),kind=cleanText(V(i,'tipo'),40);
 if(!/^https:\/\/[^\s<>]{6,400}$/i.test(url)||!kind)throw Error('Informe um link https válido para a prova de RP e o tipo.');
 db.update(d=>{const x=ensure(d).casos[cid];if(!activeCase(x)||x.responsavel!==i.user.id)throw Error('Apenas o policial responsável pode registrar provas.');x.evidencias??=[];if(x.evidencias.length>=30)throw Error('Este caso já possui 30 evidências.');x.evidencias.push({autor:i.user.id,tipo:kind,url,em:Date.now()});});
 message=`Prova RP adicionada ao caso \`${cid}\` (acesso sigiloso).`;
 log=['prova de investigação RP',`Caso ${cid} • policial ${p38Mention(i.user.id)} • ${kind} • ${url}`];
}
else if(k.startsWith('casereportform:')){
 if(!investigator(i))throw Error('Apenas PC/PF.');
 const cid=k.slice('casereportform:'.length),reason=cleanText(V(i,'motivo'),500);
 if(reason.length<15)throw Error('O relatório precisa conter pelo menos 15 caracteres.');
 db.update(d=>{const x=ensure(d).casos[cid];if(!activeCase(x)||x.responsavel!==i.user.id)throw Error('Somente o responsável pode atualizar o relatório.');x.relatorio=reason;x.relatorioEm=Date.now();});
 message=`Relatório RP salvo no caso \`${cid}\`.`;
 log=['relatório de investigação',`Caso ${cid} • policial ${p38Mention(i.user.id)} • ${reason}`];
}
else if(k.startsWith('casepetitionform:')){throw Error('O bot não recebe solicitações judiciais. Realize o pedido no RP.');}
else if(k.startsWith('casereleaseform:')){
 if(!judge(i))throw Error('Acesso judicial restrito.');
 const cid=k.slice('casereleaseform:'.length),reason=cleanText(V(i,'motivo'),300);
 if(reason.length<10)throw Error('Informe justificativa de ao menos 10 caracteres.');
 const updated=db.update(d=>{const e=ensure(d),x=e.casos[cid],co=e.empresas[x?.empresa];if(!x||x.pedido?.tipo!=='EMPRESA'||x.pedido?.status!=='aprovado'||!co?.judicialBlock?.active)throw Error('Não há interdição ativa vinculada ao pedido.');
  co.judicialBlock={active:false,processo:cid,motivo:reason,juiz:i.user.id,em:Date.now()};x.status='empresa liberada judicialmente';x.pedido.liberadoEm=Date.now();x.pedido.liberadoPor=i.user.id;
  ledger(e,'liberacao_empresarial_rp',x.uid,0,{empresa:co.id,caso:cid,juiz:i.user.id});return {uid:x.uid,nome:co.nome};});
 message=`Empresa **${cleanText(updated.nome,65)}** liberada judicialmente no caso \`${cid}\`.`;
 log=['liberação empresarial judicial',`Caso ${cid} • juiz ${p38Mention(i.user.id)} • justificativa: ${reason}`];
 dm=[updated.uid,`A interdição judicial RP da empresa **${cleanText(updated.nome,60)}** foi encerrada no caso ${cid}.`];
}
else if(k.startsWith('casejudgedecision:')){throw Error('Decisões judiciais devem ser tomadas no RP, fora deste painel.');}
else if(k==='lavarform'||k.startsWith('lavarform:')){
 if(!fac(i))throw Error('Somente faccionados.');
 if(k==='lavarform')throw Error('Este formulário antigo foi desativado. Abra /faccao consultar e escolha uma empresa.');
 const args=k.slice('lavarform:'.length).split(':'),companyId=args[0],steps=args[1]===undefined?WASH_STEPS:Number(args[1]),amount=cent(V(i,'valor'));
 if(!WASH_OPTIONS.includes(steps))throw Error('Número de parcelas inválido.');
 const job=db.update(d=>{
  const e=ensure(d),a=e.contas[i.user.id],co=e.empresas[companyId];
  if(!a)throw Error('Conta bancária inexistente.');mustUnlocked(a);
  if(!companyCanOperate(co,i.user.id))throw Error('Você não é proprietário nem membro autorizado desta empresa.');
  if(!companyReady(co))throw Error('Empresa suspensa ou com manutenção pendente; regularize com a staff.');
  if(activeWash(e,i.user.id)||Object.values(e.lavagens).some(x=>x.empresa===companyId&&isActiveWash(x)))throw Error('Já há operação em andamento nesta conta ou empresa.');
  if(!Number.isSafeInteger(a.sujo)||a.sujo<amount)throw Error('Dinheiro sujo insuficiente.');
  const now=Date.now();companyUsage(co,now);
  if(!Number.isSafeInteger(co.volumeDiaRp+amount)||co.volumeDiaRp+amount>level(co).limite)throw Error(`Capacidade RP da empresa excedida. Limite diário: ${money(level(co).limite)}; já usado hoje: ${money(co.volumeDiaRp)}.`);
  const fantasma=co.tipoRp==='fantasma',taxa=Math.min(95,e.config.taxaLavagem+(fantasma?5:0));
  const liquido=Math.floor(amount*(100-taxa)/100);
  if(!Number.isSafeInteger(a.saldo+liquido))throw Error('O crédito supera o limite seguro desta conta.');
  const x={id:id('LAV'),uid:i.user.id,empresa:companyId,empresaNome:co.nome,tipoEmpresa:fantasma?'fantasma':'normal',valor:amount,liquido,taxa,inicio:now,termino:now+steps*WASH_STEP_MS,totalParcelas:steps,intervaloMs:WASH_STEP_MS,status:'processando',parcelasPagas:0,creditado:0,alertaVerificado:false};
  a.sujo-=amount;co.volumeDiaRp+=amount;co.primeiraOperacaoRp??=now;co.proximaManutencaoRp??=now+WEEK_MS;
  updateRisk(co,amount,now);
  e.lavagens[x.id]=x;
  ledger(e,'lavagem_reservada',i.user.id,-amount,{empresa:companyId,operacao:x.id,moeda:'suja'});
  return x;
 });
 message=`**Processamento financeiro do RP iniciado**\n**Empresa:** ${cleanText(job.empresaNome,70)}\n**Valor reservado:** ${money(job.valor)} (dinheiro sujo)\n**Taxa:** ${job.taxa}%\n**Total líquido previsto:** ${money(job.liquido)}\n**Etapas:** validação → processamento → finalização\n**Créditos:** ${washSteps(job)} parcelas, uma a cada 5 minutos. Primeira parcela <t:${Math.floor((job.inicio+WASH_STEP_MS)/1000)}:R>.\n**Conclusão:** <t:${Math.floor(job.termino/1000)}:R>.\nAcompanhe em \`/faccao consultar\`. Bloqueios judiciais retêm as parcelas pendentes.`;
 log=['operação RP iniciada',`${p38Mention(i.user.id)} iniciou operação do RP ${job.id} em ${job.empresa} • ${money(amount)} • ${washSteps(job)} parcelas/${washSteps(job)*5} min.`];
}
else if(k==='empixform'){const co=V(i,'empresa').toUpperCase(),key=V(i,'chave'),amount=cent(V(i,'valor'));const x=db.update(d=>{const e=ensure(d),c=e.empresas[co];if(!activeCompany(c)||c.owner!==i.user.id)throw Error('Você não é proprietário desta empresa.');mustUnlocked(c);if(c.statusRp==='suspensa')throw Error('Empresa suspensa pela administração RP.');if(!e.contas[i.user.id])throw Error('Abra sua conta Banrisul RP antes de operar.');mustUnlocked(e.contas[i.user.id]);if(c.saldo-c.reservado-c.bloqueado<amount)throw Error('Saldo empresarial insuficiente.');const target=Object.values(e.contas).find(x=>x.pix===key)||Object.values(e.empresas).find(x=>activeCompany(x)&&x.pix===key);if(!target||target===c)throw Error('Chave inexistente ou destino inválido.');if(target.uid)mustUnlocked(target);c.saldo-=amount;target.saldo+=amount;
 const tx=ledger(e,'pix_empresa',i.user.id,-amount,{empresa:co,para:key});
 if(target.uid)ledger(e,'pix_recebido',target.uid,amount,{de:i.user.id,origemEmpresa:co,ref:tx.id});
 else ledger(e,'pix_empresa_recebido',target.owner,amount,{empresa:target.id,origemEmpresa:co,ref:tx.id});
 let alert=null;if(amount>=PIX_ALERT_THRESHOLD){alert={id:id('ALR'),uid:i.user.id,empresa:co,empresaNome:c.nome,valor:amount,evento:'Transferência empresarial PIX de valor atípico',em:Date.now(),origem:'monitoramento_pix_empresa',transacao:tx.id};e.alertasFinanceiros[alert.id]=alert;}
 return {rec:target.uid||target.owner,tx,alert};});policeAlert=x.alert;message=`✅ PIX empresarial de ${money(amount)} realizado. Recibo: \`${x.tx.id}\`.`;log=['PIX empresarial',`${p38Mention(i.user.id)} • ${co} → ${key}: ${money(amount)}`];dm=[x.rec,`PIX empresarial recebido: **${money(amount)}**.`];}
else if(k==='divpedidoform'){const co=V(i,'empresa').toUpperCase(),amount=cent(V(i,'total')),hour=V(i,'horario');if(!/^([01]\d|2[0-3]):[0-5]\d$/.test(hour))throw Error('Horário inválido; use HH:MM.');const p=db.update(d=>{const e=ensure(d),c=e.empresas[co],a=e.ativos[c?.ticker];if(!activeCompany(c)||c.owner!==i.user.id||!a)throw Error('Empresa não é sua ou não está listada.');mustUnlocked(c);if(c.statusRp==='suspensa')throw Error('Empresa suspensa pela administração RP.');if(!e.contas[i.user.id])throw Error('Abra sua conta Banrisul RP antes de operar.');mustUnlocked(e.contas[i.user.id]);if(c.saldo-c.bloqueado-c.reservado<amount)throw Error('Caixa empresarial insuficiente.');const x={id:id('DIV'),tipo:'dividendo',empresa:co,ticker:a.ticker,uid:i.user.id,valor:amount,horario:hour,status:'pendente',criado:Date.now()};e.pendencias[x.id]=x;return x;});message=`✅ Dividendos solicitados (\`${p.id}\`), aguardando aprovação da administração.`;log=['solicitação dividendos',`${p.id} ${co} ${money(amount)}`];}
else if(k.startsWith('decidirdiv:')){if(!adm(i))throw Error('Somente administração.');const approve=k.endsWith('aprovardiv'),code=V(i,'codigo').toUpperCase();const res=db.update(d=>{const e=ensure(d),p=e.pendencias[code];if(!p||p.tipo!=='dividendo'||p.status!=='pendente')throw Error('Solicitação inexistente ou já decidida.');const c=e.empresas[p.empresa];if(approve){if(c.saldo-c.bloqueado-c.reservado<p.valor)throw Error('Caixa insuficiente.');c.reservado+=p.valor;p.status='agendado';p.aprovadoPor=i.user.id;p.aprovadoEm=Date.now();const local=minuteOfDayBrasilia(new Date());p.inicioDia=local.day;p.esperarAmanha=local.time>=p.horario;}else{p.status='rejeitado';p.aprovadoPor=i.user.id;}return p;});message=`✅ Solicitação \`${res.id}\` ${approve?'aprovada e agendada':'rejeitada'}.`;log=['deliberação dividendos',`${res.id} ${res.status} por ${p38Mention(i.user.id)}`];dm=[res.uid,`Sua distribuição ${res.id} foi ${approve?'aprovada':'rejeitada'}.`];}
else if(k==='cancelorderform'){const code=V(i,'codigo').toUpperCase();db.update(d=>{const e=ensure(d),o=e.ordens[code];if(!o||o.uid!==i.user.id||o.status!=='aberta')throw Error('Ordem não encontrada ou não está aberta.');release(e,o);o.status='cancelada';});message='✅ Ordem cancelada e reservas liberadas.';log=['cancelamento BVG',`${code} • ${p38Mention(i.user.id)}`];}
else if(k==='trade:buy'||k==='trade:sell'){const ticker=V(i,'ticker').toUpperCase(),qty=Number(V(i,'quantidade')),price=cent(V(i,'limite')),days=Number(V(i,'validade')),lado=k==='trade:buy'?'compra':'venda';if(!Number.isSafeInteger(qty)||qty<=0||qty>100000||!Number.isSafeInteger(price*qty)||![0,1,7].includes(days))throw Error('Quantidade, total ou validade inválida. Use 1, 7 ou 0.');const output=db.update(d=>{const e=ensure(d),a=e.ativos[ticker],acct=e.contas[i.user.id];if(!a||a.suspenso)throw Error('Ativo inexistente ou suspenso.');if(!acct)throw Error('Abra conta bancária.');mustUnlocked(acct);if(Math.abs(price/a.preco-1)>0.05)throw Error('Limite de preço deve estar na faixa de ±5% da cotação atual.');if(lado==='compra'&&saldo(acct)<price*qty)throw Error('Saldo insuficiente para reservar esta compra.');if(lado==='venda'&&(a.holders[i.user.id]||0)<qty+Object.values(e.ordens).filter(o=>o.uid===i.user.id&&o.ticker===ticker&&o.lado==='venda'&&o.status==='aberta').reduce((n,o)=>n+o.resto,0))throw Error('Ações disponíveis insuficientes.');const o={id:id('ORD'),uid:i.user.id,ticker,lado,preco:price,quantidade:qty,resto:qty,criado:Date.now(),expira:days?Date.now()+days*86400000:null,status:'aberta'};e.ordens[o.id]=o;if(lado==='compra')acct.reservado+=price*qty;match(d,e,a,o);return o;});message=`✅ Ordem \`${output.id}\` criada. **${qty-output.resto}** ações executadas, **${output.resto}** aguardando.${output.resto?' Use Minhas ordens para cancelar.':''}`;log=['ordem BVG',`${output.id} ${lado} ${ticker} ${qty} limite ${money(price)}; restam ${output.resto}`];}
else if(k.startsWith('instantform:')){
 const [,side,ticker]=k.split(':'),rawQty=V(i,'quantidade').toUpperCase(),assetSnapshot=ensure(db.read()).ativos[ticker],qty=side==='sell'&&['TUDO','TODAS'].includes(rawQty)?(assetSnapshot?.holders?.[i.user.id]||0):Number(rawQty);
 if(!Number.isSafeInteger(qty)||qty<=0||qty>10000000)throw Error('Informe a quantidade de 1 a 10.000.000 de ações; para vender tudo, digite TUDO.');
 const p=db.update(d=>{const e=ensure(d),a=e.ativos[ticker],ac=e.contas[i.user.id];if(!a||a.suspenso||!ac)throw Error('Ativo ou conta indisponível.');mustUnlocked(ac);
 if(!Number.isSafeInteger(a.preco*qty))throw Error('Valor total acima do limite permitido.');
 if(side==='buy'&&saldo(ac)<a.preco*qty)throw Error('Saldo insuficiente para essa quantidade.');
 let estimated=qty;
 if(side==='sell'){
  const reserved=Object.values(e.ordens).filter(o=>o.uid===i.user.id&&o.ticker===ticker&&o.lado==='venda'&&o.status==='aberta').reduce((n,o)=>n+o.resto,0);
  if((a.holders[i.user.id]||0)<qty)throw Error('Você não possui essa quantidade de ações.');
  // Ordens antigas de venda serão canceladas no momento da confirmação, se impedirem a venda total.
  estimated=qty; // BVG RP garante recompra de todas as ações livres, sem depender de ordens de outros usuários.
 }
 const key=id('NEG');const x={id:key,tipo:'trade_simples',uid:i.user.id,side,ticker,qty,preco:a.preco,criado:Date.now(),status:'pendente',caixaMercado:a.caixaMercado,estimated};e.pendencias[key]=x;return x;});
 return reply(i,E(side==='buy'?'BVG | Confirmar compra':'BVG | Confirmar venda',`**Ativo:** ${ticker}\n**Quantidade:** ${qty} ações\n**Cotação por ação:** ${money(p.preco)}\n**Valor estimado:** ${money(p.preco*qty)}\n\n${side==='sell'?`**Venda garantida:** ${qty} de ${qty} ações ao preço exibido ou melhor. A BVG recompra automaticamente qualquer restante, gerando moeda do RP auditada. Ordens antigas que impeçam esta venda serão canceladas na confirmação.`:'A quantidade comprada será sua até que decida vender.'}\n\nDeseja confirmar?`,side==='buy'?0x16664f:0x91483b),[R(B('tradeok:'+p.id,side==='buy'?'Confirmar compra':'Confirmar venda',ButtonStyle.Success),B('tradeno:'+p.id,'Cancelar',ButtonStyle.Secondary))]);
}
else if(k==='assumircasoform'){if(!investigator(i))throw Error('Somente PC/PF.');const code=V(i,'codigo').toUpperCase();db.update(d=>{const x=ensure(d).casos[code];if(!activeCase(x)||x.responsavel)throw Error('Caso não encontrado, excluído ou já assumido.');x.responsavel=i.user.id;x.status='em investigação';});message=`✅ Investigação ${code} assumida por você.`;log=['investigação',`${code} assumida por ${p38Mention(i.user.id)}`];}
else if(k==='multaform'){const code=V(i,'codigo').toUpperCase();const x=db.update(d=>{const e=ensure(d),r=d.policial.registros[code];if(!r||r.tipo!=='multa'||r.uid!==i.user.id||r.situacao!=='ativo')throw Error('Multa ativa não encontrada.');if(!Number.isSafeInteger(r.valor_centavos)||r.valor_centavos<=0)throw Error('Esta multa não tem valor numérico estruturado; pagamento indisponível até cadastro do valor pela staff.');const a=e.contas[i.user.id];if(a)mustUnlocked(a);if(!a||saldo(a)<r.valor_centavos)throw Error('Saldo insuficiente.');a.saldo-=r.valor_centavos;r.situacao='encerrado';r.pago_em=Date.now();return ledger(e,'multa',i.user.id,-r.valor_centavos,{codigo:code});});message=`✅ Multa paga. Recibo \`${x.id}\`.`;log=['multa paga',`${code} por ${p38Mention(i.user.id)}`];}
else if(k.startsWith('freeze:')||k.startsWith('unfreeze:')){
 if(!judge(i))throw Error('Exclusivo de juízes e administradores.');
 const target=k.split(':')[1],freeze=k.startsWith('freeze:'),process=cleanText(V(i,'processo'),90),reason=cleanText(V(i,'motivo'),250);
 if(!process||reason.length<5)throw Error('Informe processo e justificativa.');
 const detail=db.update(d=>{const e=ensure(d),a=e.contas[target];if(!a)throw Error('Cidadão sem conta.');
 if(freeze){if(locked(a))throw Error('A conta já está bloqueada judicialmente.');a.judicialBlock={active:true,processo:process,motivo:reason,juiz:i.user.id,em:Date.now()};}
 else{if(!locked(a)&&!(a.bloqueado>0))throw Error('A conta não possui bloqueio judicial.');a.judicialBlock={active:false,processo:process,motivo:reason,juiz:i.user.id,em:Date.now()};a.bloqueado=0;}
 const tx=ledger(e,freeze?'bloqueio_judicial_integral':'desbloqueio_judicial_integral',target,0,{processo:process,motivo:reason,juiz:i.user.id,saldo:a.saldo});return {saldo:a.saldo,tx};});
 message=`✅ Conta de ${p38Mention(target)} ${freeze?'bloqueada integralmente':'desbloqueada'} por decisão judicial.\n⚖️ Processo: \`${process}\`\n💵 Saldo preservado: **${money(detail.saldo)}**.\n📑 Recibo: \`${detail.tx.id}\`.`;
 log=['decisão judicial',`Processo ${process} • ${freeze?'BLOQUEIO INTEGRAL':'DESBLOQUEIO INTEGRAL'} da conta de ${p38Mention(target)} por ${p38Mention(i.user.id)}. Motivo: ${reason}`];
 dm=[target,freeze?`⚖️ Sua conta Banrisul RP foi **bloqueada judicialmente**. Você ainda pode consultar seus dados, mas suas operações estão suspensas.\n**Processo RP:** ${process}`:`✅ Sua conta Banrisul RP foi **desbloqueada judicialmente**.\n**Processo RP:** ${process}`];
}
else return false;
await u.reply(i,{content:message,allowedMentions:{parse:[]}});
if(log)await audit(i.client,...log);
if(policeAlert)await confidentialAlert(i.client,policeAlert);
if(k==='listarform'||k.startsWith('listarform:')||k==='suspenderform')await publishQuotes(i.client);
if(companyToPublish){const item=ensure(db.read()).empresas[companyToPublish];if(item)await publishCompany(i.client,item);}
if(k==='configempresasform')await publishAllCompanies(i.client);
if(dm)await notify(i.client,...dm);
return true;}
function release(e,o){if(o.lado==='compra'){const a=e.contas[o.uid];if(a)a.reservado=Math.max(0,a.reservado-o.preco*o.resto);}}
function execute(e,a,buyer,seller,qty,price,orderBuy,orderSell){if(qty<=0)return;const sum=qty*price;const bc=e.contas[buyer];if(!bc)throw Error('Conta do comprador não existe.');mustUnlocked(bc);if(orderBuy){bc.reservado-=orderBuy.preco*qty;if(bc.reservado<0)throw Error('Reserva negativa.');}if(bc.saldo-bc.bloqueado-bc.reservado<sum)throw Error('Saldo indisponível na execução.');bc.saldo-=sum;a.holders[buyer]=(a.holders[buyer]||0)+qty;if(seller==='SISTEMA'){const co=e.empresas[a.empresa];const reserve=Math.floor(sum/5);a.caixaMercado=Math.min(Number.MAX_SAFE_INTEGER,a.caixaMercado+reserve);co.saldo+=sum-reserve;a.sistema-=qty;}else{const sc=e.contas[seller];if(!sc)throw Error('Conta vendedor ausente.');mustUnlocked(sc);a.holders[seller]-=qty;sc.saldo+=sum;ledger(e,'venda_bvg',seller,sum,{ticker:a.ticker,quantidade:qty});}ledger(e,'compra_bvg',buyer,-sum,{ticker:a.ticker,quantidade:qty});if(orderBuy)orderBuy.resto-=qty;if(orderSell)orderSell.resto-=qty;}
function match(d,e,a,o){if(o.lado==='compra'){const sellers=Object.values(e.ordens).filter(x=>x.id!==o.id&&x.status==='aberta'&&x.ticker===o.ticker&&x.lado==='venda'&&x.uid!==o.uid&&!locked(e.contas[x.uid])&&x.preco<=o.preco).sort((x,y)=>x.preco-y.preco||x.criado-y.criado);for(const s of sellers){if(!o.resto)break;const q=Math.min(o.resto,s.resto);execute(e,a,o.uid,s.uid,q,s.preco,o,s);if(!s.resto)s.status='executada';}if(o.resto&&a.sistema&&o.preco>=a.preco&&!locked(e.contas[e.empresas[a.empresa]?.owner])){execute(e,a,o.uid,'SISTEMA',Math.min(o.resto,a.sistema),a.preco,o,null);}}
else{const buyers=Object.values(e.ordens).filter(x=>x.id!==o.id&&x.status==='aberta'&&x.ticker===o.ticker&&x.lado==='compra'&&x.uid!==o.uid&&!locked(e.contas[x.uid])&&x.preco>=o.preco).sort((x,y)=>y.preco-x.preco||x.criado-y.criado);for(const b of buyers){if(!o.resto)break;const q=Math.min(o.resto,b.resto);execute(e,a,b.uid,o.uid,q,b.preco,b,o);if(!b.resto)b.status='executada';}}
if(o.lado==='venda'&&o.resto&&o.preco<=a.preco&&!locked(e.contas[o.uid])){const budget=Math.max(0,a.caixaMercado||0),qty=Math.min(o.resto,Math.floor(budget/a.preco));if(qty>0){const total=qty*a.preco;a.caixaMercado-=total;a.sistema+=qty;a.holders[o.uid]-=qty;e.contas[o.uid].saldo+=total;ledger(e,'venda_bvg',o.uid,total,{ticker:a.ticker,quantidade:qty,comprador:'formador de mercado BVG'});o.resto-=qty;}}
if(!o.resto)o.status='executada';}
function minuteOfDayBrasilia(date){const parts=new Intl.DateTimeFormat('en-GB',{timeZone:'America/Sao_Paulo',hour:'2-digit',minute:'2-digit',year:'numeric',month:'2-digit',day:'2-digit',hourCycle:'h23'}).formatToParts(date);const o=Object.fromEntries(parts.map(x=>[x.type,x.value]));return {day:`${o.year}-${o.month}-${o.day}`,time:`${o.hour}:${o.minute}`};}
// V43: probabilidade de alta levemente maior; amplitudes pequenas e reversão à referência.
// As referências são internas, não preços ao vivo. As posições e cotações antigas não são reiniciadas.
function market43Move(price,anchor,upChance,maxBps,flow=0,rng=crypto.randomInt){
 const roll=rng(0,100),sign=roll<upChance?1:roll<95?-1:0;
 // A cada cinco minutos, amplitude pequena; eventos maiores são menos frequentes.
 const magnitude=rng(1,Math.max(2,Math.floor(maxBps/4)+1))*(rng(0,100)<8?4:1);
 const distance=Math.log(price/anchor);
 const correction=Math.max(-maxBps/2,Math.min(maxBps/2,-distance*maxBps*0.6));
 const bias=correction+Math.max(-maxBps/4,Math.min(maxBps/4,flow));
 const drift=sign?sign*magnitude*Math.max(0.15,Math.min(1.8,1+sign*bias/maxBps*2)):0;
 return Math.max(-maxBps,Math.min(maxBps,drift));
}
function market43Bvg(a,now,flow=0,rng=crypto.randomInt){
 const old=a.preco;
 if(!Number.isSafeInteger(a.v43Anchor)||a.v43Anchor<1)a.v43Anchor=old;
 // Janela móvel: preservar o último preço anterior ao limite e todos os preços posteriores.
 let hist=Array.isArray(a.v43Quotes)?a.v43Quotes.filter(x=>Number.isSafeInteger(x.preco)&&x.preco>0&&Number.isFinite(x.em)&&x.em<=now).sort((x,y)=>x.em-y.em):[];
 if(!hist.length||hist.at(-1).preco!==old)hist.push({em:Math.min(now,Number(a.ultima)||now),preco:old});
 const cut=now-1800000;while(hist.length>1&&hist[1].em<=cut)hist.shift();
 const pressure=Math.sign(flow)*Math.min(6,Math.log1p(Math.abs(flow)));
 const bps=market43Move(old,a.v43Anchor,55,35,pressure,rng);
 const lo=Math.max(1,...hist.map(x=>Math.ceil(x.preco*0.95))),hi=Math.min(Number.MAX_SAFE_INTEGER,...hist.map(x=>Math.floor(x.preco*1.05)));
 const proposed=Math.max(1,Math.round(old*(1+bps/10000)));
 a.precoAnterior=old;a.preco=lo<=hi?Math.max(lo,Math.min(hi,proposed)):old;a.ultima=now;a.variacaoEm=now;
 hist.push({em:now,preco:a.preco});a.v43Quotes=hist.slice(-16);return a.preco;
}
// Cotações históricas aproximadas (31/12/2024, USD x PTAX venda 6,1923).
const CR43_REFERENCE={BTC:57855000,ETH:2063600,SOL:117200,USDR:619};
function market43Crypto(c,now,rng=crypto.randomInt,ticker){
 const old=c.preco;if(!Number.isSafeInteger(c.v43Anchor)||c.v43Anchor<1)c.v43Anchor=CR43_REFERENCE[ticker]||old;
 const limit=Math.max(2,Math.min(140,Math.round((Number(c.vol)||100)/6)));
 const bps=market43Move(old,c.v43Anchor,57,limit,0,rng);
 c.anterior=old;c.preco=Math.max(1,Math.min(1e12,Math.round(old*(1+bps/10000))));c.ultima=now;
 c.historico??=[];c.historico.push({em:now,preco:c.preco});if(c.historico.length>14400){const recent=c.historico.filter(x=>x.em>=now-30*86400000);const older=c.historico.filter(x=>x.em<now-30*86400000&&x.em>=now-90*86400000);const bins=new Map();for(const x of older)bins.set(Math.floor(x.em/900000),x);c.historico=[...bins.values(),...recent].slice(-14400);}return c.preco;
}
async function publishQuotes(client){const e=ensure(db.read()),assets=Object.values(e.ativos);try{const ch=await u.channel(client,C.bolsa);const opts={embeds:[E('BVG | Cotações',assets.length?assets.slice(0,22).map(x=>`**${x.ticker}** · ${money(x.preco)} · ${x.suspenso?'Suspenso':pctText(assetDelta(x))}`).join('\n')+'\n\nAtualização a cada 5 minutos.': 'Não há ativos listados na BVG neste momento.',0x12537c)],allowedMentions:{parse:[]}};let msg=null;if(e.quoteMsg){try{msg=await ch.messages.fetch(e.quoteMsg);await ecoEdit(msg,opts);}catch{msg=null;}}if(!msg){msg=await ecoSend(ch,opts);db.update(d=>{ensure(d).quoteMsg=msg.id;});}}catch(err){console.error('[economia:quotes]',err.message);}}
async function tick(client){
 const snapshot=ensure(db.read()),now=Date.now(),tm=minuteOfDayBrasilia(new Date(now));
 const expired=Object.values(snapshot.ordens).some(x=>x.status==='aberta'&&x.expira&&now>=x.expira);
 const quotes=Object.values(snapshot.ativos).some(x=>!x.suspenso&&now-x.ultima>=300000);
 const dividends=Object.values(snapshot.pendencias).some(x=>x.tipo==='dividendo'&&x.status==='agendado'&&x.horario<=tm.time&&(!x.esperarAmanha||x.inicioDia!==tm.day));
 const washes=Object.values(snapshot.lavagens).some(x=>isActiveWash(x)&&(
   (washDue(x,now)>(x.parcelasPagas||0)&&(
     x.status==='processando'||(x.status==='aguardando_desbloqueio'&&!locked(snapshot.contas[x.uid]))||(x.status==='aguardando_empresa'&&companyReady(snapshot.empresas[x.empresa]))
   ))||((x.parcelasPagas||0)===washSteps(x)&&x.status!=='concluido')
 ));
 const weekly=Object.values(snapshot.empresas).filter(activeCompany).some(c=>dueMaintenance(c,now)||((c.dividaManutencao||0)>0&&(c.saldo||0)>(c.bloqueado||0)+(c.reservado||0)));
 if(!expired&&!quotes&&!dividends&&!washes&&!weekly)return;
 const events=[],notifications=[],policeAlerts=[],finalized=[];let changedPrice=false;
 db.update(d=>{
  const e=ensure(d),stamp=Date.now(),clock=minuteOfDayBrasilia(new Date(stamp));
  for(const o of Object.values(e.ordens))if(o.status==='aberta'&&o.expira&&stamp>=o.expira){release(e,o);o.status='expirada';}
  const marketFlow=new Map();
  for(const tx of e.movimentos){if(tx.em<stamp-300000||!['compra_bvg','venda_bvg'].includes(tx.tipo))continue;const x=marketFlow.get(tx.ticker)||0;marketFlow.set(tx.ticker,x+(tx.tipo==='compra_bvg'?1:-1)*Math.max(0,Number(tx.quantidade)||0));}
  for(const asset of Object.values(e.ativos)){
   if(!asset.suspenso&&stamp-asset.ultima>=300000){market43Bvg(asset,stamp,marketFlow.get(asset.ticker)||0);changedPrice=true;}
   if(asset.suspenso)continue;
   for(const o of Object.values(e.ordens).filter(x=>x.status==='aberta'&&x.ticker===asset.ticker).sort((x,y)=>x.criado-y.criado)){
    if(o.resto)try{match(d,e,asset,o);}catch(err){console.error('[bvg:match]',err.message);}
   }
  }
  for(const p of Object.values(e.pendencias)){
   if(p.tipo!=='dividendo'||p.status!=='agendado'||p.horario>clock.time||(p.esperarAmanha&&p.inicioDia===clock.day))continue;
   const asset=e.ativos[p.ticker],co=e.empresas[p.empresa];
   if(!asset||!co||co.reservado<p.valor||co.saldo<p.valor){p.status='erro';events.push(['dividendos erro',p.id]);continue;}
   const holders=Object.entries(asset.holders).filter(([uid,q])=>q>0&&e.contas[uid]);
   const allot=holders.map(([uid,q])=>({uid,valor:Math.floor(p.valor*q/asset.total)}));
   co.saldo-=p.valor;co.reservado-=p.valor;
   for(const x of allot){e.contas[x.uid].saldo+=x.valor;ledger(e,'dividendo',x.uid,x.valor,{ticker:asset.ticker,solicitacao:p.id});}
   p.status='distribuido';p.pagoEm=stamp;events.push(['dividendos distribuídos',`${p.id} ${money(p.valor)} • ${allot.length} contas`]);
  }
  // Taxa de manutenção semanal por atividade empresarial, auditada e sem débito pessoal.
  for(const co of Object.values(e.empresas).filter(activeCompany))maintenance(e,co,stamp,events);
  for(const p of Object.values(e.lavagens)){
   if(!isActiveWash(p))continue;
   const due=washDue(p,stamp);
   if(due<=(p.parcelasPagas||0))continue;
   const acct=e.contas[p.uid],co=e.empresas[p.empresa];
   if(!acct){p.status='erro';p.erro='Conta inexistente; parcelas não liberadas. Intervenção da staff necessária.';events.push(['operação RP com erro',`${p.id} • conta indisponível`]);continue;}
   if(locked(acct)){p.status='aguardando_desbloqueio';continue;}
   if(!activeCompany(co)||co.judicialBlock?.active||co.statusRp==='suspensa'){
    p.status='aguardando_empresa';continue;
   }
   const target=washTarget(p,due),delta=target-(p.creditado||0);
   if(!Number.isSafeInteger(delta)||delta<0||!Number.isSafeInteger(acct.saldo+delta)){
    p.status='erro';p.erro='Falha de limite numérico antes de pagar parcela.';
    events.push(['operação RP com erro',`${p.id} • limite de saldo; sem pagamento adicional`]);continue;
   }
   // Atomicidade: cada parcela, transação e marcação de progresso são gravadas juntas em dados.json.
   for(let step=(p.parcelasPagas||0)+1;step<=due;step++){
    const old=washTarget(p,step-1),newTarget=washTarget(p,step),amount=newTarget-old;
    if(amount<0||!Number.isSafeInteger(amount))throw Error(`Parcela inválida: ${p.id}`);
    acct.saldo+=amount;p.creditado=(p.creditado||0)+amount;p.parcelasPagas=step;
    const receipt=ledger(e,'lavagem_parcela',p.uid,amount,{empresa:p.empresa,operacao:p.id,parcela:step,totalParcelas:washSteps(p)});
    events.push(['parcela de operação RP',`${p38Mention(p.uid)} • ${p.id} • ${step}/${washSteps(p)} • ${money(amount)} • ${receipt.id}`]);
   }
   p.status='processando';
   // A detecção é sigilosa e não implica culpa automática.
   if(!p.alertaVerificado&&due>=2){
    p.alertaVerificado=true;
    const chance=pctGameRisk(p,co);
    const inspection=crypto.randomInt(100)<pctGameInspection(p);
    const detected=crypto.randomInt(100)<chance;
    let inspectionEvent=null;
    if(inspection){
     const types=['Fiscalização administrativa','Revisão documental','Ocorrência econômica'];
     const event={id:id('EVT'),tipo:types[crypto.randomInt(types.length)],empresa:co.id,operacao:p.id,em:stamp,status:'encaminhada',natureza:'automatica',responsavel:'sistema',nota:'Evento gerado durante o processamento',casoId:null};
     e.eventosRp[event.id]=event;inspectionEvent=event;co.riscoRp=Math.min(100,riskOfCompany(co)+7);
     events.push(['evento de fiscalização RP',`${event.id} • empresa ${co.id} • operação ${p.id} • ${event.tipo}`]);
    }
    if(detected||inspection){
     const eventType=inspection?'Fiscalização automática':'Movimentação financeira atípica';
     const x={id:id('ALR'),uid:p.uid,empresa:p.empresa,empresaNome:co.nome,operacao:p.id,valor:p.valor,evento:eventType,eventoId:inspectionEvent?.id||null,em:stamp,origem:'monitoramento_automatico'};
     e.alertasFinanceiros[x.id]=x;p.alertaId=x.id;if(inspectionEvent)inspectionEvent.alertaId=x.id;policeAlerts.push(x);
     events.push(['comunicado financeiro reservado',`${x.id} • empresa ${p.empresa} • aviso PC/PF`]);
    }
   }
   if(p.parcelasPagas===washSteps(p)){
    p.status='concluido';p.finalizadoEm=stamp;
    co.volumeLavagemRp=(co.volumeLavagemRp||0)+p.valor;co.lavagensRp=(co.lavagensRp||0)+1;
    const fee=p.valor-p.liquido,comissao=Math.min(fee,Math.floor(p.valor*2/100));
    if(comissao>0&&Number.isSafeInteger(co.saldo+comissao)){
     co.saldo+=comissao;
     ledger(e,'comissao_empresa_rp',p.uid,comissao,{empresa:p.empresa,operacao:p.id,origem:'taxa_ficticia'});
    }
    finalized.push({id:p.id,uid:p.uid,empresa:p.empresa,liquido:p.liquido});
   }
  }
 });
 for(const event of events)await audit(client,...event);
 for(const x of policeAlerts)await confidentialAlert(client,x);
 for(const p of finalized){
  await notify(client,p.uid,`Operação RP ${p.id} concluída. As ${washSteps(p)} parcelas foram creditadas, totalizando **${money(p.liquido)}**. Consulte o extrato do Banrisul RP.`).catch(err=>console.error('[economia:lavagem-dm]',err.message));
 }
 if(changedPrice)await publishQuotes(client);
}
// V35: investimentos, ativos digitais fictícios e folha semanal.
const CR_SCALE=1000000, CR_TICK=300000, DAY=86400000;
const PRODUCTS={POUP:{nome:'Poupança',bps:30,prazos:[0]},CDB:{nome:'CDB',bps:50,prazos:[7,15,30,60,90]},LCI:{nome:'LCI',bps:40,prazos:[7,15,30,60,90]},LCA:{nome:'LCA',bps:40,prazos:[7,15,30,60,90]},TES:{nome:'Tesouro Municipal',bps:60,prazos:[7,15,30,60,90]}};
const COINS={BTC:['Bitcoin RP',CR43_REFERENCE.BTC,800],ETH:['Ethereum RP',CR43_REFERENCE.ETH,800],GRC:['Gramado Coin',15000,500],SOL:['Solana RP',CR43_REFERENCE.SOL,800],USDR:['Dollar RP',CR43_REFERENCE.USDR,20]};
function v35(e,now=Date.now()){
 if(!e.v35){e.v35={renda:{},taxas:Object.fromEntries(Object.entries(PRODUCTS).map(([k,p])=>[k,p.bps])),coins:Object.fromEntries(Object.entries(COINS).map(([k,[nome,preco,vol]])=>[k,{nome,preco,anterior:preco,vol,ultima:now,historico:[{em:now,preco}],suspenso:false}])),wallets:{},fee:50,salarios:{cargos:{},ativo:false,dia:0,hora:'00:00',inicio:0,registros:{},tentativas:{}}};}
 return e.v35;
}
function safeInt(n){if(!Number.isSafeInteger(n)||n<0)throw Error('Limite financeiro excedido.');return n;}
const bigNumber=n=>safeInt(Number(n));
const mulDiv=(a,b,c)=>bigNumber(BigInt(a)*BigInt(b)/BigInt(c));
const ceilDiv=(a,b,c)=>bigNumber((BigInt(a)*BigInt(b)+BigInt(c)-1n)/BigInt(c));
function addCash(a,n){a.saldo=safeInt(a.saldo+n);}
function v35Account(e,uid,write=false){const a=e.contas[uid];if(!a)throw Error('Abra uma conta no Banrisul RP.');if(write)mustUnlocked(a);return a;}
function spend35(a,n){if(n<=0||available(a)<n)throw Error('Saldo disponível insuficiente.');a.saldo-=n;}
function holdings(z,uid,create=false){if(create)z.wallets[uid]??={};return z.wallets[uid]||{};}
function coinQty(t){const s=String(t).trim().replace(',','.');if(!/^\d{1,9}(?:\.\d{1,6})?$/.test(s))throw Error('Informe uma quantidade válida, com até 6 casas decimais.');const [a,b='']=s.split('.');const n=Number(a)*CR_SCALE+Number(b.padEnd(6,'0'));if(!Number.isSafeInteger(n)||n<=0)throw Error('Quantidade inválida.');return n;}
const qtyText=n=>(n/CR_SCALE).toLocaleString('pt-BR',{maximumFractionDigits:6});
const cryptoWorth=(c,q)=>mulDiv(c.preco,q,CR_SCALE);
function fixedValue(p,now=Date.now()){const days=Math.max(0,Math.min(p.dias||365,Math.floor((now-p.em)/DAY)));const base=BigInt(10000+p.bps),den=10000n;return bigNumber(BigInt(p.valor)*base**BigInt(days)/den**BigInt(days));}
function activeFixed(z,uid){return Object.values(z.renda).filter(p=>p.uid===uid&&p.status==='ativa');}
function v35Positions(e,uid,now=Date.now()){const z=v35(e),rf=activeFixed(z,uid).reduce((n,p)=>n+fixedValue(p,now),0),cr=Object.entries(holdings(z,uid)).reduce((n,[k,w])=>n+(z.coins[k]?cryptoWorth(z.coins[k],w.q):0),0);return {rf,cr};}
function v35Center(i){
 const e=ensure(db.read()),a=v35Account(e,i.user.id),p=v35Positions(e,i.user.id),b=walletStats(e,i.user.id);
 const card=E('📊 Central de Investimentos','-# Conta digital • Gramado Brasil Roleplay',0x0759a1)
 .addFields({name:'💼 Meu patrimônio',value:`**Saldo disponível**  \`${money(available(a))}\`\n**Patrimônio total investido**  \`${money(p.rf+p.cr+b.total)}\`${locked(a)?'\n⛔ Conta bloqueada: somente consulta.':''}`},
 {name:'🏦 Aplicações bancárias',value:`**Patrimônio:** \`${money(p.rf)}\`\n-# Poupança, CDB, LCI, LCA e Tesouro Municipal.`},
 {name:'📈 Bolsa de Valores de Gramado',value:`**Patrimônio em ações:** \`${money(b.total)}\`\n${walletOutcome(b)}`},
 {name:'🪙 Criptomoedas',value:`**Patrimônio digital:** \`${money(p.cr)}\`\n-# Cotações atualizadas a cada 5 minutos.`})
 .setFooter({text:'Banrisul RP • Central de Investimentos • Painel privado'});
 return reply(i,card,[R(B('v35_fixed','Aplicações bancárias'),B('consultabvg','Bolsa de Valores'),B('v35_crypto','Criptomoedas')),R(B('v35_chist','Histórico',ButtonStyle.Secondary),B('v35_center','Atualizar',ButtonStyle.Secondary),B('atualizar','Voltar ao banco',ButtonStyle.Secondary))]);
}
function v35Fixed(i,page=0){
 const e=ensure(db.read()),a=v35Account(e,i.user.id),z=v35(e),xs=activeFixed(z,i.user.id).sort((a,b)=>b.em-a.em),pages=Math.max(1,Math.ceil(xs.length/5));
 page=Math.min(Math.max(0,Number.isSafeInteger(page)?page:0),pages-1);
 const catalog=Object.entries(PRODUCTS).map(([k,p])=>`**${p.nome}** • \`${(z.taxas[k]/100).toLocaleString('pt-BR')}% ao dia\` • ${k==='POUP'?'liquidez diária':'7 a 90 dias'}`).join('\n');
 const card=E('🏦 Aplicações bancárias','-# Central de Investimentos • Banrisul RP',0x0759a1)
 .addFields({name:'💰 Meu patrimônio',value:`**Saldo disponível**  \`${money(available(a))}\`\n**Patrimônio em aplicações**  \`${money(xs.reduce((n,p)=>n+fixedValue(p),0))}\`${locked(a)?'\n⛔ Conta bloqueada: somente consulta.':''}`},
 {name:'📋 Produtos disponíveis',value:catalog},{name:`💼 Minhas aplicações • ${xs.length} ativa(s)`,value:xs.length?`Página ${page+1}/${pages}`:'Nenhuma aplicação ativa.'});
 for(const p of xs.slice(page*5,page*5+5))card.addFields({name:PRODUCTS[p.produto].nome,value:`Código: \`${p.id}\`\n**Valor aplicado:** \`${money(p.valor)}\`\n**Valor atualizado:** \`${money(fixedValue(p))}\`\n${p.dias?`Vencimento: <t:${Math.floor((p.em+p.dias*DAY)/1000)}:d>`:'Liquidez diária'}`});
 card.addFields({name:'ℹ️ Condições',value:'Poupança: rendimento por dia completo, até 365 dias por aplicação. Demais produtos: resgate antecipado devolve apenas o principal. Vencimentos são creditados automaticamente quando a conta estiver desbloqueada.'}).setFooter({text:'Banrisul RP • Aplicações • Painel privado'});
 const rows=[];if(!locked(a))rows.push(R(B('v35_apply','Aplicar',ButtonStyle.Success),B('v35_redeem','Resgatar',ButtonStyle.Secondary)));
 if(pages>1)rows.push(R(B('v35_fixedpage:'+Math.max(0,page-1),'Anterior',ButtonStyle.Secondary).setDisabled(page===0),B('v35_fixedpage:'+Math.min(pages-1,page+1),'Próxima',ButtonStyle.Secondary).setDisabled(page===pages-1)));
 rows.push(R(B('v35_fixed','Atualizar',ButtonStyle.Secondary),B('v35_center','Voltar',ButtonStyle.Secondary)));return reply(i,card,rows);
}
function pick35(i,key,title,desc,options,back){if(!options.length)return reply(i,E(title,'Nenhuma opção disponível.'),[R(B(back,'Voltar',ButtonStyle.Secondary))]);return reply(i,E(title,desc),[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('eco:'+key).setPlaceholder('Selecione uma opção').addOptions(options)),R(B(back,'Voltar',ButtonStyle.Secondary))]);}
function v35Crypto(i,page=0){
 const e=ensure(db.read()),a=v35Account(e,i.user.id),z=v35(e),ws=holdings(z,i.user.id),coins=Object.entries(z.coins),pages=Math.max(1,Math.ceil(coins.length/5));
 page=Math.max(0,Math.min(pages-1,Number.isSafeInteger(page)?page:0));
 const card=E('🪙 Mercado de Criptomoedas','-# Mercado digital • Gramado Brasil Roleplay',0xd49b27)
 .addFields({name:'💼 Meu patrimônio',value:`**Patrimônio em criptomoedas**  \`${money(v35Positions(e,i.user.id).cr)}\`\n**Saldo disponível**  \`${money(available(a))}\`${locked(a)?'\n⛔ Conta bloqueada: somente consulta.':''}`},
 {name:'📊 Mercado',value:`**Taxa de compra/venda:** \`${(z.fee/100).toLocaleString('pt-BR')}%\`\n**Atualização:** \`5 min\` • Página ${page+1}/${pages}\n-# Cotações próprias do servidor. Sem rendimentos garantidos.`});
 const icons={BTC:'🪙',ETH:'💎',GRC:'🌲',SOL:'☀️',USDR:'💵'};
 for(const [k,c] of coins.slice(page*5,page*5+5))card.addFields({name:`${icons[k]||'🪙'} ${k} • ${cleanText(c.nome,40)}`,value:`**Cotação:** \`${money(c.preco)}\`\n**Variação:** ${c.suspenso?'Suspensa':pctText((c.preco-c.anterior)*100/c.anterior)}\n**Carteira:** \`${qtyText(ws[k]?.q||0)}\` ${k}`});
 card.setFooter({text:'Banrisul RP • Mercado digital • Painel privado'});
 const rows=[...(locked(a)?[]:[R(B('v35_cb','Comprar',ButtonStyle.Success),B('v35_cs','Vender',ButtonStyle.Danger),B('v35_ct','Transferir'))]),R(B('v35_cwallet','Minha carteira'),B('v35_chist','Histórico'),B('v35_chart','Cotações históricas'))];
 if(pages>1)rows.push(R(B('v35_cryptopage:'+Math.max(0,page-1),'Anterior',ButtonStyle.Secondary).setDisabled(page===0),B('v35_cryptopage:'+Math.min(pages-1,page+1),'Próxima',ButtonStyle.Secondary).setDisabled(page===pages-1)));
 rows.push(R(B('v35_cryptorefresh:'+page,'Atualizar',ButtonStyle.Secondary),B('v35_center','Voltar',ButtonStyle.Secondary)));return reply(i,card,rows);
}
function v35CryptoWallet(i){const e=ensure(db.read()),a=v35Account(e,i.user.id),z=v35(e),ws=holdings(z,i.user.id);const text=Object.entries(ws).filter(([k,w])=>w.q>0&&z.coins[k]).map(([k,w])=>{const n=cryptoWorth(z.coins[k],w.q);return `**${k}** • ${qtyText(w.q)}\nValor: ${money(n)} • Custo: ${money(w.cost)}\nResultado não realizado: ${money(n-w.cost)}`;}).join('\n\n');return reply(i,E('💼 Minha carteira digital',`Endereço RP: \`CRIPTO-${a.numero}\`\n\n${text||'Carteira vazia.'}\n-# Custo de cripto recebida por transferência é registrado pelo valor de mercado no recebimento.`,0xd49b27),[R(B('v35_crypto','Voltar',ButtonStyle.Secondary))]);}
function v35History(i){const e=ensure(db.read());v35Account(e,i.user.id);const rs=e.movimentos.filter(x=>x.uid===i.user.id&&p38HistoryCurrent(e,i.user.id,x)&&/^(cripto_|aplicacao_|salario_)/.test(x.tipo)).slice(-20).reverse();return reply(i,E('📜 Histórico de investimentos e salários',rs.map(x=>`\`${x.id}\` • ${x.tipo} ${x.moeda||''} • ${money(x.valor)}${x.quantidade?' • '+qtyText(x.quantidade):''} • <t:${Math.floor(x.em/1000)}:d>`).join('\n')||'Sem registros.'),[R(B('v35_crypto','Criptomoedas',ButtonStyle.Secondary),B('v35_center','Investimentos',ButtonStyle.Secondary))]);}
function selectCoins(i,action){const e=ensure(db.read()),z=v35(e);v35Account(e,i.user.id,action!=='chart');const opts=Object.entries(z.coins).filter(([k,c])=>action==='chart'||(!c.suspenso&&(action==='cb'||(holdings(z,i.user.id)[k]?.q||0)>0))).map(([k,c])=>({label:k+' • '+c.nome,value:k,description:money(c.preco)}));return pick35(i,'v35_coin:'+action,'🪙 Escolha a criptomoeda','Selecione o ativo desejado.',opts,'v35_crypto');}
function cryptoQuote(z,c,side,q){const gross=side==='cb'?ceilDiv(c.preco,q,CR_SCALE):cryptoWorth(c,q);if(gross<1)throw Error('Valor mínimo de R$ 0,01.');const fee=ceilDiv(gross,z.fee,10000);if(side==='cs'&&gross<=fee)throw Error('Valor líquido insuficiente.');return {gross,fee,total:side==='cb'?safeInt(gross+fee):gross-fee};}
function v35Confirm(i,p){const saved=db.update(d=>{const e=ensure(d),a=v35Account(e,i.user.id,true);p.uid=i.user.id;p.conta=a.numero;p.id=id('INV');p.status='pendente';p.criado=Date.now();p.expira=p.criado+300000;p.tipo='v35_'+p.action;e.pendencias[p.id]=p;return p;});return reply(i,E('Confirme sua operação',saved.text+'\n\n-# Confirmação válida por 5 minutos.'),[R(B('v35_yes:'+saved.id,'Confirmar',ButtonStyle.Success),B('v35_no:'+saved.id,'Cancelar',ButtonStyle.Secondary))]);}
function redeem35(e,z,p,a,now=Date.now()){const matured=!p.dias||now>=p.em+p.dias*DAY,amount=matured?fixedValue(p,now):p.valor;addCash(a,amount);p.status='resgatada';p.resgateEm=now;p.resgatado=amount;return ledger(e,'aplicacao_resgate',p.uid,amount,{aplicacao:p.id,produto:p.produto,rendimento:amount-p.valor});}
function execute35(e,p,uid,yes,now=Date.now()){
 if(!p||p.uid!==uid||!String(p.tipo).startsWith('v35_')||p.status!=='pendente')throw Error('Confirmação já utilizada ou indisponível.');
 if(!yes){p.status='cancelado';return null;}
 if(now>p.expira)throw Error('Confirmação expirada. Abra novamente o painel.');const a=v35Account(e,uid,true),z=v35(e);if(a.numero!==p.conta)throw Error('Conta alterada.');let tx,other;
 if(p.action==='apply'){if(z.taxas[p.produto]!==p.bps)throw Error('Taxa alterada. Faça uma nova simulação.');if(activeFixed(z,uid).length>=40)throw Error('Limite de 40 aplicações ativas.');spend35(a,p.valor);const x={id:p.id,uid,conta:a.numero,produto:p.produto,valor:p.valor,bps:p.bps,dias:p.dias,em:now,status:'ativa'};z.renda[x.id]=x;tx=ledger(e,'aplicacao_nova',uid,-p.valor,{aplicacao:x.id,produto:x.produto});}
 else if(p.action==='redeem'){const x=z.renda[p.aplicacao];if(!x||x.uid!==uid||x.conta!==a.numero||x.status!=='ativa')throw Error('Aplicação indisponível.');tx=redeem35(e,z,x,a,now);}
 else{const c=z.coins[p.moeda];if(!c||c.suspenso)throw Error('Ativo suspenso ou indisponível.');const ws=holdings(z,uid,true),w=ws[p.moeda]??={q:0,cost:0};if(p.action==='cb'||p.action==='cs'){if(c.preco!==p.preco||z.fee!==p.feeBps)throw Error('Cotação ou taxa mudou. Solicite nova operação.');const q=cryptoQuote(z,c,p.action,p.q);if(p.action==='cb'){spend35(a,q.total);w.q=safeInt(w.q+p.q);w.cost=safeInt(w.cost+q.total);tx=ledger(e,'cripto_compra',uid,-q.total,{moeda:p.moeda,quantidade:p.q,taxa:q.fee});}else{if(w.q<p.q)throw Error('Criptomoedas insuficientes.');const cost=mulDiv(w.cost,p.q,w.q);w.q-=p.q;w.cost-=cost;addCash(a,q.total);tx=ledger(e,'cripto_venda',uid,q.total,{moeda:p.moeda,quantidade:p.q,taxa:q.fee,resultado:q.total-cost});}}
 else if(p.action==='ct'){const dst=v35Account(e,p.dest,true);if(dst.numero!==p.destConta||p38Owner(p.dest)===p38Owner(uid))throw Error('Destinatário alterado.');if(w.q<p.q)throw Error('Criptomoedas insuficientes.');const dest=holdings(z,p.dest,true),dw=dest[p.moeda]??={q:0,cost:0};const cost=mulDiv(w.cost,p.q,w.q);w.q-=p.q;w.cost-=cost;dw.q=safeInt(dw.q+p.q);dw.cost=safeInt(dw.cost+cryptoWorth(c,p.q));tx=ledger(e,'cripto_transferencia_envio',uid,0,{moeda:p.moeda,quantidade:p.q,dest:p.dest});ledger(e,'cripto_transferencia_recebida',p.dest,0,{moeda:p.moeda,quantidade:p.q,origem:uid,recibo:tx.id});other=p.dest;}
 else throw Error('Operação inválida.');}
 p.status='concluido';p.finalizadoEm=now;return {tx,other};
}
function week35(s,now=Date.now()){const tm=minuteOfDayBrasilia(new Date(now)),date=Date.parse(tm.day+'T00:00:00-03:00'),weekday=new Date(date-3*3600000).getUTCDay(),delta=(weekday-s.dia+7)%7;const [h,m]=s.hora.split(':').map(Number);let start=date-delta*DAY+(h*60+m)*60000;if(start>now)start-=WEEK_MS;return start;}
function salaryFor(s,roles){return Object.entries(s.cargos).filter(([k,x])=>roles.includes(k)&&x.valor>0).sort((a,b)=>b[1].valor-a[1].valor||a[0].localeCompare(b[0]))[0];}
function salaryPanel(i,staff=false,page=0){if(!staff&&p38IsSecond(i.user.id))return reply(i,E('💵 Salário semanal','A folha salarial continua vinculada ao primeiro personagem, uma vez por jogador.'),[R(B('atualizar','Voltar'))]);const e=ensure(db.read()),s=v35(e).salarios,now=Date.now(),week=week35(s,now);if(staff){if(!adm(i))throw Error('Exclusivo da administração.');const xs=Object.entries(s.cargos).sort((a,b)=>b[1].valor-a[1].valor),pages=Math.max(1,Math.ceil(xs.length/15));page=Math.max(0,Math.min(pages-1,page));const current=Object.values(s.registros).filter(x=>x.em>=week),next=s.ativo?Math.max(week+WEEK_MS,s.inicio):week+WEEK_MS;return reply(i,E('💵 Folha de pagamento semanal',`Automático: **${s.ativo?'Ativo':'Desativado'}**\nPróximo ciclo: <t:${Math.floor(next/1000)}:F> (Brasília)\nRegra: maior salário entre cargos configurados.\nNesta semana: ${current.length} pagamentos • ${money(current.reduce((n,x)=>n+x.valor,0))}\n\n**Cargos remunerados (${xs.length})**\n${xs.slice(page*15,page*15+15).map(([k,x])=>`<@&${k}> — ${money(x.valor)}`).join('\n')||'Nenhum cargo configurado.'}\nPágina ${page+1}/${pages}\n-# Alterações de agenda passam a valer no próximo ciclo. Pagamento manual utiliza o mesmo controle semanal.`,0x248046),[R(B('v35_salaryrole','Configurar cargo'),B('v35_salaryschedule','Dia e horário'),B('v35_salarytoggle',s.ativo?'Suspender':'Ativar',s.ativo?ButtonStyle.Danger:ButtonStyle.Success)),R(B('v35_salarymanual','Pagamento manual'),B('v35_salarylogs','Histórico')), ...(pages>1?[R(B('v35_spage:'+Math.max(0,page-1),'Anterior'),B('v35_spage:'+Math.min(pages-1,page+1),'Próxima'))]:[]),R(B('staffrefresh','Voltar',ButtonStyle.Secondary))]);}
 const a=v35Account(e,i.user.id),best=salaryFor(s,roles(i)),last=s.registros[i.user.id];return reply(i,E('💵 Meu salário semanal',`Cargo remunerado: ${best?`<@&${best[0]}>`:'Nenhum cargo remunerado'}\nSalário previsto: **${money(best?.[1].valor||0)}**\nFolha automática: ${s.ativo?'Ativa':'Desativada'}\n${s.ativo?`Próximo ciclo: <t:${Math.floor(Math.max(week+WEEK_MS,s.inicio)/1000)}:F>\n`:''}Último pagamento: ${last?`${money(last.valor)} • <t:${Math.floor(last.em/1000)}:F>`:'Nenhum'}\n-# A elegibilidade é verificada no pagamento. Só um salário por semana; contas bloqueadas aguardam desbloqueio no mesmo ciclo.`,0x248046),[R(B('atualizar','Voltar',ButtonStyle.Secondary))]);}
function paySalary35(e,uid,memberRoles,now=Date.now(),manual=false){if(p38IsSecond(uid))return {status:'somente_personagem_1'};const s=v35(e).salarios,a=e.contas[uid],week=week35(s,now),previous=s.registros[uid];if(!a)return {status:'sem_conta'};if(!manual&&(!s.ativo||now<s.inicio))return {status:'inativo'};if(previous&&(previous.ciclo===week||now-previous.em<WEEK_MS&&previous.em>=week))return {status:'ja_pago'}; // mesma janela, inclusive reinício
 // Alterar o horário/dia não pode criar uma segunda folha em menos de sete dias quando a agenda mudou.
 if(previous&&s.alteradoEm&&previous.em<s.alteradoEm&&now-previous.em<WEEK_MS)return {status:'ja_pago'};
 if(locked(a))return {status:'bloqueada'};const best=salaryFor(s,memberRoles);if(!best)return {status:'sem_cargo'};const [role,x]=best;addCash(a,x.valor);const tx=ledger(e,'salario_semanal',uid,x.valor,{cargo:role,ciclo:week,manual});const paid={uid,role,valor:x.valor,ciclo:week,em:now,recibo:tx.id,saldo:a.saldo};s.registros[uid]=paid;return {status:'pago',paid};}
async function salaryGuild(client){const ch=await u.channel(client,C.registro);if(!ch.guild)throw Error('Servidor bancário indisponível.');return ch.guild;}
async function fetchSalaryMember(guild,uid){try{const m=await guild.members.fetch({user:uid,force:true,cache:false});return m.user?.bot?[]:[...m.roles.cache.keys()];}catch(err){if(Number(err.code)===10007)return [];throw err;}}
async function salaryNotice(client,x){await audit(client,'salário semanal',`${p38Mention(x.uid)} • cargo <@&${x.role}> • ${money(x.valor)} • ${x.recibo}`);await notify(client,x.uid,`💵 **Salário semanal recebido!**\nCargo: <@&${x.role}>\nValor: **${money(x.valor)}**\nSaldo atual: ${money(x.saldo)}\nRecibo: ${x.recibo}`);}
let salaryBusy=false;
async function salaryTick(client){if(salaryBusy)return;const e=ensure(db.read()),s=e.v35?.salarios,now=Date.now();if(!s?.ativo||now<s.inicio||!Object.keys(s.cargos).length)return;const week=week35(s,now);const ids=Object.keys(e.contas).filter(uid=>!p38IsSecond(uid)&&s.registros[uid]?.ciclo!==week&&!locked(e.contas[uid])&&!(s.tentativas[uid]?.ciclo===week&&(s.tentativas[uid].final||now-s.tentativas[uid].em<300000))).slice(0,10);if(!ids.length)return;salaryBusy=true;try{const guild=await salaryGuild(client);for(const uid of ids){let rr;try{rr=await fetchSalaryMember(guild,uid);}catch(err){console.error('[V35/salarios] consulta falhou',uid,err.message);db.update(d=>{v35(ensure(d)).salarios.tentativas[uid]={ciclo:week,em:Date.now(),final:false};});continue;}
 const result=db.update(d=>{const e=ensure(d),s=v35(e).salarios,r=paySalary35(e,uid,rr);s.tentativas[uid]={ciclo:week,em:Date.now(),final:['pago','ja_pago','sem_cargo','sem_conta'].includes(r.status)};return r;});if(result.paid)await salaryNotice(client,result.paid);}}finally{salaryBusy=false;}}
function v35Staff(i){if(!adm(i))throw Error('Exclusivo da administração.');const z=v35(ensure(db.read()));return reply(i,E('⚙️ Administração de investimentos',`Taxa cripto: ${z.fee/100}%\n${Object.entries(PRODUCTS).map(([k,p])=>`${p.nome}: ${z.taxas[k]/100}% ao dia`).join('\n')}\n\n${Object.entries(z.coins).map(([k,c])=>`${k} • ${money(c.preco)} • ${c.suspenso?'Suspensa':'Ativa'}`).join('\n')}`),[R(B('v35_rates','Taxas de aplicações'),B('v35_fee','Taxa cripto'),B('v35_newcoin','Criar moeda')),R(B('v35_suspend','Suspender/reativar moeda'),B('v35_inspect','Consultar carteira')),R(B('staffrefresh','Voltar',ButtonStyle.Secondary))]);}
function staff35(i){if(!adm(i))throw Error('Exclusivo da administração.');}
function int35(s,min,max){if(!/^\d+$/.test(s)||!Number.isSafeInteger(+s)||+s<min||+s>max)throw Error(`Informe um número inteiro de ${min} a ${max}.`);return +s;}
function rate35(s,max=1000){const t=s.replace(',','.');if(!/^\d{1,2}(?:\.\d{1,2})?$/.test(t))throw Error('Informe a taxa percentual com até duas casas decimais.');const n=Math.round(Number(t)*100);if(n<0||n>max)throw Error('Taxa fora do limite.');return n;}
async function v35Button(i,k){if(k==='v35_center')return v35Center(i);if(k==='v35_fixed')return v35Fixed(i);if(k.startsWith('v35_fixedpage:'))return v35Fixed(i,+k.split(':')[1]);if(k==='v35_crypto')return v35Crypto(i);if(k.startsWith('v35_cryptopage:')||k.startsWith('v35_cryptorefresh:'))return v35Crypto(i,+k.split(':')[1]);if(k==='v35_cwallet')return v35CryptoWallet(i);if(k==='v35_chist')return v35History(i);if(k==='v35_salary')return salaryPanel(i);if(k==='v35_staff')return v35Staff(i);if(k==='v35_salaryadmin')return salaryPanel(i,true);if(k.startsWith('v35_spage:'))return salaryPanel(i,true,+k.split(':')[1]);
 if(k==='v35_apply'){const e=ensure(db.read()),z=v35(e);v35Account(e,i.user.id,true);return pick35(i,'v35_product','Escolha a aplicação','A taxa fica fixa na contratação.',Object.entries(PRODUCTS).map(([v,p])=>({label:p.nome,value:v,description:`${z.taxas[v]/100}% ao dia`})), 'v35_fixed');}
 if(k==='v35_redeem'){const e=ensure(db.read());v35Account(e,i.user.id,true);return i.showModal(M('v35_redeemform','Resgate de aplicação',[['codigo','Código da aplicação (INV-...)']]));}
 if(['v35_cb','v35_cs','v35_ct','v35_chart'].includes(k))return selectCoins(i,k.slice(4));
 if(k.startsWith('v35_yes:')||k.startsWith('v35_no:')){const yes=k.startsWith('v35_yes:'),key=k.split(':')[1],result=db.update(d=>{const e=ensure(d);return execute35(e,e.pendencias[key],i.user.id,yes);});if(!result)return u.reply(i,'Operação cancelada.');await u.reply(i,`✅ Operação concluída. Recibo: \`${result.tx.id}\`.`);await audit(i.client,result.tx.tipo,`${p38Mention(i.user.id)} • ${result.tx.id} • ${money(result.tx.valor)} • ${result.tx.moeda||result.tx.produto||''}`);if(result.other)await notify(i.client,result.other,`Você recebeu ${qtyText(result.tx.quantidade)} ${result.tx.moeda} de ${p38Mention(i.user.id)}. Recibo: ${result.tx.id}`);return true;}
 staff35(i);
 if(k==='v35_salaryrole')return reply(i,E('Configurar salário por cargo','Selecione um cargo do servidor. Informe R$ 0 para retirar a remuneração.'),[{type:1,components:[{type:6,custom_id:'eco:v35_rolepick',placeholder:'Selecione um cargo',min_values:1,max_values:1}]}]);
 if(k==='v35_salaryschedule')return i.showModal(M('v35_scheduleform','Agenda semanal (Brasília)',[['dia','0 domingo, 1 segunda ... 6 sábado'],['hora','Horário HH:MM']]));
 if(k==='v35_salarytoggle'){const active=db.update(d=>{const s=v35(ensure(d)).salarios;s.ativo=!s.ativo;if(s.ativo)s.inicio=week35(s)+WEEK_MS;return s.ativo;});await u.reply(i,active?'Folha ativada para o próximo ciclo.':'Folha suspensa.');await audit(i.client,'agenda salarial',`${p38Mention(i.user.id)} • ${active?'ativada':'suspensa'}`);return true;}
 if(k==='v35_salarymanual'||k==='v35_inspect')return reply(i,E(k==='v35_inspect'?'Consultar carteira':'Pagamento manual','Selecione um jogador cadastrado. O pagamento respeita o limite semanal.'),[new ActionRowBuilder().addComponents(new UserSelectMenuBuilder().setCustomId('eco:'+ (k==='v35_inspect'?'v35_inspectpick':'v35_manualpick')).setPlaceholder('Selecione um jogador'))]);
 if(k==='v35_salarylogs'){const e=ensure(db.read()),rs=e.movimentos.filter(x=>x.tipo==='salario_semanal').slice(-20).reverse();return reply(i,E('Histórico de salários',rs.map(x=>`${p38Mention(x.uid)} • ${money(x.valor)} • <@&${x.cargo}> • <t:${Math.floor(x.em/1000)}:d>`).join('\n')||'Nenhum pagamento.'),[R(B('v35_salaryadmin','Voltar'))]);}
 if(k==='v35_rates')return pick35(i,'v35_ratepick','Alterar taxa','Aplicações antigas mantêm a taxa contratada.',Object.entries(PRODUCTS).map(([k,p])=>({label:p.nome,value:k})), 'v35_staff');
 if(k==='v35_fee')return i.showModal(M('v35_feeform','Taxa de negociação cripto',[['taxa','Taxa em % (0 a 5)']]));
 if(k==='v35_newcoin')return i.showModal(M('v35_newcoinform','Criar moeda',[['ticker','Sigla (2 a 8 letras)'],['nome','Nome da moeda'],['preco','Preço inicial em R$'],['vol','Oscilação máxima % (0,01 a 8)']]));
 if(k==='v35_suspend'){const z=v35(ensure(db.read()));return pick35(i,'v35_suspendpick','Suspender ou reativar','A seleção alterna o estado do ativo.',Object.entries(z.coins).map(([k,c])=>({label:k,value:k,description:c.suspenso?'Suspensa':'Ativa'})), 'v35_staff');}
 if(k.startsWith('v35_manualpay:')){const uid=k.split(':')[1];await u.defer(i);const guild=await salaryGuild(i.client);if(guild.id!==i.guildId)throw Error('Servidor inválido.');const rr=await fetchSalaryMember(guild,uid);const result=db.update(d=>paySalary35(ensure(d),uid,rr,Date.now(),true));await baseUtil.respond(i,result.paid?`✅ ${money(result.paid.valor)} pagos. Recibo ${result.paid.recibo}.`:`Pagamento não efetuado: ${result.status}.`);if(result.paid)await salaryNotice(i.client,result.paid);return true;}
 throw Error('Ação indisponível.');}
async function v35Select(i,k,explicitTarget=null){const val=String(explicitTarget||i.values?.[0]||'');if(k==='v35_inspectpick'&&!explicitTarget)return p38StaffTargets(i,val,'inspect');if(k==='v35_product'){if(!PRODUCTS[val])throw Error('Produto inválido.');return i.showModal(M('v35_applyform:'+val,'Aplicar em '+PRODUCTS[val].nome,[['valor','Valor em R$'],...(val==='POUP'?[]:[['dias','Prazo: 7, 15, 30, 60 ou 90 dias']])]));}
 if(k.startsWith('v35_coin:')){const action=k.split(':')[1],e=ensure(db.read()),z=v35(e),c=z.coins[val];if(!c)throw Error('Moeda inválida.');v35Account(e,i.user.id,action!=='chart');if(action==='chart')return reply(i,E('Histórico de '+val,c.historico.slice(-20).reverse().map(x=>`<t:${Math.floor(x.em/1000)}:f> • ${money(x.preco)}`).join('\n')||'Sem histórico.'),[R(B('v35_crypto','Voltar'))]);if(!['cb','cs','ct'].includes(action)||c.suspenso)throw Error('Negociação indisponível.');return i.showModal(M('v35_coinform:'+action+':'+val,({cb:'Comprar ',cs:'Vender ',ct:'Transferir '})[action]+val,[['quantidade','Quantidade (até 6 casas decimais)'],...(action==='ct'?[['destino','Endereço CRIPTO-... ou chave PIX RP']]:[])]));}
 staff35(i);
 if(k==='v35_rolepick'){if(!/^\d{15,22}$/.test(val)||val===i.guildId||!i.guild?.roles.cache.has(val))throw Error('Cargo inválido.');return i.showModal(M('v35_roleform:'+val,'Definir salário semanal',[['valor','Valor em R$ (0 remove)']]));}
 if(k==='v35_ratepick'){if(!PRODUCTS[val])throw Error('Produto inválido.');return i.showModal(M('v35_rateform:'+val,'Taxa diária de aplicação',[['taxa','Taxa em % (0 a 2)']]));}
 if(k==='v35_suspendpick'){const suspended=db.update(d=>{const c=v35(ensure(d)).coins[val];if(!c)throw Error('Moeda inválida.');c.suspenso=!c.suspenso;c.ultima=Date.now();return c.suspenso;});await u.reply(i,`${val}: ${suspended?'suspensa':'reativada'}.`);await audit(i.client,'cripto suspensão',`${p38Mention(i.user.id)} • ${val} • ${suspended}`);return true;}
 if(k==='v35_manualpick'||k==='v35_inspectpick'){const e=ensure(db.read()),z=v35(e),a=v35Account(e,val);if(k==='v35_manualpick')return reply(i,E('Confirmar pagamento semanal',`Titular: ${cleanText(a.nome,80)}\nO cargo e salário serão verificados no momento do pagamento. Não será pago se já recebeu nesta semana.`),[R(B('v35_manualpay:'+val,'Confirmar pagamento',ButtonStyle.Success),B('v35_salaryadmin','Cancelar'))]);const p=v35Positions(e,val);await audit(i.client,'consulta administrativa de investimentos',`Staff ${p38Mention(i.user.id)} consultou ${p38Mention(val)}.`);return reply(i,E('Consulta administrativa de investimentos',`Titular: ${cleanText(a.nome,80)}\nAplicações: ${money(p.rf)}\nCriptomoedas: ${money(p.cr)}\n${Object.entries(holdings(z,val)).map(([k,w])=>`${k}: ${qtyText(w.q)}`).join('\n')}`),[R(B('v35_staff','Voltar'))]);}throw Error('Seleção inválida.');}
async function v35Modal(i,k){const e=ensure(db.read()),z=v35(e),parts=k.split(':');if(k.startsWith('v35_applyform:')){const a=v35Account(e,i.user.id,true),prod=parts[1],p=PRODUCTS[prod];if(!p)throw Error('Produto inválido.');const valor=cent(V(i,'valor')),dias=prod==='POUP'?0:int35(V(i,'dias'),7,90);if(!p.prazos.includes(dias))throw Error('Prazo inválido.');fixedValue({valor,dias,bps:z.taxas[prod],em:0},(dias||365)*DAY);if(available(a)<valor)throw Error('Saldo insuficiente.');return v35Confirm(i,{action:'apply',produto:prod,valor,dias,bps:z.taxas[prod],text:`${p.nome} • ${money(valor)} • ${z.taxas[prod]/100}% ao dia • ${dias||'liquidez diária'}${dias?' dias':''}`});}
 if(k==='v35_redeemform'){v35Account(e,i.user.id,true);const p=z.renda[V(i,'codigo').toUpperCase()];if(!p||p.uid!==i.user.id||p.status!=='ativa')throw Error('Aplicação não encontrada.');return v35Confirm(i,{action:'redeem',aplicacao:p.id,text:`Resgatar ${PRODUCTS[p.produto].nome} • ${money(!p.dias||Date.now()>=p.em+p.dias*DAY?fixedValue(p):p.valor)} (valor no momento da confirmação poderá variar).`});}
 if(k.startsWith('v35_coinform:')){const a=v35Account(e,i.user.id,true),[,action,moeda]=parts,c=z.coins[moeda],q=coinQty(V(i,'quantidade'));if(!c||c.suspenso||!['cb','cs','ct'].includes(action))throw Error('Ativo inválido.');const p={action,moeda,q,preco:c.preco,feeBps:z.fee};if(action!=='cb'&&(holdings(z,i.user.id)[moeda]?.q||0)<q)throw Error('Saldo de cripto insuficiente.');if(action==='ct'){const dest=V(i,'destino').toUpperCase(),target=Object.values(e.contas).find(x=>'CRIPTO-'+x.numero===dest||x.pix===dest);if(!target||p38Owner(target.uid)===p38Owner(i.user.id))throw Error('Destinatário inválido.');mustUnlocked(target);p.dest=target.uid;p.destConta=target.numero;p.text=`Transferir **${qtyText(q)} ${moeda}** para ${cleanText(target.nome,80)}.`;}else{const quote=cryptoQuote(z,c,action,q);if(action==='cb'&&available(a)<quote.total)throw Error('Saldo insuficiente.');p.text=`${action==='cb'?'Comprar':'Vender'} **${qtyText(q)} ${moeda}**\nCotação: ${money(c.preco)}\nTaxa: ${money(quote.fee)}\n${action==='cb'?'Débito':'Crédito'}: **${money(quote.total)}**`; }return v35Confirm(i,p);}
 staff35(i);let detail;
 if(k.startsWith('v35_roleform:')){const role=parts[1];if(role===i.guildId||!i.guild?.roles.cache.has(role))throw Error('Cargo indisponível.');const amount=/^0(?:[,.]0{1,2})?$/.test(V(i,'valor'))?0:cent(V(i,'valor'));db.update(d=>{const s=v35(ensure(d)).salarios;if(amount)s.cargos[role]={valor:amount};else delete s.cargos[role];});detail=`Cargo <@&${role}> • ${money(amount)} semanal`;}
 else if(k==='v35_scheduleform'){const dia=int35(V(i,'dia'),0,6),hora=V(i,'hora');if(!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(hora))throw Error('Horário inválido.');db.update(d=>{const s=v35(ensure(d)).salarios;s.dia=dia;s.hora=hora;s.alteradoEm=Date.now();s.inicio=week35(s)+WEEK_MS;});detail=`Agenda semanal: dia ${dia}, ${hora} (Brasília), próximo ciclo`;}
 else if(k.startsWith('v35_rateform:')){const prod=parts[1];if(!PRODUCTS[prod])throw Error('Produto inválido.');const rate=rate35(V(i,'taxa'),200);db.update(d=>{v35(ensure(d)).taxas[prod]=rate;});detail=`${prod}: ${rate/100}% ao dia para novas aplicações`;}
 else if(k==='v35_feeform'){const rate=rate35(V(i,'taxa'),500);db.update(d=>{v35(ensure(d)).fee=rate;});detail=`Taxa cripto: ${rate/100}%`;}
 else if(k==='v35_newcoinform'){const ticker=V(i,'ticker').toUpperCase(),nome=cleanText(V(i,'nome'),40),preco=cent(V(i,'preco')),vol=rate35(V(i,'vol'),800);if(!/^[A-Z]{2,8}$/.test(ticker)||!nome||!vol)throw Error('Dados inválidos.');db.update(d=>{const z=v35(ensure(d));if(Object.hasOwn(z.coins,ticker)||Object.keys(z.coins).length>=15)throw Error('Moeda existente ou limite de 15 moedas.');z.coins[ticker]={nome,preco,anterior:preco,vol,ultima:Date.now(),historico:[{em:Date.now(),preco}],suspenso:false};});detail=`Moeda ${ticker} criada a ${money(preco)}`;}
 else throw Error('Formulário inválido.');await u.reply(i,'✅ '+detail);await audit(i.client,'configuração V35',`${p38Mention(i.user.id)} • ${detail}`);return true;}
async function investmentsTick(client){const e=ensure(db.read()),now=Date.now(),z=e.v35;if(!z||Object.values(z.coins).some(c=>!c.suspenso&&now-c.ultima>=CR_TICK)||Object.values(z.renda).some(p=>p.status==='ativa'&&p.dias&&now>=p.em+p.dias*DAY&&e.contas[p.uid]?.numero===p.conta&&!locked(e.contas[p.uid]))||Object.values(e.pendencias).some(p=>p.status==='pendente'&&String(p.tipo).startsWith('v35_')&&p.expira<now)){const receipts=db.update(d=>{const e=ensure(d),z=v35(e,now),rs=[];for(const [ticker,c] of Object.entries(z.coins))if(!c.suspenso&&now-c.ultima>=CR_TICK){market43Crypto(c,now,crypto.randomInt,ticker);}for(const p of Object.values(z.renda)){if(p.status!=='ativa'||!p.dias||now<p.em+p.dias*DAY)continue;const a=e.contas[p.uid];if(!a||a.numero!==p.conta||locked(a))continue;const value=fixedValue(p,now);if(!Number.isSafeInteger(a.saldo+value))continue;rs.push(redeem35(e,z,p,a,now));}for(const p of Object.values(e.pendencias))if(p.status==='pendente'&&String(p.tipo).startsWith('v35_')&&p.expira<now)p.status='expirado';return rs;});for(const x of receipts){await audit(client,'vencimento de aplicação',`${p38Mention(x.uid)} • ${money(x.valor)} • ${x.id}`);await notify(client,x.uid,`Sua aplicação venceu e foi resgatada automaticamente: **${money(x.valor)}**. Recibo ${x.id}.`);}}await salaryTick(client);}
function close35(e,uid,summary,admin){const z=e.v35;if(!z)return;summary.aplicacoesRemovidas=0;summary.criptoRemovida=[];for(const p of activeFixed(z,uid)){p.status='cancelada_exclusao_conta';p.canceladoEm=Date.now();summary.aplicacoesRemovidas+=p.valor;ledger(e,'aplicacao_baixa',uid,0,{aplicacao:p.id,principal:p.valor,admin});}for(const [k,w] of Object.entries(holdings(z,uid)))if(w.q){summary.criptoRemovida.push({moeda:k,quantidade:w.q});ledger(e,'cripto_baixa',uid,0,{moeda:k,quantidade:w.q,admin});}delete z.wallets[uid];for(const p of Object.values(e.pendencias))if(String(p.tipo).startsWith('v35_')&&p.status==='pendente'&&(p.uid===uid||p.dest===uid))p.status='cancelado';}

// V37: jogos com créditos internos do RP, sem pagamentos externos ou resgate em valor real.
const CASINO_GAMES=Object.freeze({dice:['🎲','Dados'],cards:['🃏','Carta maior'],slots:['🎰','Caça-níquel'],roulette:['🎡','Roleta'],poker:['♠️','Poker de cinco cartas'],blackjack:['🃏','Blackjack']});
const CASINO_MIN=1000,CASINO_MAX=50000,CASINO_DAY=200000,CASINO_ROUNDS=20,CASINO_WAIT=15000,CASINO_HAND_TTL=180000;
function casinoState(d){const z=d.cassinoRecreativo??={aberto:true,jogadores:{}};z.jogadores??={};z.jogos??={};for(const k of Object.keys(CASINO_GAMES))z.jogos[k]??=true;return z;}
function casinoPlayer(z,uid){const p=z.jogadores[uid]??={partidas:0,historico:[]};p.historico??=[];p.partidas??=0;p.vitorias??=0;p.resultado??=0;p.ultima??=0;return p;}
function casinoAvailable(i,z){return Object.keys(CASINO_GAMES).filter(k=>z.jogos[k]);}
function casinoPanel(i){
 if(!i.guildId)throw Error('Utilize o comando no servidor.');
 const d=db.read(),z=casinoState(d),p=casinoPlayer(z,i.user.id),a=ensure(d).contas[i.user.id],active=p.mao&&a?.numero===p.mao.conta;
 const card=E('🎰 Royal Casino Gramado','-# Central de entretenimento • Gramado Brasil Roleplay',0xd4af37)
 .addFields({name:'💼 Minha conta',value:`**Saldo disponível:** \`${money(available(a))}\`\n**Partidas realizadas:** \`${p.partidas}\`\n**Situação:** ${z.aberto?'🟢 Aberto':'🔴 Fechado'}${!a?'\nAbra uma conta no Banrisul RP para participar.':locked(a)?'\nConta bloqueada: novas partidas indisponíveis.':''}`},
 {name:'🎮 Jogos',value:Object.entries(CASINO_GAMES).map(([k,[icon,name]])=>`${icon} **${name}** • ${z.jogos[k]?'Disponível':'Desativado'}`).join('\n')},
 {name:'📋 Participação',value:`Valor por rodada: ${money(CASINO_MIN)} a ${money(CASINO_MAX)}. Créditos exclusivos da economia do servidor, sem conversão externa.`}).setFooter({text:'Royal Casino • Painel privado'});
 const keys=casinoAvailable(i,z),rows=[];
 if(z.aberto&&a&&!locked(a)&&!active)for(let j=0;j<keys.length;j+=3)rows.push(R(...keys.slice(j,j+3).map(k=>B('casino_'+k,CASINO_GAMES[k][1],ButtonStyle.Secondary).setEmoji(CASINO_GAMES[k][0]))));
 if(active)rows.push(R(B('casino_resume','Continuar blackjack',ButtonStyle.Primary).setEmoji('🃏')));
 rows.push(R(B('casino_hist','Histórico',ButtonStyle.Secondary),B('casino_rules','Regras',ButtonStyle.Secondary),B('casino_refresh','Atualizar',ButtonStyle.Secondary)));
 return reply(i,card,rows);
}
function casinoAdmin(i){if(!adm(i))throw Error('Exclusivo da administração.');const z=casinoState(db.read());return reply(i,E('🎰 Gerenciar cassino',`**Situação:** ${z.aberto?'Aberto':'Fechado'}\n**Participantes:** \`${Object.keys(z.jogadores).length}\`\n\n${Object.entries(CASINO_GAMES).map(([k,[icon,name]])=>`${icon} ${name}: ${z.jogos[k]?'Ativo':'Desativado'}`).join('\n')}\n-# Limites por jogador: ${money(CASINO_DAY)} e ${CASINO_ROUNDS} partidas por dia.`,0xd4af37),[R(B(z.aberto?'casino_close':'casino_open',z.aberto?'Fechar cassino':'Abrir cassino',z.aberto?ButtonStyle.Danger:ButtonStyle.Success)),...['dice,cards,slots','roulette,poker,blackjack'].map(group=>R(...group.split(',').map(k=>B('casino_toggle:'+k,CASINO_GAMES[k][1],z.jogos[k]?ButtonStyle.Success:ButtonStyle.Danger).setEmoji(CASINO_GAMES[k][0])))),R(B('staffrefresh','Voltar',ButtonStyle.Secondary))]);}
function casinoRules(i){return reply(i,E('📖 Regras do cassino',`Os valores são créditos internos do RP, sem valor fora do servidor. Não há compras de créditos com dinheiro real, Robux, empréstimos ou resgate externo.\n\n**Limites**\nPor rodada: ${money(CASINO_MIN)} a ${money(CASINO_MAX)}\nPor dia: ${money(CASINO_DAY)} em entradas e ${CASINO_ROUNDS} partidas.\n\n**Jogos**\nDados e carta maior: disputa contra a casa, empate devolve a entrada.\nCaça-níquel: três símbolos iguais recebem 5x; um par devolve a entrada.\nRoleta: escolha vermelho, preto ou número de 0 a 36.\nPoker: mão de cinco cartas contra a casa, sem trocas.\nBlackjack: compre cartas ou pare; a casa compra até 17. Blackjack natural vence uma mão comum de 21.\n\nOs resultados são aleatórios. Nenhum jogo garante retorno.`,0xd4af37),[R(B('casino_refresh','Voltar',ButtonStyle.Secondary))]);}
function casinoDay(p,now){const day=minuteOfDayBrasilia(new Date(now)).day;if(p.dia!==day){p.dia=day;p.entradasDia=0;p.rodadasDia=0;}return p;}
function casinoDeck(){const a=[];for(const s of ['♠','♥','♣','♦'])for(let r=2;r<=14;r++)a.push({r,s});for(let j=a.length-1;j>0;j--){const k=crypto.randomInt(j+1);[a[j],a[k]]=[a[k],a[j]];}return a;}
function casinoCard(c){return ({11:'J',12:'Q',13:'K',14:'A'}[c.r]||String(c.r))+c.s;}
function casinoCards(a){return a.map(casinoCard).join('  ');}
function casinoCompare(a,b){return a>b?1:a<b?-1:0;}
function casinoPokerRank(cards){const ranks=cards.map(c=>c.r).sort((a,b)=>b-a),counts={};for(const n of ranks)counts[n]=(counts[n]||0)+1;const groups=Object.entries(counts).map(([r,n])=>[+r,n]).sort((a,b)=>b[1]-a[1]||b[0]-a[0]);const flush=cards.every(c=>c.s===cards[0].s),unique=[...new Set(ranks)];const straight=unique.length===5?(unique[0]-unique[4]===4?unique[0]:unique.join(',')==='14,5,4,3,2'?5:0):0;const keys=groups.map(g=>g[0]);if(flush&&straight)return [8,straight];if(groups[0][1]===4)return [7,...keys];if(groups[0][1]===3&&groups[1][1]===2)return [6,...keys];if(flush)return [5,...ranks];if(straight)return [4,straight];if(groups[0][1]===3)return [3,...keys];if(groups[0][1]===2&&groups[1][1]===2)return [2,...keys];if(groups[0][1]===2)return [1,...keys];return [0,...ranks];}
function casinoRankCompare(a,b){for(let j=0;j<Math.max(a.length,b.length);j++){const c=casinoCompare(a[j]||0,b[j]||0);if(c)return c;}return 0;}
const CASINO_HAND_NAMES=['Carta alta','Um par','Dois pares','Trinca','Sequência','Flush','Full house','Quadra','Straight flush'];
function casinoBJValue(cards){let sum=0,aces=0;for(const c of cards){sum+=c.r===14?11:Math.min(10,c.r);if(c.r===14)aces++;}while(sum>21&&aces){sum-=10;aces--;}return sum;}
function casinoPayout(bet,cmp){return cmp>0?bet*2:cmp===0?bet:0;}
function casinoResult(game,bet,choice){
 let premio=0,resultado='';
 if(game==='dice'){const a=[crypto.randomInt(1,7),crypto.randomInt(1,7)],b=[crypto.randomInt(1,7),crypto.randomInt(1,7)];const x=a[0]+a[1],y=b[0]+b[1];premio=casinoPayout(bet,casinoCompare(x,y));resultado=`Você: ${a.join(' + ')} = ${x}\nCasa: ${b.join(' + ')} = ${y}`;}
 else if(game==='cards'){const deck=casinoDeck(),a=deck.pop(),b=deck.pop();premio=casinoPayout(bet,casinoCompare(a.r,b.r));resultado=`Sua carta: ${casinoCard(a)}\nCarta da casa: ${casinoCard(b)}`;}
 else if(game==='slots'){const pool=['🍒','🍋','🍀','💎','⭐'],a=Array.from({length:3},()=>pool[crypto.randomInt(pool.length)]),n=new Set(a).size;premio=n===1?bet*5:n===2?bet:0;resultado=a.join('  ');}
 else if(game==='roulette'){const n=crypto.randomInt(37),red=[1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36],color=n===0?'verde':red.includes(n)?'vermelho':'preto';premio=/^\d+$/.test(choice)?(+choice===n?bet*36:0):choice===color?bet*2:0;resultado=`Escolha: ${choice}\nResultado: ${n} • ${color}`;}
 else if(game==='poker'){const deck=casinoDeck(),a=deck.splice(0,5),b=deck.splice(0,5),ra=casinoPokerRank(a),rb=casinoPokerRank(b);premio=casinoPayout(bet,casinoRankCompare(ra,rb));resultado=`Você: ${casinoCards(a)} • ${CASINO_HAND_NAMES[ra[0]]}\nCasa: ${casinoCards(b)} • ${CASINO_HAND_NAMES[rb[0]]}`;}
 else throw Error('Jogo inválido.');return {premio,resultado};
}
function casinoBegin(d,uid,game,bet,choice,interaction,now=Date.now()){
 if(!Object.hasOwn(CASINO_GAMES,game)||!Number.isSafeInteger(bet)||bet<CASINO_MIN||bet>CASINO_MAX)throw Error('Entrada inválida.');
 if(game==='roulette'&&!['vermelho','preto'].includes(choice)&&! /^(?:[0-9]|[12][0-9]|3[0-6])$/.test(choice))throw Error('Escolha vermelho, preto ou um número entre 0 e 36.');
 const z=casinoState(d),e=ensure(d),a=v35Account(e,uid,true),p=casinoDay(casinoPlayer(z,uid),now);
 if(!z.aberto||!z.jogos[game])throw Error('Jogo indisponível.');
 if(p.mao&&p.mao.conta!==a.numero)delete p.mao;
 if(p.mao)throw Error('Conclua a partida de blackjack antes de iniciar outra.');
 if(p.historico.some(x=>x.interaction===interaction))throw Error('Esta rodada já foi processada.');
 if(now-p.ultima<CASINO_WAIT)throw Error('Aguarde o intervalo entre partidas.');
 if((p.rodadasDia||0)>=CASINO_ROUNDS||(p.entradasDia||0)+bet>CASINO_DAY)throw Error('Limite diário de participação atingido.');
 // Valida o maior retorno possível antes de debitar, para evitar saldo fora do limite.
 if(!Number.isSafeInteger(a.saldo+bet*36))throw Error('Limite de saldo excedido.');
 spend35(a,bet);p.ultima=now;p.rodadasDia=(p.rodadasDia||0)+1;p.entradasDia=(p.entradasDia||0)+bet;
 const tx=ledger(e,'cassino_entrada',uid,-bet,{jogo:game,conta:a.numero,interaction});
 const round={id:tx.id,game,bet,conta:a.numero,interaction,em:now};
 if(game==='blackjack'){const deck=casinoDeck();round.deck=deck;round.player=[deck.pop(),deck.pop()];round.dealer=[deck.pop(),deck.pop()];round.rev=0;round.expira=now+CASINO_HAND_TTL;p.mao=round;if(casinoBJValue(round.player)===21||casinoBJValue(round.dealer)===21)return casinoSettleBJ(d,uid,round);return {hand:round,saldo:a.saldo};}
 return casinoFinish(d,uid,round,casinoResult(game,bet,choice));
}
function casinoFinish(d,uid,r,result){const e=ensure(d),a=e.contas[uid],p=casinoPlayer(casinoState(d),uid);if(!a||a.numero!==r.conta){delete p.mao;return {cancelled:true};}const premio=result.premio;if(!Number.isSafeInteger(premio)||premio<0||!Number.isSafeInteger(a.saldo+premio))throw Error('Resultado inválido.');if(premio){addCash(a,premio);ledger(e,'cassino_retorno',uid,premio,{jogo:r.game,rodada:r.id,conta:r.conta});}const x={id:r.id,interaction:r.interaction,jogo:CASINO_GAMES[r.game][1],resultado:result.resultado,entrada:r.bet,premio,em:Date.now()};p.partidas++;if(premio>r.bet)p.vitorias++;p.historico.push(x);p.historico=p.historico.slice(-50);delete p.mao;return {...x,saldo:a.saldo};}
function casinoSettleBJ(d,uid,r){const x=casinoBJValue(r.player),pn=r.player.length===2&&x===21,dn=r.dealer.length===2&&casinoBJValue(r.dealer)===21;if(!pn&&!dn)while(x<=21&&casinoBJValue(r.dealer)<17)r.dealer.push(r.deck.pop());const y=casinoBJValue(r.dealer),cmp=pn||dn?casinoCompare(Number(pn),Number(dn)):x>21?-1:y>21?1:casinoCompare(x,y);return casinoFinish(d,uid,r,{premio:casinoPayout(r.bet,cmp),resultado:`Você: ${casinoCards(r.player)} (${x})\nCasa: ${casinoCards(r.dealer)} (${y})`});}
function casinoMove(d,uid,roundId,rev,hit,now=Date.now()){const z=casinoState(d),p=casinoPlayer(z,uid),r=p.mao;if(!r||r.id!==roundId||r.rev!==rev)throw Error('Partida já encerrada ou painel desatualizado.');if(ensure(d).contas[uid]?.numero!==r.conta){delete p.mao;return {cancelled:true};}if(now>=r.expira||!hit||locked(ensure(d).contas[uid]))return casinoSettleBJ(d,uid,r);r.player.push(r.deck.pop());r.rev++;if(casinoBJValue(r.player)>=21)return casinoSettleBJ(d,uid,r);return {hand:r,saldo:ensure(d).contas[uid].saldo};}
function casinoHandPanel(i,r){return reply(i,E('🃏 Blackjack',`**Entrada:** ${money(r.bet)}\n**Sua mão:** ${casinoCards(r.player)} (${casinoBJValue(r.player)})\n**Casa:** ${casinoCard(r.dealer[0])}  🂠\n\nEscolha comprar uma carta ou parar. Se o prazo terminar, a mão será encerrada automaticamente.`,0xd4af37),[R(B(`casino_hit:${r.id}:${r.rev}`,'Comprar carta',ButtonStyle.Primary).setEmoji('🃏'),B(`casino_stand:${r.id}:${r.rev}`,'Parar',ButtonStyle.Secondary).setEmoji('✋'))]);}
async function casinoShowResult(i,r){if(r.cancelled)return reply(i,E('Partida encerrada','A conta original foi removida.',0xd4af37));if(r.hand)return casinoHandPanel(i,r.hand);const response=await reply(i,E('🎮 Resultado • '+r.jogo,r.resultado,0xd4af37).addFields({name:'📋 Resultado financeiro',value:`**Entrada:** ${money(r.entrada)}\n**Retorno:** ${money(r.premio)}\n**Resultado líquido:** ${money(r.premio-r.entrada)}\n**Saldo atual:** ${money(r.saldo)}\n**Recibo:** \`${r.id}\``}),[R(B('casino_refresh','Voltar ao cassino',ButtonStyle.Secondary))]);await audit(i.client,'cassino rodada',`${p38Mention(i.user.id)} • ${r.id} • ${r.jogo} • Entrada ${money(r.entrada)} • Retorno ${money(r.premio)}`);return response;}
async function casinoButton(i,k){
 if(!i.guildId)throw Error('Utilize o comando no servidor.');
 if(k==='casino_refresh')return casinoPanel(i);
 if(k==='casino_rules')return casinoRules(i);
 if(k==='casino_admin')return casinoAdmin(i);
 if(k==='casino_open'||k==='casino_close'||k.startsWith('casino_toggle:')){if(!adm(i))throw Error('Exclusivo da administração.');const detail=db.update(d=>{const z=casinoState(d);if(k.startsWith('casino_toggle:')){const g=k.split(':')[1];if(!Object.hasOwn(CASINO_GAMES,g))throw Error('Jogo inválido.');z.jogos[g]=!z.jogos[g];return CASINO_GAMES[g][1]+': '+(z.jogos[g]?'Ativo':'Desativado');}z.aberto=k==='casino_open';return z.aberto?'Aberto':'Fechado';});await audit(i.client,'cassino configuração',`${p38Mention(i.user.id)} • ${detail}`);return casinoAdmin(i);}
 if(k==='casino_hist'){const z=casinoState(db.read()),p=z.jogadores[i.user.id];return reply(i,E('📜 Histórico do cassino',p?.historico?.slice(-10).reverse().map(x=>`**${x.jogo}** • <t:${Math.floor(x.em/1000)}:f>\n${x.resultado}${x.entrada!=null?'\nEntrada: '+money(x.entrada)+' • Retorno: '+money(x.premio):'\nPartida anterior à V37'}`).join('\n\n')||'Nenhuma partida registrada.',0xd4af37),[R(B('casino_refresh','Voltar',ButtonStyle.Secondary))]);}
 if(k==='casino_resume'){const d=db.read(),r=casinoState(d).jogadores[i.user.id]?.mao;if(!r||ensure(d).contas[i.user.id]?.numero!==r.conta)return casinoPanel(i);if(Date.now()>=r.expira)return casinoShowResult(i,db.update(d=>casinoMove(d,i.user.id,r.id,r.rev,false)));return casinoHandPanel(i,r);}
 if(k.startsWith('casino_hit:')||k.startsWith('casino_stand:')){const [action,rid,rev]=k.split(':');return casinoShowResult(i,db.update(d=>casinoMove(d,i.user.id,rid,Number(rev),action==='casino_hit')));}
 const game=k.slice(7);if(!Object.hasOwn(CASINO_GAMES,game))throw Error('Ação inválida.');const d=db.read(),z=casinoState(d);v35Account(ensure(d),i.user.id,true);if(!z.aberto||!z.jogos[game])throw Error('Jogo indisponível.');return i.showModal(M('casino_form:'+game,CASINO_GAMES[game][1],[['valor','Entrada em créditos RP (R$ 10 a 500)'],...(game==='roulette'?[['escolha','Vermelho, preto ou número 0 a 36']]:[])]));
}
async function casinoModal(i,k){if(!i.guildId||!k.startsWith('casino_form:'))throw Error('Formulário inválido.');const game=k.split(':')[1],bet=cent(V(i,'valor')),choice=game==='roulette'?V(i,'escolha').toLowerCase():'';const r=db.update(d=>casinoBegin(d,i.user.id,game,bet,choice,i.id));return casinoShowResult(i,r);}
async function casinoTick(client){const snapshot=db.read(),z=snapshot.cassinoRecreativo;if(!z?.jogadores||!Object.values(z.jogadores).some(p=>p.mao&&Date.now()>=p.mao.expira))return;const result=db.update(d=>{const rs=[];for(const [uid,p] of Object.entries(casinoState(d).jogadores)){const r=p.mao;if(!r||Date.now()<r.expira)continue;const out=casinoMove(d,uid,r.id,r.rev,false);if(!out.cancelled)rs.push({uid,...out});}return rs;});for(const r of result){await audit(client,'cassino blackjack encerrado',`${p38Mention(r.uid)} • ${r.id} • Entrada ${money(r.entrada)} • Retorno ${money(r.premio)}`);await notify(client,r.uid,`Sua partida de blackjack foi encerrada por prazo. Retorno: ${money(r.premio)} • Recibo ${r.id}.`);}}
function config(){return C;}
module.exports={command,button,select,modalHandler,tick,investmentsTick,casinoTick,config,adm,judge,fac,investigator,cent,rank43Rows,market43Move,market43Bvg,market43Crypto,investigationPanel:(i)=>policeFinancePanel(i)};
};

// =============================================================
// SEÇÃO INTERNA: SISTEMA DISCIPLINAR GBRP
// Integrado ao bot único. NÃO cria ou gerencia tickets.
// =============================================================
__embeddedFactories['disciplina'] = function (module, exports, require) {
'use strict';
const crypto = require('node:crypto');
const { SlashCommandBuilder, EmbedBuilder, ActionRowBuilder, StringSelectMenuBuilder,
  ButtonBuilder, ButtonStyle, MessageFlags, PermissionFlagsBits, UserSelectMenuBuilder } = require('discord.js');
const db = require('./store'), u = require('./util');
const C = Object.freeze({
  suspenso:'1531872121561681950', publico:'1529707527049187410', auditoria:'1575802237198925845',
  // IDs confirmados pela administração GBRP em 27/11/2026.
  // Advertências verbais e escritas vão ao canal de ADV.
  // Suspensões e banimentos (apenas registro) vão ao canal disciplinar de banimentos.
  advertencias:'1529707527049187410',
  banimentos:'1529707868129984522',
  // Apenas UM cargo marcador, correspondente ao total de advertências escritas ativas.
  advRoles:['1531415654484152341','1531415634875908147','1531415597567447190','1531415253756280966'],
  emoji:'<:discord:1529711367114850416>',
  cargos:[
    {id:'1517622790620975285',nome:'Fundador',acoes:['verbal','escrita','suspensao','banimento'],gestao:true,encerrar:true},
    {id:'1530234859812032532',nome:'Cofundador',acoes:['verbal','escrita','suspensao','banimento'],gestao:true,encerrar:true},
    {id:'1529614704891138129',nome:'Conselho Administrativo',acoes:['verbal','escrita','suspensao','banimento'],gestao:true,encerrar:true},
    {id:'1529986893121454211',nome:'Diretor',acoes:['verbal','escrita','suspensao','banimento'],gestao:true,encerrar:true},
    {id:'1570077425440923699',nome:'Vice-diretor',acoes:['verbal','escrita','suspensao'],gestao:false,encerrar:false},
    {id:'1529987798470492160',nome:'Coordenador',acoes:['verbal','escrita','suspensao'],gestao:false,encerrar:false},
    {id:'1530234582639841330',nome:'Supervisor de Administração',acoes:['verbal','escrita','suspensao'],gestao:false,encerrar:false},
    {id:'1530234372370993355',nome:'Supervisor Aprendiz',acoes:['verbal','escrita'],gestao:false,encerrar:false},
    {id:'1518606544348909710',nome:'Gerente de Moderação',acoes:['verbal','escrita','suspensao'],gestao:false,encerrar:false},
    {id:'1529658692004479127',nome:'Moderador',acoes:['verbal','escrita'],gestao:false,encerrar:false},
    {id:'1529614749082456104',nome:'Moderador Estagiário',acoes:['verbal'],gestao:false,encerrar:false},
    {id:'1570076982635667476',nome:'Moderador Teste',acoes:['verbal'],gestao:false,encerrar:false}
  ]
});
const TIPOS = Object.freeze({ verbal:'Advertência verbal', escrita:'Advertência escrita', suspensao:'Suspensão', banimento:'Banimento permanente' });
// Apenas para leitura dos registros antigos, nunca oferecido para novas punições.
const TIPOS_HISTORICOS={...TIPOS,expulsao:'Expulsão temporária (legado)'};
const TIPOS_EMOJI = {verbal:'🟡',escrita:'🟠',suspensao:'⏳',expulsao:'🚫',banimento:'⛔'};
const EP=MessageFlags.Ephemeral;
function ensure(d){
  d.disciplina??={};const p=d.disciplina;
  p.proximoId??=0;p.registros??={};p.rascunhos??={};p.logsPendentes??=[];
  if(!Number.isSafeInteger(p.proximoId)||p.proximoId<0||!p.registros||typeof p.registros!=='object'||Array.isArray(p.registros)||!p.rascunhos||typeof p.rascunhos!=='object'||Array.isArray(p.rascunhos)||!Array.isArray(p.logsPendentes))throw Error('Dados disciplinares inválidos; registros preservados.');
  return p;
}
function memberRoles(i){const x=i.member?.roles;return x?.cache?[...x.cache.keys()]:Array.isArray(x)?x:Array.isArray(x?.roles)?x.roles:[];}
function minhasRegras(i){return C.cargos.filter(c=>memberRoles(i).includes(c.id));}
function pode(i,tipo){return !!i.guildId&&minhasRegras(i).some(c=>!tipo||c.acoes.includes(tipo));}
function gestor(i){return !!i.guildId&&minhasRegras(i).some(c=>c.gestao);}
function encerra(i){return !!i.guildId&&minhasRegras(i).some(c=>c.encerrar);}
function cargoNome(i){return minhasRegras(i)[0]?.nome||'Não autorizado';}
function safe(s,n=750){return String(s??'').replace(/@/g,'＠').replace(/<(?=[@#])/g,'＜').slice(0,n);}
function date(t){return new Date(t).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'});}
// Registros anteriores à V29 representam uma única advertência escrita.
function quantidadeAdv(r){return r.tipo==='escrita'?(Number.isSafeInteger(r.quantidade)&&r.quantidade>=1&&r.quantidade<=4?r.quantidade:1):0;}
function totalAdvs(d,uid){return recordsFor(d,uid).filter(r=>r.tipo==='escrita'&&r.estado==='ativa'&&!r.revogada&&!r.arquivada).reduce((n,r)=>n+quantidadeAdv(r),0);}
function validarQuantidade(tipo,valor){
  if(tipo!=='escrita'){if(valor!=null)throw Error('A quantidade só se aplica à advertência escrita.');return null;}
  const n=valor??1;if(!Number.isSafeInteger(n)||n<1||n>4)throw Error('Escolha de 1 a 4 advertências escritas.');return n;
}
function calcularTotal(d,uid,n){const atual=totalAdvs(d,uid);if(atual+n>4)throw Error(`O jogador já possui ${atual}/4 advertências escritas ativas. Não é possível adicionar ${n}; limite de 4.`);return atual+n;}
function detalhesAdv(r){return `**Quantidade aplicada:** ${quantidadeAdv(r)}\n**Total na aplicação:** ${r.advNumero??'Não registrado'}/4`;}
function canalPorTipo(tipo){return ['verbal','escrita'].includes(tipo)?C.advertencias:C.banimentos;}
function idsAdvProntos(){return C.advRoles.every(id=>/^\d{17,22}$/.test(id));}
// Sincroniza o marcador 1ª/2ª/3ª/4ª advertência, quando os IDs forem configurados.
// Não modifica a ficha se a atribuição do cargo falhar; o erro será auditado.
async function atualizarCargoAdv(i,uid){
  const n=Math.min(4,totalAdvs(db.read(),uid));
  if(!idsAdvProntos())return {ok:false,motivo:'Os quatro IDs dos cargos de advertência ainda não foram configurados.'};
  const guild=i.guild;if(!guild)return {ok:false,motivo:'Servidor indisponível.'};
  const target=await guild.members.fetch(uid).catch(()=>null);
  if(!target)return {ok:false,motivo:'Membro não está no servidor; a ficha foi atualizada.'};
  const bot=await guild.members.fetchMe();
  if(!bot.permissions.has(PermissionFlagsBits.ManageRoles))return {ok:false,motivo:'Bot sem Gerenciar Cargos.'};
  const roles=[];
  for(const id of C.advRoles){const role=await guild.roles.fetch(id).catch(()=>null);
    if(!role||bot.roles.highest.position<=role.position)return {ok:false,motivo:'Cargo de advertência inexistente ou acima do cargo do bot: '+id};
    roles.push(role);
  }
  const desired=n>0?C.advRoles[n-1]:null;
  // Adiciona o marcador novo antes de remover o anterior, para não perder o cargo numa falha.
  if(desired&&!target.roles.cache.has(desired))await target.roles.add(desired,'GBRP: '+n+'ª advertência escrita ativa');
  for(const id of C.advRoles)if(id!==desired&&target.roles.cache.has(id))await target.roles.remove(id,'GBRP: atualização da ficha disciplinar');
  return {ok:true,motivo:n+' de 4 advertências escritas ativas'};
}
async function syncAdvAudit(i,uid){
  try{const out=await atualizarCargoAdv(i,uid);if(!out.ok){db.update(d=>logEntry(d,'Cargo de advertência pendente',{id:'ADV',alvo:uid,responsavel:i.user.id},out.motivo));}return out;}
  catch(e){db.update(d=>logEntry(d,'Falha ao sincronizar cargo de advertência',{id:'ADV',alvo:uid,responsavel:i.user.id},e.message));return {ok:false,motivo:e.message};}
}
function status(r){if(r.revogada)return 'Revogada';if(r.arquivada)return 'Arquivada';if(r.encerradaEm)return 'Cumprida';if(r.estado==='erro')return 'Falha na aplicação';if(r.estado==='preparando')return 'Em processamento';return 'Ativa';}
function parsePrazo(txt,tipo){
  if(tipo!=='suspensao')return {descricao:null,duracaoMs:0};
  const match=String(txt||'').trim().toLowerCase().match(/^(\d{1,4})\s*(h|hora|horas|d|dia|dias)$/);
  if(!match)throw Error('Para suspensão, informe duração como "12 horas" ou "3 dias".');
  const numero=Number(match[1]),emDias=['d','dia','dias'].includes(match[2]);
  if(!numero||numero*(emDias?24:1)>8760)throw Error('A duração deve ser de 1 hora até 365 dias.');
  return {descricao:`${numero} ${emDias?(numero===1?'dia':'dias'):(numero===1?'hora':'horas')}`,duracaoMs:numero*(emDias?86400000:3600000)};
}
const evLocal=x=>/^arquivo:[a-f0-9]{32}\.(png|jpg|gif|webp|mp4|mov|webm)$/.test(String(x));
const evName=x=>x.slice(8);
function evFiles(record) {
  return (record.evidencias||[]).filter(evLocal).flatMap(ref => {
    const attachment = db.readAttachment('prova:' + evName(ref));
    return attachment ? [{ attachment, name: evName(ref) }] : [];
  });
}
async function evUpload(i){
 const files=u.uploaded(i,'provas');if(!files.length||files.length>8)throw Error('Anexe de 1 a 8 imagens ou vídeos.');
 if(files.reduce((sum,a)=>sum+a.size,0)>8*1024*1024)throw Error('As provas juntas devem ter até 8 MB.');
 const saved=[];try{for(const a of files){
  const b=await u.downloadUpload(a);let ext=u.detectImage(b);
  if(!ext&&b.length>=12&&b.subarray(4,8).toString()==='ftyp')ext=/\.mov$/i.test(a.name||'')?'.mov':'.mp4';
  if(!ext&&b.subarray(0,4).equals(Buffer.from('1a45dfa3','hex')))ext='.webm';
  if(!ext)throw Error('Anexe imagens PNG/JPG/GIF/WEBP ou vídeos MP4/MOV/WEBM.');
  const name=crypto.randomBytes(16).toString('hex')+ext;
  db.saveAttachment('prova:'+name,b);
  saved.push('arquivo:'+name);
 }return saved;}catch(e){for(const x of saved)db.removeAttachment('prova:'+evName(x));throw e;}
}
function provasFrom(raw){
  const textos=String(raw||'').split(/[\s\n]+/).map(x=>x.trim()).filter(Boolean);
  if(!textos.length||textos.length>8)throw Error('Adicione de 1 a 8 links de evidências (prints, vídeos ou logs), um por linha.');
  let soma=0;const links=textos.map(x=>{
    if(x.length>500||/[<>`\[\]]/.test(x))throw Error('Uma evidência possui formato de link inválido.');
    let v;try{v=new URL(x);}catch{throw Error('As evidências devem ser links completos começando por https://');}
    if(!['http:','https:'].includes(v.protocol)||!v.hostname||v.username||v.password)throw Error('Evidência inválida: use somente endereços HTTP(S) públicos ou do Discord.');
    soma+=v.href.length;return v.href;
  });
  if(soma>2300)throw Error('Links muito longos. Envie menos links ou use URLs mais curtas.');
  return [...new Set(links)];
}
function provasLabel(links){
  let hasPrint=false,hasVideo=false,hasLog=false;
  for(const link of links){const s=link.toLowerCase();
    if(/\.(png|jpe?g|webp|gif)(?:[?#]|$)/.test(s)||s.includes('imgur.com/')||s.includes('cdn.discordapp.com/attachments/'))hasPrint=true;
    if(/\.(mp4|mov|webm)(?:[?#]|$)/.test(s)||/(youtube\.com|youtu\.be|medal\.tv|streamable\.com|tiktok\.com)/.test(s))hasVideo=true;
    if(/discord(?:app)?\.com\/channels\//.test(s)||/\.(txt|log)(?:[?#]|$)/.test(s))hasLog=true;
  }
  return `> **🖼️ [${hasPrint?'✓':' '}] Print(s)**\n> **🎥 [${hasVideo?'✓':' '}] Vídeo(s)**\n> **🔗 [${hasLog?'✓':' '}] Log(s)**`;
}
function relatorio(r){
  const name=TIPOS_HISTORICOS[r.tipo]||r.tipo;
  const isAdv=['verbal','escrita'].includes(r.tipo);
  const title=`${TIPOS_EMOJI[r.tipo]||'⚖️'} RELATÓRIO DE ${isAdv?'ADVERTÊNCIA':r.tipo==='suspensao'?'SUSPENSÃO':r.tipo==='expulsao'?'EXPULSÃO':'BANIMENTO'}`;
  const duration=r.tipo==='suspensao'?`\n> **⏳ Duração:** ${safe(r.duracao||'Não informada',70)}`:'';
  const advert=r.tipo==='escrita'?`\n> **📋 Quantidade aplicada:** ${quantidadeAdv(r)}\n> **📊 Total na aplicação:** ${r.advNumero?r.advNumero+'/4':'Não registrado'}`:'';
  const gravidadeLegada=r.gravidade?`\n> **⚖️ Gravidade (registro antigo):** ${safe(r.gravidade,50)}`:'';
  const execManual=r.tipo==='banimento'?`\n> **🛡️ Execução no Discord:** Manual pela moderação (o bot apenas registra)`:'';
  const description=`### 📝 FICHA DO INFRATOR\n> **${C.emoji} Usuário infrator:** ${p38Mention(r.alvo)}\n> **🛑 Infração:** ${safe(r.motivo,700)}\n\n`+
    `### 📑 TIPO DA ADVERTÊNCIA\n> **🧬 Gênero da punição:** ${name}${duration}${gravidadeLegada}${advert}${execManual}\n> **📌 Situação:** ${status(r)}\n\n`+
    `### 👮 RESPONSÁVEL PELA ADVERTÊNCIA\n> **${C.emoji} Nome:** ${p38Mention(r.responsavel)}\n> **💼 Cargo:** ${safe(r.cargo,80)}\n\n`+
    `### 📎 EVIDÊNCIAS\n${provasLabel(r.evidencias)}`;
  const color={verbal:0xf1c40f,escrita:0xe67e22,suspensao:0xf39c12,expulsao:0xc0392b,banimento:0x922b21}[r.tipo]||0x5865f2;
  const embed=new EmbedBuilder().setTitle(title).setColor(color).setDescription(description)
    .setFooter({text:`Gramado Brasil Roleplay • ${r.id} • ${date(r.criadoEm)}`});
  for(const [idx,url] of r.evidencias.entries())if(!evLocal(url))embed.addFields({name:`📎 Evidência ${idx+1}`,value:`[Abrir comprovante](${url})`});
  embed.addFields({name:'📌 Aviso Importante!',value:'As regras da comunidade existem para manter um ambiente seguro, organizado e respeitoso para todos. O descumprimento delas poderá resultar em punições.'});
  embed.addFields({name:'⚠️ É importante lembrar:',value:'As medidas disciplinares aplicadas pela equipe têm como objetivo corrigir comportamentos inadequados, orientar os membros e evitar novos problemas. Caso discorde da punição, utilize o ticket de **Revisão de Punição** que já existe no servidor.'});
  return embed;
}

function resumo(r){return `${TIPOS_HISTORICOS[r.tipo]||r.tipo} • ${r.id}\n**Situação:** ${status(r)}\n**Motivo:** ${safe(r.motivo,200)}\n**Responsável:** ${p38Mention(r.responsavel)} • <t:${Math.floor(r.criadoEm/1000)}:f>`;}
function logEntry(d,titulo,r,extra=''){
  ensure(d).logsPendentes.push({id:crypto.randomUUID(),titulo,registro:r.id,alvo:r.alvo,responsavel:r.responsavel,quando:Date.now(),texto:String(extra||'').slice(0,1600)});
}
async function flushLogs(client,max=10){
  const items=ensure(db.read()).logsPendentes.slice(0,max);
  for(const item of items){try{
    const ch=await u.channel(client,C.auditoria);
    const embed=new EmbedBuilder().setColor(0x34495e).setTitle('Auditoria disciplinar • '+item.titulo).setDescription(`**Registro:** ${item.registro}\n**Infrator:** ${p38Mention(item.alvo)}\n**Responsável:** ${p38Mention(item.responsavel)}\n**Data:** <t:${Math.floor(item.quando/1000)}:f>\n${safe(item.texto,1600)}`);
    const record=ensure(db.read()).registros[item.registro];
    if(record?.evidencias?.length){
      for(const [n,url] of record.evidencias.entries())
        if(!evLocal(url))embed.addFields({name:`Evidência ${n+1}`,value:`[Abrir prova](${url})`});
    }
    await ch.send({embeds:[embed],files:record?evFiles(record):[],allowedMentions:{parse:[]}});
    db.update(d=>{ensure(d).logsPendentes=ensure(d).logsPendentes.filter(x=>x.id!==item.id);});
  }catch(e){console.warn('[disciplina:auditoria]',e.message);break;}}
}
async function syncPublic(client,id){
  const r=ensure(db.read()).registros[id];if(!r||r.estado==='erro'||r.estado==='preparando')return;
  const ch=await u.channel(client,r.canalPublico||C.publico);let msg=null;
  if(r.mensagemPublica){try{msg=await ch.messages.fetch(r.mensagemPublica);}catch{msg=null;}}
  if(msg){await msg.edit({embeds:[relatorio(r)],allowedMentions:{parse:[]}});}
  else {msg=await ch.send({embeds:[relatorio(r)],files:evFiles(r),allowedMentions:{parse:[],users:[r.alvo]}});
    db.update(d=>{const x=ensure(d).registros[id];if(x){x.mensagemPublica=msg.id;x.publicacaoErro=null;}});}
}
async function processPublic(client,id){try{await syncPublic(client,id);return true;}catch(e){
  console.error('[disciplina:publicar]',id,e.message);db.update(d=>{const r=ensure(d).registros[id];if(r)r.publicacaoErro=e.message.slice(0,250);});return false;
}}
function recordsFor(d,uid){return Object.values(ensure(d).registros).filter(x=>x.alvo===uid).sort((a,b)=>b.criadoEm-a.criadoEm);}

function pageRows(i,uid,mode,page=0){
  const d=db.read(),old=Array.isArray(d.punicoes?.[uid])?d.punicoes[uid]:[];
  const all=recordsFor(d,uid),filtered=mode==='archive'?all.filter(x=>x.estado==='ativa'&&!x.arquivada&&(!['suspensao','expulsao'].includes(x.tipo)||!!x.encerradaEm)):mode==='remove'?all.filter(x=>x.estado==='ativa'&&!x.revogada):all;
  const pages=Math.max(1,Math.ceil(filtered.length/20));const p=Math.min(Math.max(Number(page)||0,0),pages-1);
  const slice=filtered.slice(p*20,(p+1)*20);const legacy=mode==='history'?`\n**Advertências antigas (painel anterior):** ${old.length} registro(s), preservados em dados.json.`:'';
  const embed=new EmbedBuilder().setColor(0x285c82).setTitle(mode==='history'?'Histórico Disciplinar':mode==='archive'?'Arquivar Punição':'Revogar Punição')
    .setDescription(`**Jogador:** ${p38Mention(uid)}\n**Advertências escritas ativas:** ${totalAdvs(d,uid)}/4\n**Registros novos:** ${all.length}${legacy}\n\n${slice.length?slice.map(x=>`**${x.id}** — ${TIPOS_HISTORICOS[x.tipo]||x.tipo}${x.tipo==='escrita'?` ×${quantidadeAdv(x)}`:''} • ${status(x)}`).join('\n'):'Nenhum registro disponível nesta categoria.'}`)
    .setFooter({text:`Página ${p+1}/${pages} • Selecione um registro para continuar`});
  const rows=[];
  if(slice.length){const menu=new StringSelectMenuBuilder().setCustomId(`dis:pick:${mode}:${uid}:${p}`).setPlaceholder('Selecione um registro disciplinar')
    .addOptions(slice.map(x=>({label:`${x.id} • ${TIPOS_HISTORICOS[x.tipo]||x.tipo}${x.tipo==='escrita'?` ×${quantidadeAdv(x)}`:''}`.slice(0,100),description:(safe(x.motivo,70)+' • '+status(x)).slice(0,100),value:x.id})));
    rows.push(new ActionRowBuilder().addComponents(menu));}
  if(mode==='history'&&old.length){
    const start=Math.max(0,old.length-25),entries=old.slice(start);
    const m=new StringSelectMenuBuilder().setCustomId(`dis:legacy:${uid}`).setPlaceholder('Ver advertências do painel antigo')
      .addOptions(entries.map((x,j)=>({label:`Registro antigo #${start+j+1}`,
        description:safe(x.motivo||'Advertência antiga',85),value:String(start+j)})));
    rows.push(new ActionRowBuilder().addComponents(m));
  }
  if(mode==='history'&&gestor(i)&&idsAdvProntos())rows.push(new ActionRowBuilder().addComponents(new ButtonBuilder().setCustomId(`dis:adv:${uid}`).setLabel('Sincronizar cargo de advertência').setStyle(ButtonStyle.Secondary)));
  if(pages>1){rows.push(new ActionRowBuilder().addComponents(
    new ButtonBuilder().setCustomId(`dis:page:${mode}:${uid}:${p-1}`).setLabel('Anterior').setStyle(ButtonStyle.Secondary).setDisabled(p===0),
    new ButtonBuilder().setCustomId(`dis:page:${mode}:${uid}:${p+1}`).setLabel('Próxima').setStyle(ButtonStyle.Secondary).setDisabled(p===pages-1)
  ));}
  return {embeds:[embed],components:rows,allowedMentions:{parse:[]}};
}
function commandDefinitions(){
  const punir=new SlashCommandBuilder().setName('punir').setDescription('Aplicar uma punição disciplinar com provas obrigatórias').setDMPermission(false)
    .addUserOption(o=>o.setName('pessoa').setDescription('Selecione o perfil do infrator').setRequired(true))
    .addStringOption(o=>o.setName('tipo').setDescription('Tipo de punição').setRequired(true).addChoices(...Object.entries(TIPOS).map(([value,name])=>({name,value}))))
    .addIntegerOption(o=>o.setName('quantidade').setDescription('Advertências escritas a aplicar (1 a 4; padrão: 1)').setRequired(false).addChoices(...[1,2,3,4].map(n=>({name:n===1?'1 advertência':n+' advertências',value:n}))));
  const hist=new SlashCommandBuilder().setName('historico').setDescription('Consultar histórico disciplinar (somente staff)').setDMPermission(false)
    .addUserOption(o=>o.setName('pessoa').setDescription('Selecione o jogador').setRequired(true));
  const mgmt=new SlashCommandBuilder().setName('punicao').setDescription('Gerenciamento dos registros disciplinares').setDMPermission(false)
    .addSubcommand(o=>o.setName('remover').setDescription('Revogar punição com justificativa e auditoria').addUserOption(v=>v.setName('pessoa').setDescription('Selecione o jogador').setRequired(true)))
    .addSubcommand(o=>o.setName('arquivar').setDescription('Arquivar um registro disciplinar').addUserOption(v=>v.setName('pessoa').setDescription('Selecione o jogador').setRequired(true)));
  return [hist]; // V41: punições centralizadas no painel; histórico independente.
}
async function command(i){
  if(!['punir','historico','punicao'].includes(i.commandName))return false;
  if(!i.guildId)return u.reply(i,'Este comando funciona apenas no servidor.');
  if(!pode(i)){
    db.update(d=>logEntry(d,'Tentativa sem autorização',{id:'NEGADO',alvo:i.options.getUser('pessoa',false)?.id||i.user.id,responsavel:i.user.id},`Comando /${i.commandName}. Usuário sem cargo disciplinar.`));
    const response=await u.reply(i,'Você não possui um cargo autorizado para o Sistema Disciplinar.');
    await flushLogs(i.client);return response;
  }
  const uid=i.options.getUser('pessoa',true).id;
  if(i.commandName==='historico')return u.reply(i,pageRows(i,uid,'history',0));
  if(i.commandName==='punicao'){
    if(!gestor(i)){db.update(d=>logEntry(d,'Tentativa sem autorização',{id:'NEGADO',alvo:uid,responsavel:i.user.id},`Comando /punicao ${i.options.getSubcommand()}.`));const response=await u.reply(i,'Somente Diretor, Conselho Administrativo, Cofundador ou Fundador podem gerenciar registros disciplinares.');await flushLogs(i.client);return response;}
    const mode=i.options.getSubcommand()==='arquivar'?'archive':'remove';
    return u.reply(i,pageRows(i,uid,mode,0));
  }
  const tipo=i.options.getString('tipo',true);
  if(!TIPOS[tipo]||!pode(i,tipo))return u.reply(i,`Seu cargo não está autorizado a aplicar ${TIPOS[tipo]||'esta punição'}. Esta tentativa será registrada.`).then(async()=>{
    db.update(d=>logEntry(d,'Tentativa sem permissão',{id:'NEGADO',alvo:uid,responsavel:i.user.id},`Tipo solicitado: ${tipo}.`));await flushLogs(i.client);
  });
  if(uid===i.user.id||uid===i.client.user.id)return u.reply(i,'Não é permitido punir a si mesmo ou ao bot.');
  const quantidade=validarQuantidade(tipo,i.options.getInteger('quantidade',false));
  if(tipo==='escrita')calcularTotal(db.read(),uid,quantidade);
  const stamp=crypto.randomBytes(8).toString('hex');
  db.update(d=>{const p=ensure(d);p.rascunhos[stamp]={autor:i.user.id,alvo:uid,tipo,quantidade,duracao:null,duracaoMs:0,criadoEm:Date.now(),guild:i.guildId};});
  const entradas=[
    ['motivo','Infração / Motivo',{long:true,min:8,max:700,placeholder:'Explique qual regra foi violada'}]
  ];
  if(tipo==='suspensao')entradas.push(['duracao','Duração da suspensão',{min:3,max:35,placeholder:'Ex.: 12 horas ou 3 dias'}]);
  const modal=u.uploadModal(`dis:apply:${stamp}`,'Relatório disciplinar GBRP',entradas,'provas','Provas (imagens e vídeos)',true,8);
  await i.showModal(modal);return true;
}
async function preflight(i,r){
  const target=await i.guild.members.fetch(r.alvo).catch(()=>null);
  if(!target&&r.tipo!=='banimento')throw Error('O infrator não está mais neste servidor. Cancele o registro e confira a situação.');
  if(r.tipo==='suspensao'){
    const bot=await i.guild.members.fetchMe();
    const role=await i.guild.roles.fetch(C.suspenso).catch(()=>null);
    if(!role)throw Error('Cargo Suspenso não encontrado. Confira o ID configurado.');
    if(!bot.permissions.has(PermissionFlagsBits.ManageRoles)||bot.roles.highest.position<=role.position||!target.manageable)throw Error('O bot precisa de Gerenciar Cargos e posição superior ao cargo Suspenso e ao infrator.');
    if(target.roles.cache.has(C.suspenso))throw Error('Esse jogador já possui o cargo Suspenso. Confira o histórico antes de aplicar outra suspensão.');
  }
  return target;
}
async function perform(i,r,target){
  if(r.tipo==='suspensao')await target.roles.add(C.suspenso,`GBRP: ${r.id} • ${r.motivo.slice(0,200)}`);
  // Banimento permanente: somente registro. Execução e eventual reversão ficam com a staff.
}
async function confirm(i,stamp){
  if(!pode(i))throw Error('Acesso disciplinar negado.');
  await u.defer(i);
  const ownerDraft=ensure(db.read()).rascunhos[stamp];
  if(!ownerDraft||ownerDraft.autor!==i.user.id)throw Error('Solicitação não encontrada ou já utilizada.');
  // Serializa também entre rascunhos diferentes do mesmo infrator.
  return u.locked('disc:user:'+ownerDraft.alvo,async()=>{
    const draft=ensure(db.read()).rascunhos[stamp];
    if(!draft||draft.autor!==i.user.id||draft.guild!==i.guildId||!draft.motivo||!draft.evidencias?.length||Date.now()-draft.criadoEm>15*60*1000)throw Error('Esta solicitação expirou, foi cancelada ou já foi processada. Use /painel punicao novamente.');
    if(!pode(i,draft.tipo)||!TIPOS[draft.tipo])throw Error('Você perdeu autorização para aplicar esta punição.');
    if(!Object.hasOwn(draft,'quantidade'))throw Error('Formulário de versão anterior. Use /painel punicao novamente.');
    const quantidade=validarQuantidade(draft.tipo,draft.quantidade);
    if(draft.tipo==='escrita')calcularTotal(db.read(),draft.alvo,quantidade);
    const target=await preflight(i,draft);
    const rec=db.update(d=>{
      const p=ensure(d),pend=p.rascunhos[stamp];if(!pend||pend.autor!==i.user.id)throw Error('Solicitação já utilizada.');
      const novoNumero=pend.tipo==='escrita'?calcularTotal(d,pend.alvo,quantidade):null;
      const num=++p.proximoId;const id='PUN-'+String(num).padStart(6,'0');
      const x={id,...pend,advNumero:novoNumero,canalPublico:canalPorTipo(pend.tipo),cargo:cargoNome(i),responsavel:i.user.id,criadoEm:Date.now(),prazoEm:pend.duracaoMs?Date.now()+pend.duracaoMs:null,estado:'preparando',arquivada:false,revogada:false,encerradaEm:null,avisouPrazo:false,aplicacaoErro:null,mensagemPublica:null,notificacao:'pendente'};
      p.registros[id]=x;delete p.rascunhos[stamp];return x;
    });
    try{await perform(i,rec,target);}catch(e){
      db.update(d=>{const r=ensure(d).registros[rec.id];r.estado='erro';r.aplicacaoErro=e.message.slice(0,300);logEntry(d,'Falha ao executar punição',r,e.message);});
      await flushLogs(i.client);throw Error(`A punição ${rec.id} não foi executada: ${e.message}. O erro foi preservado na auditoria; nenhuma advertência foi contabilizada.`);
    }
    db.update(d=>{const r=ensure(d).registros[rec.id];r.estado='ativa';logEntry(d,'Punição aplicada',r,`${TIPOS[r.tipo]}; ${r.tipo==='escrita'?`quantidade ${quantidadeAdv(r)}; total ${r.advNumero}/4; `:''}${r.tipo==='suspensao'?`prazo ${r.duracao}; `:''}${r.tipo==='banimento'?'banimento apenas registrado, execução manual; ':''}Evidências: ${r.evidencias.join(' ')}.`);});
    const roleUpdate=rec.tipo==='escrita'?await syncAdvAudit(i,rec.alvo):null;
    const published=await processPublic(i.client,rec.id);
    const dmOK=await u.dm(i.client,rec.alvo,{embeds:[new EmbedBuilder().setColor(0xd68a28).setTitle('Notificação disciplinar • Gramado Brasil Roleplay')
      .setDescription(`Você recebeu **${TIPOS[rec.tipo]}**.\n**Motivo:** ${safe(rec.motivo,700)}${rec.tipo==='suspensao'?`\n**Duração:** ${rec.duracao}`:''}${rec.tipo==='escrita'?`\n${detalhesAdv(rec)}`:''}${rec.tipo==='banimento'?'\n**Ação no servidor:** a equipe de moderação realizará manualmente.':''}\n**Protocolo:** ${rec.id}\n\nSe desejar contestar, utilize o sistema de tickets de Revisão de Punição que já existe no servidor.`)],allowedMentions:{parse:[]}});
    db.update(d=>{const r=ensure(d).registros[rec.id];r.notificacao=dmOK?'enviada':'falhou';if(!dmOK)logEntry(d,'DM não entregue',r,'O jogador está com a DM fechada ou não pôde receber a mensagem.');});
    await flushLogs(i.client);
    return u.respond(i,{content:`Punição **${rec.id}** aplicada a ${p38Mention(rec.alvo)}.\n**Tipo:** ${TIPOS[rec.tipo]}${rec.tipo==='escrita'?`\n${detalhesAdv(rec)}`:''}${rec.tipo==='banimento'?' • Execução manual pela moderação':''}\n**Relatório público:** ${published?'Publicado':'Pendente (bot tentará novamente)'}\n**DM:** ${dmOK?'Enviada':'Não entregue (registrado na auditoria)'}${roleUpdate&&!roleUpdate.ok?`\n**Cargo de advertência:** pendente (${roleUpdate.motivo})`:''}`,allowedMentions:{parse:[]}});
  });
}
async function button(i){
  if(!i.customId?.startsWith('dis:'))return false;
  const [_,action,...args]=i.customId.split(':');
  if(!pode(i))return u.reply(i,'Acesso disciplinar negado.');
  if(action==='confirm')return confirm(i,args[0]);
  if(action==='cancel'){
    const draft=ensure(db.read()).rascunhos[args[0]];
    if(!draft||draft.autor!==i.user.id)return u.reply(i,'Solicitação inexistente ou de outro responsável.');
    db.update(d=>{delete ensure(d).rascunhos[args[0]];});
    return i.update({content:'Registro cancelado. Nenhuma punição foi aplicada.',embeds:[],components:[]});
  }
  if(action==='adv'){
    if(!gestor(i))return u.reply(i,'Somente a direção pode sincronizar cargos de advertência.');
    const uid=args[0];if(!/^\d{17,22}$/.test(uid))throw Error('Jogador inválido.');
    await u.defer(i);const out=await syncAdvAudit(i,uid);await flushLogs(i.client);
    return u.respond(i,out.ok?'Cargo de advertência atualizado: '+out.motivo:'Não foi possível sincronizar o cargo: '+out.motivo);
  }
  if(action==='page'){
    const [mode,uid,pg]=args;
    if((mode==='archive'||mode==='remove')&&!gestor(i))return u.reply(i,'Sem permissão para gerenciar registros.');
    return i.update(pageRows(i,uid,mode,Number(pg)));
  }
  if(action==='end'){
    const [uid,rid]=args;if(!encerra(i))return u.reply(i,'Somente a direção autorizada pode encerrar suspensões ou expulsões legadas.');
    const r=ensure(db.read()).registros[rid];if(!r||r.alvo!==uid||!['suspensao','expulsao'].includes(r.tipo)||r.encerradaEm||r.revogada||r.estado!=='ativa')throw Error('Punição inexistente ou já encerrada.');
    const m=u.modal(`dis:finish:${uid}:${rid}`,'Encerrar punição', [['justificativa','Justificativa da liberação',{long:true,min:8,max:500}]]);
    return i.showModal(m);
  }
  return false;
}
async function select(i){
  if(i.customId?.startsWith('dis:legacy:')){
    if(!pode(i))return u.reply(i,'Acesso disciplinar negado.');
    const uid=i.customId.split(':')[2],j=Number(i.values[0]);
    const legacy=db.read().punicoes?.[uid];
    if(!Array.isArray(legacy)||!Number.isSafeInteger(j)||j<0||j>=legacy.length)throw Error('Advertência antiga não encontrada.');
    const r=legacy[j];
    return u.reply(i,{embeds:[new EmbedBuilder().setColor(0x87919b).setTitle(`Advertência antiga • #${j+1}`)
      .setDescription(`**Infrator:** ${p38Mention(uid)}\n**Motivo:** ${safe(r.motivo,1200)}\n**Responsável:** ${p38Mention(r.responsavel)}\n**Data:** ${r.criado_em?date(r.criado_em*1000):'Indisponível'}\n\nEste é um registro legado, somente para consulta. Não foi alterado nem recriado.`)],allowedMentions:{parse:[]}});
  }
  if(!i.customId?.startsWith('dis:pick:'))return false;
  if(!pode(i))return u.reply(i,'Acesso disciplinar negado.');
  const [_,_pick,mode,uid]=i.customId.split(':');const rid=i.values[0],r=ensure(db.read()).registros[rid];
  if(!r||r.alvo!==uid)throw Error('Registro não encontrado.');
  if(mode==='history'){
    const embed=relatorio(r),buttons=[];
    if(encerra(i)&&['suspensao','expulsao'].includes(r.tipo)&&!r.encerradaEm&&!r.revogada&&r.estado==='ativa'){
      buttons.push(new ActionRowBuilder().addComponents(new ButtonBuilder().setCustomId(`dis:end:${uid}:${rid}`).setLabel(r.tipo==='suspensao'?'Encerrar suspensão':'Autorizar retorno').setStyle(ButtonStyle.Success)));
    }
    return u.reply(i,{embeds:[embed],files:evFiles(r),components:buttons,allowedMentions:{parse:[]}});
  }
  if(!gestor(i))return u.reply(i,'Somente a direção pode arquivar ou remover punições.');
  if((mode==='archive'&&r.arquivada)||(mode==='remove'&&r.revogada)||r.estado!=='ativa')throw Error('Este registro não está disponível para a operação.');
  if(mode==='archive'&&['suspensao','expulsao'].includes(r.tipo)&&!r.encerradaEm)throw Error('Para arquivar uma suspensão/expulsão, primeiro encerre-a pelo /historico.');
  // Banimento é registro manual; pode ser arquivado sem ações automáticas no Discord.
  return i.showModal(u.modal(`dis:action:${mode}:${uid}:${rid}`,mode==='archive'?'Arquivar punição':'Revogar punição',[['justificativa',r.tipo==='escrita'?`Justificativa (retira ${quantidadeAdv(r)} ADV do registro)`:'Justificativa obrigatória',{long:true,min:8,max:500}]]));
}
async function removeDiscordEffect(i,r){
  if(r.tipo==='suspensao'&&!r.encerradaEm){
    const target=await i.guild.members.fetch(r.alvo).catch(()=>null);
    const others=recordsFor(db.read(),r.alvo).some(x=>x.id!==r.id&&x.tipo==='suspensao'&&x.estado==='ativa'&&!x.revogada&&!x.encerradaEm);
    if(target?.roles.cache.has(C.suspenso)&&!others){
      const me=await i.guild.members.fetchMe(),role=await i.guild.roles.fetch(C.suspenso);
      if(!me.permissions.has(PermissionFlagsBits.ManageRoles)||!role||me.roles.highest.position<=role.position)throw Error('O bot não consegue remover o cargo Suspenso.');
      await target.roles.remove(C.suspenso,`GBRP ${r.id} • punição finalizada`);
    }
  }
  if(r.tipo==='expulsao'&&!r.encerradaEm){
    const others=recordsFor(db.read(),r.alvo).some(x=>x.id!==r.id&&['expulsao','banimento'].includes(x.tipo)&&x.estado==='ativa'&&!x.revogada&&!x.encerradaEm);
    if(others)throw Error('Existe outro banimento ou expulsão ativa do jogador. Resolva-a antes desta liberação.');
    const ban=await i.guild.bans.fetch(r.alvo).catch(e=>{if(e.code===10026)return null;throw e;});
    if(ban){if(!String(ban.reason||'').includes(r.id))throw Error('O banimento no Discord não está identificado com este protocolo. Verifique manualmente antes de liberar.');
      const me=await i.guild.members.fetchMe();if(!me.permissions.has(PermissionFlagsBits.BanMembers))throw Error('O bot precisa de Banir Membros para liberar o jogador.');
      await i.guild.members.unban(r.alvo,`GBRP ${r.id} • liberação autorizada por ${i.user.id}`);
    }
  }
}
async function mutate(i,mode,uid,rid,why){
  if(mode==='finish'&&!encerra(i))throw Error('Somente a direção autorizada pode encerrar suspensões e expulsões.');
  if(['archive','remove'].includes(mode)&&!gestor(i))throw Error('Você não pode gerir registros disciplinares.');
  if(!why||why.length<8)throw Error('Informe uma justificativa de pelo menos 8 caracteres.');
  await u.defer(i);
  return u.locked('disc:user:'+uid,async()=>{
    const r=ensure(db.read()).registros[rid];if(!r||r.alvo!==uid||r.estado!=='ativa')throw Error('Punição inválida ou não executada.');
    if(mode==='finish'){
      if(!['suspensao','expulsao'].includes(r.tipo)||r.encerradaEm||r.revogada)throw Error('Esta punição não pode ser encerrada.');
      await removeDiscordEffect(i,r);
    }else if(mode==='remove'){
      if(r.revogada)throw Error('Esta punição já foi revogada.');
      await removeDiscordEffect(i,r);
    }else if(mode==='archive'){
      if(r.arquivada)throw Error('Esta punição já foi arquivada.');
      if(['suspensao','expulsao'].includes(r.tipo)&&!r.encerradaEm)throw Error('Encerre a suspensão ou expulsão antes de arquivar.');
      // Banimentos deste modelo são registros manuais; arquivar não aplica ações ao jogador.
    }else throw Error('Ação disciplinar não reconhecida.');
    db.update(d=>{const x=ensure(d).registros[rid];
      if(mode==='finish'){x.encerradaEm=Date.now();x.encerradaPor=i.user.id;x.motivoEncerramento=why;}
      if(mode==='remove'){x.revogada=true;x.revogadaEm=Date.now();x.revogadaPor=i.user.id;x.motivoRevogacao=why;}
      if(mode==='archive'){x.arquivada=true;x.arquivadaEm=Date.now();x.arquivadaPor=i.user.id;x.motivoArquivamento=why;}
      logEntry(d,mode==='finish'?'Punição encerrada':mode==='remove'?'Punição revogada':'Punição arquivada',x,`Autoridade: ${p38Mention(i.user.id)}. Justificativa: ${why}`);
    });
    const warningRole=r.tipo==='escrita'&&['remove','archive'].includes(mode)?await syncAdvAudit(i,uid):null;
    const published=await processPublic(i.client,rid);await flushLogs(i.client);
    return u.respond(i,`Registro **${rid}** ${mode==='finish'?'encerrado':mode==='remove'?'revogado':'arquivado'} com sucesso. ${published?'O relatório público foi atualizado.':'A atualização pública está pendente de nova tentativa.'}${warningRole&&!warningRole.ok?' Ajuste do cargo de advertência pendente: '+warningRole.motivo:''}`);
  });
}
async function modalHandler(i){
  if(!i.customId?.startsWith('dis:'))return false;
  const [_,action,...args]=i.customId.split(':');
  if(action==='apply'){
    const stamp=args[0],draft=ensure(db.read()).rascunhos[stamp];
    if(!draft||draft.autor!==i.user.id||draft.guild!==i.guildId||Date.now()-draft.criadoEm>15*60*1000)throw Error('Formulário expirado. Use /painel punicao novamente.');
    if(!pode(i,draft.tipo))throw Error('Cargo sem permissão para aplicar esta punição.');
    const motivo=u.value(i,'motivo');
    if(motivo.length<8)throw Error('Informe um motivo com pelo menos 8 caracteres.');
    const prazo=draft.tipo==='suspensao'?parsePrazo(u.value(i,'duracao'),draft.tipo):{descricao:null,duracaoMs:0};
    await u.defer(i);
    const evidencias=await evUpload(i);
    db.update(d=>{const r=ensure(d).rascunhos[stamp];if(!r)throw Error('Rascunho não encontrado.');r.motivo=motivo;r.evidencias=evidencias;r.duracao=prazo.descricao;r.duracaoMs=prazo.duracaoMs;});
    if(!Object.hasOwn(draft,'quantidade'))throw Error('Formulário de versão anterior. Use /painel punicao novamente.');
    const preview={...draft,motivo,evidencias,duracao:prazo.descricao,duracaoMs:prazo.duracaoMs,advNumero:draft.tipo==='escrita'?calcularTotal(db.read(),draft.alvo,validarQuantidade(draft.tipo,draft.quantidade)):null,id:'PRÉVIA',responsavel:i.user.id,cargo:cargoNome(i),criadoEm:Date.now(),estado:'preparando'};
    // Exibe uma confirmação privada para evitar ações irreversíveis acidentais.
    const row=new ActionRowBuilder().addComponents(new ButtonBuilder().setCustomId('dis:confirm:'+stamp).setLabel('Confirmar punição').setStyle(ButtonStyle.Danger),new ButtonBuilder().setCustomId('dis:cancel:'+stamp).setLabel('Cancelar').setStyle(ButtonStyle.Secondary));
    return u.respond(i,{embeds:[relatorio(preview)],files:evFiles(preview),components:[row],allowedMentions:{parse:[]}});
  }
  if(action==='action'){const [mode,uid,rid]=args;return mutate(i,mode,uid,rid,u.value(i,'justificativa'));}
  if(action==='finish'){const [uid,rid]=args;return mutate(i,'finish',uid,rid,u.value(i,'justificativa'));}
  return false;
}
async function tick(client){
  const d=db.read(),p=ensure(d),time=Date.now();
  const alerts=Object.values(p.registros).filter(r=>r.estado==='ativa'&&!r.encerradaEm&&!r.revogada&&r.prazoEm&&!r.avisouPrazo&&time>=r.prazoEm).slice(0,5);
  for(const r of alerts){try{
    const ch=await u.channel(client,C.auditoria);
    await ch.send({embeds:[new EmbedBuilder().setColor(0xd89f39).setTitle('Prazo disciplinar cumprido • decisão pendente')
      .setDescription(`**Registro:** ${r.id}\n**Jogador:** ${p38Mention(r.alvo)}\n**Tipo:** ${TIPOS_HISTORICOS[r.tipo]||r.tipo}\n**Prazo:** ${r.duracao}\n\nO bot **não** encerrou a punição. Um Diretor, Cofundador, Fundador ou integrante do Conselho Administrativo deve consultar /historico e liberar manualmente.`)],allowedMentions:{parse:[]}});
    db.update(d=>{const x=ensure(d).registros[r.id];if(x&&!x.avisouPrazo)x.avisouPrazo=true;});
  }catch(e){console.warn('[disciplina:prazo]',e.message);break;}}
  // Reenvia relatórios cuja publicação inicial falhou, sem recriar o registro.
  for(const r of Object.values(p.registros).filter(x=>x.estado==='ativa'&&!x.mensagemPublica).slice(0,3))await processPublic(client,r.id);
  if(p.logsPendentes.length)await flushLogs(client,10);
  const drafts=Object.entries(p.rascunhos).filter(([_,r])=>time-r.criadoEm>15*60*1000).map(([k])=>k);
  if(drafts.length)db.update(d=>{for(const k of drafts)delete ensure(d).rascunhos[k];});
}
function panelView(i,title,text,rows=[]){return i.reply({flags:32768|64,components:[{type:17,accent_color:0x285c82,components:[{type:10,content:'# '+title},{type:14,divider:true,spacing:1},{type:10,content:text},...rows.map(r=>r.toJSON()),{type:14,divider:true,spacing:1},{type:10,content:'-# Gramado Brasil Roleplay • Sistema disciplinar'}]}],allowedMentions:{parse:[]}});}
function p41Button(i,action,label,emoji,style=ButtonStyle.Secondary){return new ButtonBuilder().setCustomId(`p41:${i.user.id}:${action}`).setLabel(label).setEmoji(emoji).setStyle(style);}
function panel(i){if(!pode(i))return u.reply(i,'Acesso exclusivo à staff disciplinar.');const xs=Object.values(ensure(db.read()).registros),counts={Ativa:0,Arquivada:0,Revogada:0,Cumprida:0};for(const x of xs){const k=status(x);counts[k]=(counts[k]||0)+1;}return panelView(i,'⚖️ Central de punições',`## Visão geral\nAtivas: \`${counts.Ativa}\` • Arquivadas: \`${counts.Arquivada}\`\nRemovidas: \`${counts.Revogada}\` • Cumpridas: \`${counts.Cumprida}\`\nTotal de registros: \`${xs.length}\`\n\n## Gerenciamento\nSeu cargo: **${cargoNome(i)}**\nA hierarquia disciplinar continua valendo.`,[new ActionRowBuilder().addComponents(p41Button(i,'apply','Aplicar punição','🔨',ButtonStyle.Primary),p41Button(i,'remove','Remover punição','🗑️',ButtonStyle.Danger).setDisabled(!gestor(i)),p41Button(i,'archive','Arquivar punição','📁').setDisabled(!gestor(i))),new ActionRowBuilder().addComponents(p41Button(i,'history','Consultar histórico','📋'),p41Button(i,'refresh','Atualizar','🔄'))]);}
function p41Ctx(i,uid,tipo,q){const options={getUser:()=>({id:uid}),getString:()=>tipo,getInteger:()=>q,getSubcommand:()=>null};return new Proxy(i,{get(t,k){if(k==='options')return options;if(k==='commandName')return 'punir';const v=Reflect.get(t,k,t);return typeof v==='function'?v.bind(t):v;}});}
async function panelDispatch(i){const [,owner,a,b,c]=i.customId.split(':');if(i.user.id!==owner||!pode(i))throw Error('Painel de outro usuário ou acesso negado.');if(a==='refresh'&&i.isButton())return panel(i);if(['apply','remove','archive','history'].includes(a)&&i.isButton()){if(['remove','archive'].includes(a)&&!gestor(i))throw Error('Somente direção autorizada.');return panelView(i,'👤 Selecionar membro','Escolha a pessoa para continuar.',[new ActionRowBuilder().addComponents(new UserSelectMenuBuilder().setCustomId(`p41:${owner}:member:${a}`).setPlaceholder('Selecione o membro'))]);}if(a==='member'&&i.isUserSelectMenu()){const uid=i.values[0];if(!/^\d{15,20}$/.test(uid))throw Error('Membro inválido.');if(['remove','archive'].includes(b)&&!gestor(i))throw Error('Somente direção autorizada.');if(['remove','archive','history'].includes(b))return u.reply(i,pageRows(i,uid,b,0));if(b!=='apply')throw Error('Ação inválida.');const options=Object.entries(TIPOS).filter(([t])=>pode(i,t)).map(([value,label])=>({value,label}));return panelView(i,'🔨 Aplicar punição',`Membro: <@${uid}>\nSelecione o tipo de punição.`,[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(`p41:${owner}:type:${uid}`).setPlaceholder('Tipo de punição').addOptions(options))]);}if(a==='type'&&i.isStringSelectMenu()){const t=i.values[0];if(!pode(i,t)||!TIPOS[t])throw Error('Tipo não autorizado.');if(t!=='escrita')return command(p41Ctx(i,b,t,null));return panelView(i,'📋 Quantidade de advertências','Selecione de 1 a 4 advertências escritas.',[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(`p41:${owner}:qty:${b}`).setPlaceholder('Quantidade').addOptions([1,2,3,4].map(n=>({label:String(n),value:String(n)}))))]);}if(a==='qty'&&i.isStringSelectMenu())return command(p41Ctx(i,b,'escrita',Number(i.values[0])));throw Error('Controle disciplinar inválido.');}
module.exports={commandDefinitions,command,button,select,modalHandler,tick,flushLogs,ensure,permissions:C,pode,gestor,encerra,panel,panelDispatch};
};

// =============================================================
// SEÇÃO PRINCIPAL: CONEXÃO DISCORD, COMANDOS E EVENTOS
// =============================================================
// =============================================================
// SEÇÃO INTERNA: COMUNICADOS INSTITUCIONAIS — COMPONENTS V2 (V33)
// =============================================================
__embeddedFactories['comunicados'] = function(module, exports, require) {
    'use strict';
    const { SlashCommandBuilder, MessageFlags, PermissionFlagsBits, version } = require('discord.js');
    const path = require('node:path'), crypto = require('node:crypto');
    const u = require('./util'), db = require('./store');
    const drafts = new Map(), ttl = 30*60*1000;
    const V2 = 32768, EP = 64, MAX = 8*1024*1024;
    const id = () => crypto.randomBytes(8).toString('hex');
    const records = d => (d.comunicadosOficiais ??= {});
    const txt = content => ({type:10,content});
    const sep = () => ({type:14,divider:true,spacing:1});
    const b = (key,label,style=2) => u.button(key,label,style);
    const safeUrl = (value, httpsOnly=false) => {
        let url; try { url = new URL(value); } catch { throw Error('Informe um link válido.'); }
        if (!(httpsOnly?['https:']:['http:','https:']).includes(url.protocol)||url.username||url.password||value.length>1900) throw Error('Use um link HTTP(S) válido e sem credenciais.');
        return url.href;
    };
    function access(i) {
        if (!i.guildId || u.adminLevel(i)<2) throw Error('Comunicados exclusivos dos cargos administrativos autorizados.');
        if (MessageFlags.IsComponentsV2!==V2) throw Error('Atualize discord.js para uma versão 14.x com suporte a Components V2 (14.19.2 ou superior). Versão atual: '+version);
    }
    function definitions() {
        const banner = o => o.setName('banner').setDescription('Imagem opcional PNG, JPG, GIF ou WEBP (até 8 MB)');
        return [new SlashCommandBuilder().setName('comunicado').setDescription('Editor de comunicados oficiais Components V2').setDefaultMemberPermissions(0n).setDMPermission(false)
            .addSubcommand(s=>s.setName('criar').setDescription('Abre o editor de um novo comunicado').addChannelOption(o=>o.setName('canal').setDescription('Canal de publicação').addChannelTypes(0,5).setRequired(true)).addAttachmentOption(banner))];
    }
    function cleanup() { for (const [k,d] of drafts) if (!d.busy && Date.now()-d.touched>ttl) drafts.delete(k); }
    function makeDraft(i, data) {
        cleanup(); if(drafts.size>=20) throw Error('Há muitos editores abertos. Aguarde ou cancele um rascunho.');
        const d={key:id(),owner:i.user.id,guild:i.guildId,touched:Date.now(),rev:0,...data}; drafts.set(d.key,d); return d;
    }
    function getDraft(i,key,rev) {
        cleanup(); const d=drafts.get(key);
        if(!d||d.owner!==i.user.id||d.guild!==i.guildId) throw Error('Editor expirado ou pertence a outro administrador.');
        if(d.busy) throw Error('Este comunicado já está sendo processado.');
        if(Number(rev)!==d.rev) throw Error('Este painel está desatualizado. Use o editor mais recente.');
        d.touched=Date.now(); return d;
    }
    function validateText(s) {
        if(!s.title||!s.body) throw Error('Preencha o título e o conteúdo antes de publicar.');
        if(s.title.length>150||s.body.length>3000||s.blocks.length>8||s.links.length>5) throw Error('Limite de conteúdo excedido.');
        if(s.body.length+s.title.length+3+s.blocks.reduce((n,x)=>n+(x.type==='section'?x.title.length+x.body.length+4:0),0)+(s.footer?s.footer.length+3:0)+(s.mention?s.mention.length+4:0)>4000) throw Error('O conteúdo total, incluindo títulos, rodapé e menção, deve ter até 4.000 caracteres.');
    }
    function fileName(media) { return 'banner'+media.ext; }
    function payload(s, media, {preview=false, edit=false}={}) {
        validateText(s);
        const inner=[]; const top=[]; const files=[];
        if(s.mention) top.push(txt(s.mention==='everyone'?'@everyone':s.mention==='here'?'@here':`<@&${s.mention}>`));
        if(media) { const name=fileName(media); files.push({attachment:media.buffer,name}); inner.push({type:12,items:[{media:{url:'attachment://'+name}}]}); }
        else if(s.bannerUrl) inner.push({type:12,items:[{media:{url:s.bannerUrl}}]});
        inner.push(txt('# '+s.title+'\n'+s.body));
        for(const x of s.blocks) inner.push(x.type==='divider'?sep():txt('## '+x.title+'\n'+x.body));
        if(s.links.length) inner.push({type:1,components:s.links.map(x=>({type:2,style:5,label:x.label,url:x.url}))});
        if(s.footer) inner.push(sep(),txt('-# '+s.footer));
        top.push({type:17,accent_color:s.color,components:inner});
        // Uma prévia nunca dispara menções. Uma edição não repete o ping original.
        const allowedMentions={parse:[],users:[],roles:[],repliedUser:false};
        if(!preview&&!edit&&s.mention){ if(['everyone','here'].includes(s.mention)) allowedMentions.parse=['everyone']; else allowedMentions.roles=[s.mention]; }
        return {flags:V2|(preview?EP:0),components:top,allowedMentions,...(edit?{attachments:[]}:{}),...(files.length?{files}:{})};
    }
    function panel(d) {
        const s=d.spec,k=action=>`comv2:${action}:${d.key}:${d.rev}`;
        return {embeds:[u.embed('📢 Editor de comunicados | Gramado',[
            `**Canal:** <#${d.channel}>`, `**Modo:** ${d.record?'Editar '+d.record:'Novo comunicado'}`,
            `**Título:** ${s.title? s.title.slice(0,150):'Não definido'}`,`**Banner:** ${d.media?'Imagem anexada':s.bannerUrl?'Link configurado':'Nenhum'}`,
            `**Seções/divisores:** ${s.blocks.length}/8 • **Botões:** ${s.links.length}/5`,
            `**Cor:** #${s.color.toString(16).padStart(6,'0').toUpperCase()} • **Menção:** ${s.mention||'Nenhuma'}`,
            'Use os botões abaixo. A prévia é privada e o comunicado só será enviado ao confirmar.'
        ].join('\n'),s.color)],components:[
            u.row(b(k('main'),'Título e texto',1),b(k('settings'),'Banner / cor / menção'),b(k('section'),'Adicionar seção'),b(k('divider'),'Divisor')),
            u.row(b(k('link'),'Adicionar botão'),b(k('undo'),'Desfazer seção/divisor'),b(k('unlink'),'Remover último botão')),
            u.row(b(k('preview'),'Pré-visualizar',1),b(k('confirm'),d.record?'Salvar alterações':'Publicar',3),b(k('cancel'),'Cancelar',4))
        ],allowedMentions:{parse:[]}};
    }
    async function target(i,cid) {
        const ch=await u.channel(i.client,cid);
        if(ch.guild?.id!==i.guildId||![0,5].includes(ch.type)) throw Error('Escolha um canal de texto ou anúncio deste servidor.');
        const bot=i.guild.members.me||await i.guild.members.fetchMe();
        const user=await i.guild.members.fetch(i.user.id);
        if(!ch.permissionsFor(user)?.has(PermissionFlagsBits.ViewChannel)) throw Error('Você não tem acesso a esse canal.');
        if(!ch.permissionsFor(bot)?.has([PermissionFlagsBits.ViewChannel,PermissionFlagsBits.SendMessages])) throw Error('O bot não pode enviar mensagens nesse canal.');
        return {ch,user,bot};
    }
    async function canMention(i,t,s) {
        if(!s.mention) return;
        const p=t.ch.permissionsFor(t.user), botp=t.ch.permissionsFor(t.bot);
        if(['everyone','here'].includes(s.mention)) {
            if(!p.has(PermissionFlagsBits.MentionEveryone)||!botp.has(PermissionFlagsBits.MentionEveryone)) throw Error('Você e o bot precisam da permissão Mencionar @everyone neste canal.');
        } else {
            const role=await i.guild.roles.fetch(s.mention);
            if(!role||role.id===i.guildId) throw Error('Cargo de menção inválido.');
            if(!role.mentionable&&(!p.has(PermissionFlagsBits.MentionEveryone)||!botp.has(PermissionFlagsBits.MentionEveryone))) throw Error('O cargo não é mencionável e faltam permissões de menção.');
        }
    }
    async function upload(a) {
        if(!a) return null;
        if(a.size>MAX) throw Error('Banner deve ter até 8 MB.');
        const im=await u.safeImageUrl(a.url);
        if(im.buffer.length>MAX) throw Error('Banner deve ter até 8 MB.');
        return im;
    }
    function readMedia(r) {
        if(!r.media) return null;
        if(!/^[a-f0-9]{16}\.(png|jpg|gif|webp)$/.test(r.media)) throw Error('Nome de arquivo de banner inválido.');
        const buffer = db.readAttachment('comunicado:' + r.media);
        return buffer ? {buffer, ext:path.extname(r.media)} : null;
    }
    function saveMedia(media) {
        if(!media) return null;
        const name = id() + media.ext;
        db.saveAttachment('comunicado:' + name, media.buffer);
        return name;
    }
    function removeMedia(name) {
        if (name && /^[a-f0-9]{16}\.(png|jpg|gif|webp)$/.test(name)) db.removeAttachment('comunicado:' + name);
    }
    function findRecord(i,code) { const r=records(db.read())[code]; if(!r||r.guild!==i.guildId||r.deleted) throw Error('Comunicado não encontrado neste servidor.'); return r; }
    async function command(i) {
        access(i); const sub=i.options.getSubcommand();
        if(sub!=='criar')return u.reply(i,'Este comando foi removido. Utilize `/comunicado criar`.');
        await u.defer(i);
        const r=null;
        const channel=r?r.channel:i.options.getChannel('canal',true).id;
        await target(i,channel);
        const attachment=i.options.getAttachment('banner');
        const media=attachment?await upload(attachment):r?readMedia(r):null;
        const spec=r?structuredClone(r.spec):{title:'',body:'',blocks:[],links:[],bannerUrl:'',color:0x107d1f,mention:'',footer:'Gramado Brasil Roleplay • Fundação'};
        if(attachment)spec.bannerUrl='';
        const d=makeDraft(i,{channel,record:r?.id,recordVersion:r?.revision||0,spec,media});
        return u.respond(i,panel(d));
    }
    async function publish(i,d) {
        const t=await target(i,d.channel), s=d.spec; validateText(s);
        if(!d.record)await canMention(i,t,s);
        if(d.media&&!t.ch.permissionsFor(t.bot)?.has(PermissionFlagsBits.AttachFiles)) throw Error('O bot precisa de permissão Anexar arquivos no canal.');
        const r=d.record?findRecord(i,d.record):null;
        if(r&&(r.revision||0)!==d.recordVersion)throw Error('Outro administrador já editou este comunicado. Abra /comunicado editar novamente.');
        const media=saveMedia(d.media); let message;
        try {
            if(r){const old=await t.ch.messages.fetch({message:r.message,force:true}); if(old.author.id!==i.client.user.id)throw Error('A mensagem não pertence ao bot.'); message=await old.edit(payload(s,d.media,{edit:true}));}
            else message=await t.ch.send(payload(s,d.media));
        } catch(e){removeMedia(media);throw e;}
        const code=r?.id||id();
        try{db.update(data=>{records(data)[code]={id:code,guild:d.guild,channel:d.channel,message:message.id,spec:structuredClone(s),media,author:r?.author||i.user.id,editor:i.user.id,created:r?.created||Date.now(),updated:Date.now(),revision:(r?.revision||0)+1};});}
        catch(e){ console.error('[comunicado] mensagem publicada mas registro falhou',message.id,e); drafts.delete(d.key); throw Error('Mensagem enviada, mas o registro não foi salvo. Não publique novamente. Mensagem: '+message.id); }
        if(r)removeMedia(r.media); drafts.delete(d.key);
        return {content:`✅ Comunicado ${r?'atualizado':'publicado'}!\n**ID:** \`${code}\`\nhttps://discord.com/channels/${d.guild}/${d.channel}/${message.id}`,embeds:[],components:[],allowedMentions:{parse:[]}};
    }
    async function button(i) {
        if(!i.customId.startsWith('comv2:'))return false; access(i);
        const [,action,key,rev]=i.customId.split(':');
        if(['delete','no'].includes(action)) { await u.reply(i,'Este recurso foi removido.'); return true; }
        const d=getDraft(i,key,rev),s=d.spec,mid=a=>`comv2:${a}:${key}:${d.rev}`;
        if(action==='main'){await i.showModal(u.modal(mid('main'),'Título e conteúdo',[['title','Título',{max:150,value:s.title}],['body','Conteúdo (Markdown do Discord)',{long:true,max:3000,value:s.body}]]));return true;}
        if(action==='section'){if(s.blocks.length>=8)throw Error('Limite de oito seções/divisores.');await i.showModal(u.modal(mid('section'),'Adicionar seção',[['title','Título da seção',{max:120}],['body','Texto da seção',{long:true,max:1500}]]));return true;}
        if(action==='link'){if(s.links.length>=5)throw Error('Limite de cinco botões.');await i.showModal(u.modal(mid('link'),'Adicionar botão de link',[['label','Nome do botão',{max:80}],['url','Link HTTP(S)',{max:1900}]]));return true;}
        if(action==='settings'){await i.showModal(u.modal(mid('settings'),'Aparência e menção',[['banner','URL HTTPS ou REMOVER (opcional)',{required:false,max:1900,value:s.bannerUrl}],['color','Cor hexadecimal (ex.: #107d1f)',{max:7,value:'#'+s.color.toString(16).padStart(6,'0')}],['mention','everyone, here, ID de cargo ou vazio',{required:false,max:40,value:s.mention}],['footer','Rodapé (opcional)',{required:false,max:150,value:s.footer}]]));return true;}
        if(action==='preview'){const p=payload(s,d.media,{preview:true});await i.deferUpdate();try{await i.followUp(p);}catch(e){await i.followUp({content:'⚠️ Não consegui mostrar a prévia: '+String(e.message).slice(0,300),flags:EP});}return true;}
        if(action==='cancel'){drafts.delete(key);await i.update({content:'Editor cancelado.',embeds:[],components:[]});return true;}
        if(action==='confirm'){validateText(s);d.rev++;await i.update({content:`Confirmar ${d.record?'a edição':'a publicação'} em <#${d.channel}>?`,embeds:[],components:[u.row(b(mid('publish'),'Confirmar',3),b(mid('back'),'Voltar'))],allowedMentions:{parse:[]}});return true;}
        if(action==='publish'){
            d.busy=true;try{await i.deferUpdate();const result=await u.locked('comunicado-record:'+(d.record||d.key),()=>publish(i,d));await i.editReply(result);}
            catch(e){if(drafts.has(key)){d.rev++; await i.editReply({...panel(d),content:'⚠️ '+String(e.message).slice(0,400)});}else await i.editReply({content:'⚠️ '+String(e.message).slice(0,400),embeds:[],components:[]});}finally{d.busy=false;}return true;
        }
        if(action==='divider'){if(s.blocks.length>=8)throw Error('Limite de oito seções/divisores.');s.blocks.push({type:'divider'});}
        else if(action==='undo')s.blocks.pop();else if(action==='unlink')s.links.pop();else if(action!=='back')throw Error('Ação desconhecida.');
        d.rev++;await i.update({...panel(d),content:null});return true;
    }
    async function modalHandler(i) {
        if(!i.customId.startsWith('comv2:'))return false;access(i);const [,action,key,rev]=i.customId.split(':');const d=getDraft(i,key,rev),s=d.spec,v=k=>u.value(i,k);
        if(action==='main'){const title=v('title'),body=v('body');if(!title||!body)throw Error('Preencha o título e o conteúdo.');s.title=title;s.body=body;}
        else if(action==='section'){if(s.blocks.length>=8)throw Error('Limite de oito seções/divisores.');const title=v('title'),body=v('body');if(!title||!body)throw Error('Preencha a seção.');s.blocks.push({type:'section',title,body});}
        else if(action==='link'){if(s.links.length>=5)throw Error('Limite de cinco botões.');const label=v('label');if(!label)throw Error('Informe o nome do botão.');s.links.push({label,url:safeUrl(v('url'))});}
        else if(action==='settings'){
            const color=v('color').replace(/^#/,'');if(!/^[0-9a-fA-F]{6}$/.test(color))throw Error('Cor inválida. Exemplo: #107d1f.');
            const mention=v('mention').replace(/^<@&(\d+)>$/,'$1').replace(/^@/,'');if(mention&&!['everyone','here'].includes(mention)&&!/^\d{15,22}$/.test(mention))throw Error('Menção inválida. Use everyone, here ou ID de cargo.');
            const raw=v('banner'),banner=raw&&raw.toUpperCase()!=='REMOVER'?safeUrl(raw,true):'';
            if(raw){d.media=null;s.bannerUrl=banner;}else if(!d.media)s.bannerUrl='';
            s.color=parseInt(color,16);s.mention=mention;s.footer=v('footer');
        }else throw Error('Formulário desconhecido.');
        d.rev++;await i.update({...panel(d),content:null});return true;
    }
    module.exports={definitions,command,button,modalHandler,payload};
};

// V40 — painel de documentos exclusivamente de personagens do roleplay.
__embeddedFactories['documentos']=function(module,exports,require){
 const db=require('./store'),u=require('./util'),cfg=require('./config'),crypto=require('node:crypto');
 const {ActionRowBuilder,UserSelectMenuBuilder,StringSelectMenuBuilder}=require('discord.js');
 const tipos={policial:'Registro policial funcional',funcional:'Identidade funcional',porte:'Porte de arma RP'};
 const corps={PC:'Polícia Civil (PCRS)',BM:'Brigada Militar (BMRS)',PRF:'Polícia Rodoviária Federal',PF:'Polícia Federal'};
 const estados={ativo:'Ativo',suspenso:'Suspenso',revogado:'Revogado',vencido:'Vencido',arquivado:'Arquivado'};
 const isAdmin=i=>!!i.guildId&&(u.adminLevel(i)>=2||__load('economia').adm(i));
 const allowed=(i,t)=>!!i.guildId&&(isAdmin(i)||(t==='porte'&&u.hasRole(i,cfg.POLICIAL_ROLE_IDS.PF)));
 const assertAllowed=(i,t)=>{if(!tipos[t]||!allowed(i,t))throw Error('Sem autorização para administrar este tipo de documento.');};
 const date=ms=>ms?new Date(ms).toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo'}):'Sem vencimento';
 const safe=x=>String(x??'').replace(/[\r\n`*_~<>@]/g,' ').trim();
 const state=(x,now=Date.now())=>x.arquivadoEm?'arquivado':x.status==='revogado'||(x.v41Instituicao&&!x.v41Vinculo)?'revogado':x.validade&&x.validade<=now?'vencido':x.status==='suspenso'&&x.suspensoAte&&x.suspensoAte<=now?'ativo':x.status;
 const documents=(d,uid,rg)=>Object.values(d.documentos||{}).filter(x=>x.uid===uid&&x.rg===rg&&!x.arquivadoEm);
 const groupKey=x=>x.tipo+(x.v41Instituicao?':'+x.v41Instituicao:'');
 const latest=(d,uid,rg,t,inst=null)=>documents(d,uid,rg).filter(x=>x.tipo===t&&(inst===null||x.v41Instituicao===inst)).reverse().sort((a,b)=>b.em-a.em)[0];
 const latestRecord=(d,x)=>documents(d,x.uid,x.rg).filter(z=>groupKey(z)===groupKey(x)).reverse().sort((a,b)=>b.em-a.em)[0];
 const byGroup=xs=>[...new Map(xs.slice().sort((a,b)=>a.em-b.em).map(x=>[groupKey(x),x])).values()];
 const institutionCodes=roles=>Object.keys(INST41).filter(k=>roles.includes(INST41[k][0]));
 const normalized=x=>String(x||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]/g,'');
 function oldCode(x){const a=normalized(x.instituicao);return Object.keys(INST41).find(k=>[normalized(k),normalized(INST41[k][1])].includes(a))||({policiacivil:'PC',pcrs:'PC',brigadamilitar:'BM',bmrs:'BM',policiarodoviariafederal:'PRF',policiafederal:'PF',corpodebombeiros:'CBMRS'}[a]);}
 function institutional(d){return d.v41Institucional??={};}
 function autoEvent(x,acao,motivo,actor=null){x.historico??=[];x.historico.push({acao,autor:actor,em:Date.now(),motivo,validade:x.validade??null});}
 function syncData(d,owner,roles){
  const codes=institutionCodes(roles),alto=roles.includes(ALTO41),all=institutional(d);let rec=all[owner];const approved=p38Keys(owner).filter(k=>p38Approved(d.rgs[k]));
  const existing=Object.values(d.documentos||{}).filter(x=>p38Owner(x.uid)===owner&&['policial','funcional'].includes(x.tipo)&&!x.arquivadoEm);
  if(!rec&&!codes.length&&!alto&&!existing.length)return;
  rec??=all[owner]={codigos:[],alto:false,escolhas:{}};rec.escolhas??={};rec.codigos=codes;rec.alto=alto;
  // Existing manual identities are migrated by recognized institution without discarding sanctions or history.
  for(const x of existing){if(x.v41Instituicao||x.tipo!=='funcional')continue;const code=oldCode(x);if(!code)continue;x.v41Instituicao=code;x.v41Vinculo=false;}
  for(const code of Object.keys(INST41)){
   const isMember=codes.includes(code);let binding=rec.escolhas[code];
   if(binding&&(!approved.includes(binding.uid)||d.rgs[binding.uid].numero!==binding.rg)){delete rec.escolhas[code];binding=null;}
   const old=existing.filter(x=>x.tipo==='funcional'&&x.v41Instituicao===code&&approved.includes(x.uid)&&d.rgs[x.uid].numero===x.rg).reverse().sort((a,b)=>b.em-a.em);
   if(isMember&&!binding){const keys=[...new Set(old.map(x=>x.uid))];const uid=approved.length===1?approved[0]:keys.length===1?keys[0]:null;if(uid)binding=rec.escolhas[code]={uid,rg:d.rgs[uid].numero};}
   let selected=binding&&old.find(x=>x.uid===binding.uid&&x.rg===binding.rg);
   if(isMember&&binding&&!selected){let id;do{id='FUNC-'+crypto.randomBytes(5).toString('hex').toUpperCase();}while(d.documentos[id]);const rg=d.rgs[binding.uid];selected={id,tipo:'funcional',uid:binding.uid,rg:binding.rg,nome:rg.nome,em:Date.now(),validade:null,status:'ativo',emissor:null,instituicao:INST41[code][1],cargo:INST41[code][2]||(alto?'Alto Comando':'Integrante'),matricula:id,v41Instituicao:code,v41Vinculo:true,historico:[]};autoEvent(selected,'emissão automática','Cargo institucional confirmado no Discord.');d.documentos[id]=selected;}
   for(const x of old){const active=!!(isMember&&selected&&selected.id===x.id);if(x.v41Vinculo!==active){x.v41Vinculo=active;autoEvent(x,active?'vínculo restabelecido':'vínculo encerrado',active?'Cargo institucional confirmado.':'Cargo removido ou vínculo transferido.');}if(active){const cargo=INST41[code][2]||(alto?'Alto Comando':'Integrante');if(x.cargo!==cargo){x.cargo=cargo;autoEvent(x,'classificação atualizada',cargo);}x.nome=d.rgs[x.uid].nome;}}
  }
 }
 function syncOwner(owner,roles){const d=db.read(),before=JSON.stringify([d.v41Institucional?.[owner],d.documentos]);syncData(d,owner,roles);if(before!==JSON.stringify([d.v41Institucional?.[owner],d.documentos]))db.write(d);}
 async function syncMember(m){if(m.guild?.id!==G41)return;syncOwner(m.id,roles41(m));}
 let syncing=false,lastFullSync=0;async function syncGuild(g){if(g.id!==G41||syncing)return;syncing=true;try{const ms=await g.members.fetch();const d=db.read(),before=JSON.stringify([d.v41Institucional,d.documentos]);const owners=new Set([...Object.keys(d.v41Institucional||{}),...Object.keys(d.rgs).map(p38Owner),...Object.values(d.documentos||{}).map(x=>p38Owner(x.uid))]);for(const m of ms.values()){const rs=roles41(m);if(institutionCodes(rs).length||rs.includes(ALTO41))owners.add(m.id);}for(const owner of owners)syncData(d,owner,roles41(ms.get(owner)));if(before!==JSON.stringify([d.v41Institucional,d.documentos]))db.write(d);lastFullSync=Date.now();}finally{syncing=false;}}
 async function syncTarget(i,owner){if(i.guildId!==G41)return;try{const m=await i.guild.members.fetch({user:owner,force:true});await syncMember(m);}catch(e){if(e.code===10007)syncOwner(owner,[]);else throw Error('Não foi possível verificar os cargos institucionais. Tente novamente.');}}
 function consulta(uid,rg){const d=db.read(),rec=d.v41Institucional?.[p38Owner(uid)];const codes=rec?.codigos||[];const assigned=codes.filter(c=>rec.escolhas?.[c]?.uid===uid&&rec.escolhas[c].rg===rg);const pending=codes.filter(c=>!rec.escolhas?.[c]);const fields=[{name:'🏛️ Vínculo institucional (Discord)',value:(codes.map(c=>INST41[c][1]).join(' • ')||'Nenhum cargo institucional identificado.')+(rec?.alto?'\nClassificação do membro: Alto Comando':'')+(assigned.length?'\nVínculo neste RG: '+assigned.map(c=>INST41[c][1]).join(' • '):'')+(pending.length?'\nAguardando seleção do RG.':'')+'\n-# Cargos pertencem ao membro; a funcional pertence ao personagem.'}];const fs=byGroup(documents(d,uid,rg).filter(x=>x.tipo==='funcional'&&x.v41Instituicao));if(!fs.length)fields.push({name:'🪪 Identidade funcional',value:'Não emitida automaticamente para este RG.'});else for(let j=0;j<fs.length;j+=4)fields.push({name:'🪪 Identidade funcional'+(j?' • continuação':''),value:fs.slice(j,j+4).map(x=>`**${safe(x.instituicao).slice(0,70)}** — ${estados[state(x)]} • ${safe(x.cargo).slice(0,35)}\nMatrícula: \`${safe(x.matricula).slice(0,30)}\` • Emissão: ${date(x.em)} • ${x.validade?date(x.validade):'Vínculo institucional'}`).join('\n')});const x=latest(d,uid,rg,'porte');fields.push({name:tipos.porte,value:x?`**${estados[state(x)]}** • \`${x.id}\`\nEmissão: ${date(x.em)} • Validade: ${date(x.validade)}${x.suspensoAte&&state(x)==='suspenso'?`\nSuspenso até: ${date(x.suspensoAte)}`:''}`:'Não registrado.'});return fields;}
 const button=(id,label,emoji,style=u.ButtonStyle.Secondary)=>u.button('doc39:'+id,label,style,emoji);
 function visual(title,lines,rows=[]){return {flags:32768|64,components:[{type:17,accent_color:0x1f3a70,components:[{type:10,content:'# '+title},{type:14,divider:true,spacing:1},{type:10,content:lines},...(rows.length?[{type:14,divider:true,spacing:1},...rows.map(x=>x.toJSON())]:[]),{type:14,divider:true,spacing:1},{type:10,content:'-# Gramado Brasil Roleplay • Documentos exclusivamente RP'}]}],allowedMentions:{parse:[]}};}
 const requirePanel=i=>{if(!Object.keys(tipos).some(t=>allowed(i,t)))throw Error('Sem autorização para o painel de documentos.');};
 const current=(d,x)=>!x.arquivadoEm&&p38Approved(d.rgs[x.uid])&&d.rgs[x.uid].numero===x.rg;
 const records=(d,i)=>Object.values(d.documentos||{}).filter(x=>tipos[x.tipo]&&allowed(i,x.tipo));
 const modes=['list','manage'], filters=['all',...Object.keys(tipos)];
 const short={policial:'Registro policial',funcional:'Identidade funcional',porte:'Porte de arma RP'};
 const icons={policial:'🚓',funcional:'🪪',porte:'📋'};
 const actions={suspender:'Suspender',reativar:'Reativar',revogar:'Revogar',renovar:'Renovar'};
 const newer=(a,b)=>b.em-a.em;
 const timestamp=ms=>ms?`<t:${Math.floor(ms/1000)}:f>`:'—';
 const nav=(id,label,emoji)=>button(id,label,emoji);
 function select(id,placeholder,options){return new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId('doc39:'+id).setPlaceholder(placeholder).addOptions(options));}
 function show(i,title,text,rows=[],update=true){const p=visual(title,text,rows);return update?i.update({...p,flags:32768}):i.reply(p);}
 function stats(d,i){const lines=[];if(isAdmin(i)){const rs=Object.values(d.v41Institucional||{});lines.push('🚓 **Policiais ativos:** `'+rs.filter(r=>r.codigos.some(c=>['PC','BM','PRF','PF'].includes(c))).length+'`','👑 **Alto Comando:** `'+rs.filter(r=>r.alto).length+'`',...Object.keys(INST41).map(c=>`${INST41[c][1]}: \`${rs.filter(r=>r.codigos.includes(c)).length}\``));}for(const t of ['funcional','porte'].filter(t=>allowed(i,t))){const xs=records(d,i).filter(x=>x.tipo===t&&(t!=='funcional'||x.v41Instituicao)),active=xs.filter(x=>current(d,x)&&latestRecord(d,x)?.id===x.id&&state(x)==='ativo');lines.push(`${icons[t]} **${short[t]}** • Pessoas ativas: \`${new Set(active.map(x=>p38Owner(x.uid))).size}\` • Documentos: \`${active.length}\`\nSuspensos: \`${xs.filter(x=>current(d,x)&&latestRecord(d,x)?.id===x.id&&state(x)==='suspenso').length}\` • Histórico: \`${xs.length}\``);}return lines.join('\n');}
 function root(i,update=false){requirePanel(i);const v=i.user.id;const rows=[u.row(button(`new:porte:${v}`,'Emitir porte','📋',u.ButtonStyle.Primary),...(isAdmin(i)?[u.button(`f41:${v}:admin`,'Vincular personagem',u.ButtonStyle.Secondary,'👤')]:[])),u.row(nav('manage:'+v,'Gerenciar documentos','⚙️'),nav('list:'+v,'Consultar cadastros','📑'),nav('home:'+v,'Atualizar','🔄'))];return show(i,'🪪 Central de documentos','## Visão geral\n'+stats(db.read(),i)+'\n\n-# Identificação por cargo; emissão automática de funcionais por RG. Porte permanece manual.'+(isAdmin(i)?'\n-# '+(lastFullSync?'Última sincronização completa: <t:'+Math.floor(lastFullSync/1000)+':R>':'Sincronização completa ainda não confirmada; os números institucionais podem estar desatualizados.'):'') ,rows,update);}
 async function painel(i){return root(i);}
 function eligible(d,i,mode,filter){if(!modes.includes(mode)||!filters.includes(filter))throw Error('Filtro inválido.');if(filter!=='all')assertAllowed(i,filter);return records(d,i).filter(x=>(filter==='all'||x.tipo===filter)&&(mode==='list'||(current(d,x)&&latestRecord(d,x)?.id===x.id&&x.tipo!=='policial'&&(x.tipo!=='funcional'||x.v41Instituicao))));}
 function groups(xs){const by=new Map();for(const x of xs.sort(newer)){const owner=p38Owner(x.uid);if(!by.has(owner))by.set(owner,[]);by.get(owner).push(x);}return [...by.entries()].sort((a,b)=>String(a[1][0].nome).localeCompare(String(b[1][0].nome),'pt-BR')||a[0].localeCompare(b[0]));}
 function memberList(i,mode,filter='all',page=0){requirePanel(i);const d=db.read(),g=groups(eligible(d,i,mode,filter)),v=i.user.id,n=8,pages=Math.max(1,Math.ceil(g.length/n));page=Math.max(0,Math.min(pages-1,Number(page)||0));const chunk=g.slice(page*n,(page+1)*n);const rows=[u.row(...filters.filter(t=>t==='all'||allowed(i,t)).map(t=>button(`page:${v}:${mode}:${t}:0`,t==='all'?'Todos':short[t],t==='all'?'📑':icons[t],t===filter?u.ButtonStyle.Primary:u.ButtonStyle.Secondary)))];if(chunk.length)rows.push(select(`member:${v}:${mode}:${filter}`,'Selecione a pessoa',chunk.map(([owner,xs])=>({label:(safe(xs[0].nome).slice(0,80)||'Personagem')+' • '+owner.slice(-4),description:[...new Set(xs.map(x=>short[x.tipo]))].join(' / ').slice(0,100),value:owner}))));rows.push(u.row(...(page?[nav(`page:${v}:${mode}:${filter}:${page-1}`,'Anterior','⬅️')]:[]),...(page+1<pages?[nav(`page:${v}:${mode}:${filter}:${page+1}`,'Próxima','➡️')]:[]),nav('home:'+v,'Voltar','↩️')));const lines=chunk.map(([owner,xs])=>{const names=[...new Set(xs.map(x=>safe(x.nome).slice(0,55)))].slice(0,3).join(' / ');return `**<@${owner}>** • ${names}\n-# ${[...new Set(xs.map(x=>short[x.tipo]))].join(' • ')}`;}).join('\n\n');return show(i,mode==='list'?'📑 Consultar cadastros':'⚙️ Gerenciar documentos',`**${filter==='all'?'Todos os documentos':short[filter]}** • ${g.length} pessoa(s) • Página ${page+1}/${pages}\n\n${lines||'Nenhuma pessoa cadastrada neste filtro.'}`,rows);}
 function member(i,mode,filter,owner,page=0){requirePanel(i);const d=db.read(),xs=eligible(d,i,mode,filter).filter(x=>p38Owner(x.uid)===owner),v=i.user.id;if(!xs.length)throw Error('Nenhum cadastro disponível para esta pessoa.');const map=new Map();for(const x of xs.sort(newer)){const key=x.uid+'|'+x.rg;if(!map.has(key))map.set(key,x);}const gs=[...map.values()].sort((a,b)=>p38Slot(a.uid)-p38Slot(b.uid)||newer(a,b));if(gs.length===1)return profile(i,mode,filter,gs[0].id);const pages=Math.ceil(gs.length/10);page=Math.max(0,Math.min(pages-1,Number(page)||0));const chunk=gs.slice(page*10,page*10+10);const rows=[select(`profile:${v}:${mode}:${filter}:${owner}`,'Selecione o personagem',chunk.map(x=>({label:`Personagem ${p38Slot(x.uid)} • ${safe(x.nome).slice(0,65)}`,description:current(d,x)?'RG atual':'Cadastro histórico / arquivado',value:x.id}))),u.row(...(page?[nav(`mp:${v}:${mode}:${filter}:${owner}:${page-1}`,'Anterior','⬅️')]:[]),...(page+1<pages?[nav(`mp:${v}:${mode}:${filter}:${owner}:${page+1}`,'Próxima','➡️')]:[]),nav(`page:${v}:${mode}:${filter}:0`,'Voltar','↩️'))];return show(i,'👤 Selecionar personagem',`**Membro:** <@${owner}>\nSelecione o personagem correspondente. Página ${page+1}/${pages}.`,rows);}
 function anchor(d,i,id){const x=d.documentos?.[id];if(!x)throw Error('Cadastro não encontrado.');assertAllowed(i,x.tipo);return x;}
 function profile(i,mode,filter,id,update=true){requirePanel(i);const d=db.read(),a=anchor(d,i,id),v=i.user.id;const xs=eligible(d,i,mode,'all').filter(x=>x.uid===a.uid&&x.rg===a.rg);if(!xs.length)throw Error('Cadastro não disponível.');const docs=byGroup(xs);const rows=[select(`doc:${v}:${mode}:${filter}:${a.id}`,mode==='list'?'Escolha o documento para ver o histórico':'Escolha o documento para gerenciar',docs.map(x=>({label:(short[x.tipo]+(x.v41Instituicao?' • '+INST41[x.v41Instituicao][1]:'')).slice(0,100),description:estados[state(x)]||'Desconhecido',value:x.id}))),u.row(...(new Set(eligible(d,i,mode,filter).filter(x=>p38Owner(x.uid)===p38Owner(a.uid)).map(x=>x.uid+'|'+x.rg)).size>1?[nav(`mp:${v}:${mode}:${filter}:${p38Owner(a.uid)}:0`,'Personagens','👤')]:[]),nav(`page:${v}:${mode}:${filter}:0`,'Voltar à lista','↩️'))];const lines=docs.map(x=>`${icons[x.tipo]} **${short[x.tipo]}** • ${estados[state(x)]}\n${x.tipo==='porte'?'':`${safe(x.instituicao).slice(0,70)} • ${safe(x.cargo).slice(0,70)}\n`}Emissão: ${date(x.em)} • Validade: ${date(x.validade)}${x.suspensoAte&&state(x)==='suspenso'?`\nSuspenso até: ${timestamp(x.suspensoAte)}`:''}`).join('\n\n');return show(i,'👤 Perfil de documentos',`**Membro:** <@${p38Owner(a.uid)}>\n**Personagem ${p38Slot(a.uid)}:** ${safe(d.rgs[a.uid]?.numero===a.rg?d.rgs[a.uid].nome:a.nome)}\n${current(d,a)?'Cadastro vinculado ao RG atual.':'Cadastro histórico / arquivado.'}\n\n${lines}`,rows,update);}
 function history(i,id,page=0){const d=db.read(),a=anchor(d,i,id),v=i.user.id;const xs=records(d,i).filter(x=>x.uid===a.uid&&x.rg===a.rg&&groupKey(x)===groupKey(a)).sort(newer);const events=xs.flatMap(x=>[...(x.historico||[]).map(h=>({...h})),...(x.arquivadoEm?[{acao:'arquivamento',autor:x.arquivadoPor,em:x.arquivadoEm,motivo:'RG excluído'}]:[])]).sort((a,b)=>b.em-a.em);const pages=Math.max(1,Math.ceil(events.length/6));page=Math.max(0,Math.min(pages-1,Number(page)||0));const lines=events.slice(page*6,page*6+6).map(h=>`**${safe(h.acao)}** • ${timestamp(h.em)}\nResponsável: ${h.autor?p38Mention(h.autor):'Sistema automático'}\nJustificativa: ${safe(h.motivo).slice(0,250)||'—'}${h.validade?`\nValidade registrada: ${date(h.validade)}`:''}${h.suspensoAte?`\nSuspensão até: ${timestamp(h.suspensoAte)}`:''}`).join('\n\n');return show(i,'📜 Histórico • '+short[a.tipo]+(a.v41Instituicao?' • '+INST41[a.v41Instituicao][1]:''),`**Membro:** <@${p38Owner(a.uid)}>\n**Personagem ${p38Slot(a.uid)}:** ${safe(a.nome)}\n${xs.length} emissão(ões) • ${events.length} evento(s) • Página ${page+1}/${pages}\n\n${lines||'Sem eventos registrados.'}`, [u.row(...(page?[nav(`hist:${v}:${id}:${page-1}`,'Anterior','⬅️')]:[]),...(page+1<pages?[nav(`hist:${v}:${id}:${page+1}`,'Próxima','➡️')]:[]),nav(`back:${v}:list:${a.tipo}:${id}`,'Voltar ao perfil','↩️'))]);}
 function permittedActions(st,x){if(x?.v41Instituicao&&!x.v41Vinculo)return [];if(x?.v41Instituicao&&st==='revogado')return ['reativar'];return st==='ativo'?['suspender','revogar','renovar']:st==='suspenso'?['reativar','revogar','renovar']:st==='vencido'?['revogar','renovar']:[];}
 function manageable(d,i,id){const x=anchor(d,i,id);if(x.tipo==='policial'||(x.tipo==='funcional'&&!x.v41Instituicao))throw Error('Cadastro antigo somente para consulta.');if(!current(d,x)||latestRecord(d,x)?.id!==id)throw Error('Documento arquivado ou substituído. Volte à lista.');return x;}
 function manageDoc(i,id){const d=db.read(),x=manageable(d,i,id),v=i.user.id,st=state(x);const rows=[u.row(...Object.keys(actions).map(a=>button(`act:${v}:${id}:${a}`,actions[a],{suspender:'⏸️',reativar:'▶️',revogar:'❌',renovar:'🔄'}[a],a==='revogar'?u.ButtonStyle.Danger:u.ButtonStyle.Primary).setDisabled(!permittedActions(st,x).includes(a)))),u.row(nav(`back:${v}:manage:${x.tipo}:${id}`,'Voltar ao perfil','↩️'))];return show(i,'⚙️ Gerenciar '+short[x.tipo]+(x.v41Instituicao?' • '+INST41[x.v41Instituicao][1]:''),`**Membro:** <@${p38Owner(x.uid)}>\n**Personagem ${p38Slot(x.uid)}:** ${safe(x.nome)}\n**Situação:** ${estados[st]}\n**Validade:** ${date(x.validade)}${st==='suspenso'&&x.suspensoAte?`\n**Suspenso até:** ${timestamp(x.suspensoAte)}`:''}\n\nSelecione a ação desejada.`,rows);}
 function selectUser(i,t){assertAllowed(i,t);return i.reply(visual('Selecionar titular','Escolha o jogador para emitir o documento.',[new ActionRowBuilder().addComponents(new UserSelectMenuBuilder().setCustomId(`doc39:user:${t}:${i.user.id}`).setPlaceholder('Selecione o jogador'))]));}
 function selectRG(i,t,owner){assertAllowed(i,t);const d=db.read();const options=p38Keys(owner).filter(k=>p38Approved(d.rgs[k])).map(k=>({label:safe(d.rgs[k].nome).slice(0,70)||'Personagem',description:`Personagem ${p38Slot(k)} • RG ${d.rgs[k].numero}`.slice(0,100),value:k}));if(!options.length)throw Error('Este jogador não possui RG aprovado.');return i.reply(visual('Selecionar personagem','O documento será exclusivo do RG escolhido.',[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(`doc39:rg:${t}:${i.user.id}:${owner}`).setPlaceholder('Selecione o RG').addOptions(options))]));}
 function form(i,t,uid){assertAllowed(i,t);const rg=u.mustApprovedRG(db.read(),uid);const fields=t==='porte'?[['dias','Validade em dias de RP',{max:4}],['motivo','Justificativa de emissão (RP)',{max:250,long:true}]]:[['instituicao',t==='policial'?'Corporação: PC, BM, PRF ou PF':'Instituição ou corporação',{max:70}],['cargo','Cargo ou patente',{max:70}],['matricula','Matrícula (opcional; gera automaticamente)',{max:30,required:false}],['dias','Validade em dias (vazio = indeterminada)',{max:4,required:false}]];return i.showModal(u.modal(`doc39:issue:${t}:${i.user.id}:${uid}:${rg.numero}`,tipos[t],fields));}
 function days(s,required){if(!s&&!required)return null;if(!/^\d{1,4}$/.test(s)||+s<1||+s>3650)throw Error('Informe uma validade entre 1 e 3650 dias de RP.');return +s;}
 function issue(d,{t,uid,number,actor,instituicao,cargo,matricula,prazo,motivo}){const rg=u.mustApprovedRG(d,uid);if(rg.numero!==number)throw Error('RG substituído. Abra um novo formulário.');d.documentos??={};const old=documents(d,uid,number).find(x=>x.tipo===t&&['ativo','suspenso'].includes(state(x)));if(old)throw Error('Já existe documento deste tipo. Use Gerenciar documentos.');if(matricula&&Object.values(d.documentos).some(x=>x.matricula&&x.matricula.toUpperCase()===matricula.toUpperCase()&&x.uid!==uid&&x.instituicao===instituicao&&!['revogado','arquivado'].includes(state(x))))throw Error('Matrícula já utilizada nesta instituição.');let id;do{id=({policial:'POLREG',funcional:'FUNC',porte:'PORTE'}[t])+'-'+crypto.randomBytes(5).toString('hex').toUpperCase();}while(d.documentos[id]);const now=Date.now();const doc={id,tipo:t,uid,rg:number,nome:rg.nome,em:now,validade:prazo?now+prazo*86400000:null,status:'ativo',emissor:actor,instituicao,cargo,matricula:t==='porte'?null:(matricula||id),motivo,historico:[{acao:'emissão',autor:actor,em:now,motivo,validade:prazo?now+prazo*86400000:null}]};d.documentos[id]=doc;return doc;}
 function change(d,id,acao,motivo,prazo,actor){const x=d.documentos?.[id];if(!x||!current(d,x))throw Error('Documento indisponível ou RG substituído.');if(latestRecord(d,x)?.id!==x.id)throw Error('Documento substituído por emissão mais recente.');const st=state(x),now=Date.now();if(!permittedActions(st,x).includes(acao))throw Error('Ação indisponível para a situação atual.');if(prazo!=null&&(!Number.isInteger(prazo)||prazo<1||prazo>3650))throw Error('Prazo inválido.');if(acao==='suspender'){x.status='suspenso';x.suspensoAte=prazo?now+prazo*86400000:null;}else if(acao==='reativar'){x.status='ativo';x.suspensoAte=null;}else if(acao==='revogar'){x.status='revogado';x.suspensoAte=null;}else if(acao==='renovar'){if(!prazo)throw Error('Informe a nova validade em dias.');x.validade=now+prazo*86400000;if(x.status!=='suspenso'||(x.suspensoAte&&x.suspensoAte<=now)){x.status='ativo';x.suspensoAte=null;}}x.historico??=[];x.historico.push({acao,autor:actor,em:now,motivo,validade:x.validade,suspensoAte:x.suspensoAte??null,dias:prazo??null});return x;}
 async function audit(i,x,acao,motivo){await __load('police').log(i.client,i,'/painel documentos • '+acao,'Concluído',{alvo_id:x.uid,codigo:x.id,detalhes:`${tipos[x.tipo]} | RG ${x.rg} | ${motivo||''}`});}
 async function dispatch(i){const [,action,tOrViewer,vOrOwner,...rest]=i.customId.split(':');const viewer=['new','user','rg','issue'].includes(action)?vOrOwner:tOrViewer;if(i.user.id!==viewer||!i.guildId)throw Error('Este painel pertence a outro usuário.');
 if(['new','user','rg','issue'].includes(action)&&tOrViewer!=='porte')throw Error('A emissão funcional agora é automática pelo cargo.');
 if(action==='new'&&i.isButton())return selectUser(i,tOrViewer);
 if(action==='user'&&i.isUserSelectMenu())return selectRG(i,tOrViewer,i.values[0]);
 if(action==='rg'&&i.isStringSelectMenu()){const key=i.values[0];if(p38Owner(key)!==rest[0])throw Error('Personagem inválido.');return form(i,tOrViewer,key);}
 if(action==='issue'&&i.isModalSubmit()){const t=tOrViewer,uid=rest[0],number=rest.slice(1).join(':');assertAllowed(i,t);const val=k=>u.value(i,k);const prazo=days(val('dias'),t==='porte');let instituicao='Polícia Federal / administração RP',cargo='',matricula='',motivo='Emissão funcional RP';if(t!=='porte'){instituicao=safe(val('instituicao'));cargo=safe(val('cargo'));matricula=safe(val('matricula'));if(instituicao.length<2||cargo.length<2)throw Error('Informe instituição e cargo.');if(t==='policial'){const code=instituicao.toUpperCase();if(!corps[code])throw Error('Corporação inválida: use PC, BM, PRF ou PF.');instituicao=corps[code];}}else{motivo=safe(val('motivo'));if(motivo.length<5)throw Error('Informe a justificativa de emissão no RP.');}const x=db.update(d=>issue(d,{t,uid,number,actor:i.user.id,instituicao,cargo,matricula,prazo,motivo}));await i.reply(visual('✅ Documento registrado',`**${tipos[t]}** • \`${x.id}\`\nTitular: ${safe(x.nome)} • RG \`${x.rg}\`\nValidade: ${date(x.validade)}\nDisponível no /policial consultar.`));await audit(i,x,'emitir',motivo);return;}
 requirePanel(i);
 if(action==='home'&&i.isButton())return root(i,true);
 if(modes.includes(action)&&i.isButton())return memberList(i,action);
 if(action==='page'&&i.isButton())return memberList(i,vOrOwner,rest[0],rest[1]);
 if(action==='member'&&i.isStringSelectMenu())return member(i,vOrOwner,rest[0],i.values[0]);
 if(action==='mp'&&i.isButton())return member(i,vOrOwner,rest[0],rest[1],rest[2]);
 if(action==='profile'&&i.isStringSelectMenu()){const d=db.read(),x=anchor(d,i,i.values[0]);if(p38Owner(x.uid)!==rest[1])throw Error('Personagem inválido.');return profile(i,vOrOwner,rest[0],x.id);}
 if(action==='back'&&i.isButton())return profile(i,vOrOwner,rest[0],rest[1]);
 if(action==='doc'&&i.isStringSelectMenu()){const d=db.read(),a=anchor(d,i,rest[1]),x=anchor(d,i,i.values[0]);if(a.uid!==x.uid||a.rg!==x.rg||!eligible(d,i,vOrOwner,'all').some(z=>z.id===x.id))throw Error('Documento inválido.');return vOrOwner==='list'?history(i,x.id):manageDoc(i,x.id);}
 if(action==='hist'&&i.isButton())return history(i,vOrOwner,rest[0]);
 if(action==='act'&&i.isButton()){const x=manageable(db.read(),i,vOrOwner),acao=rest[0];if(!permittedActions(state(x),x).includes(acao))throw Error('Ação indisponível.');const fields=[['motivo','Justificativa',{max:250,long:true}]];if(acao==='renovar'||acao==='suspender')fields.push(['dias',acao==='renovar'?'Nova validade em dias':'Dias de suspensão (vazio = indefinida)',{max:4,required:acao==='renovar'}]);return i.showModal(u.modal(`doc39:apply:${viewer}:${x.id}:${acao}`,actions[acao]+' documento',fields));}
 if(action==='apply'&&i.isModalSubmit()){const existing=anchor(db.read(),i,vOrOwner);if(existing.v41Instituicao)await syncTarget(i,p38Owner(existing.uid));const acao=rest[0],motivo=safe(u.value(i,'motivo'));if(motivo.length<5)throw Error('Informe uma justificativa.');const prazo=['renovar','suspender'].includes(acao)?days(u.value(i,'dias'),acao==='renovar'):null;const x=db.update(d=>{const doc=manageable(d,i,vOrOwner);return change(d,doc.id,acao,motivo,prazo,i.user.id);});await i.reply(visual('✅ Documento atualizado',`**Membro:** <@${p38Owner(x.uid)}>\n**Personagem ${p38Slot(x.uid)}:** ${safe(x.nome)}\n**${short[x.tipo]}:** ${estados[state(x)]}\nValidade: ${date(x.validade)}${x.suspensoAte?`\nSuspenso até: ${timestamp(x.suspensoAte)}`:''}\nJustificativa: ${motivo}`, [u.row(nav(`back:${viewer}:manage:${x.tipo}:${x.id}`,'Voltar ao perfil','↩️'),nav('home:'+viewer,'Central de documentos','🪪'))]));await audit(i,x,acao,motivo);return;}
 throw Error('Controle inválido ou expirado.');}
 async function bindingPanel(i,owner,admin){await syncTarget(i,owner);const d=db.read(),r=d.v41Institucional?.[owner],codes=(r?.codigos||[]).filter(c=>!r.escolhas?.[c]);if(!codes.length)return u.reply(i,'Nenhuma instituição aguardando escolha de personagem.');const v=i.user.id;return i.reply(visual('👤 Vincular identidade funcional',`Membro: <@${owner}>\nEscolha a instituição e o RG correspondente.`,[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(`f41:${v}:inst:${owner}:${admin?'a':'s'}`).setPlaceholder('Instituição').addOptions(codes.map(c=>({label:INST41[c][1],value:c}))))]));}
 async function offerBinding(i){try{await syncTarget(i,i.user.id);const d=db.read(),r=d.v41Institucional?.[i.user.id];if(!r?.codigos.some(c=>!r.escolhas?.[c])||!p38Keys(i.user.id).some(k=>p38Approved(d.rgs[k])))return;await i.followUp(visual('🪪 Funcional pendente','Escolha qual personagem representa sua instituição.',[u.row(u.button(`f41:${i.user.id}:self`,'Vincular personagem',u.ButtonStyle.Primary,'👤'))]));}catch(e){console.warn('[V41 vínculo RG]',e.message);}}
 async function bindDispatch(i){const [,viewer,action,owner,mode,code]=i.customId.split(':');if(i.user.id!==viewer||i.guildId!==G41)throw Error('Painel de outro usuário.');if(action==='admin'){if(!isAdmin(i))throw Error('Sem autorização.');return i.reply(visual('Vincular personagem','Selecione o membro.',[new ActionRowBuilder().addComponents(new UserSelectMenuBuilder().setCustomId(`f41:${viewer}:member`).setPlaceholder('Selecione o membro'))]));}if(action==='self')return bindingPanel(i,viewer,false);if(action==='member'){if(!isAdmin(i))throw Error('Sem autorização.');return bindingPanel(i,i.values[0],true);}if(mode==='a'?!isAdmin(i):owner!==viewer)throw Error('Sem autorização.');if(action==='inst'){const c=i.values[0],d=db.read(),r=d.v41Institucional?.[owner];if(!r?.codigos.includes(c)||r.escolhas?.[c])throw Error('Vínculo indisponível.');const xs=p38Keys(owner).filter(k=>p38Approved(d.rgs[k]));if(!xs.length)throw Error('Nenhum RG aprovado.');return i.reply(visual('Escolher personagem',INST41[c][1],[new ActionRowBuilder().addComponents(new StringSelectMenuBuilder().setCustomId(`f41:${viewer}:rg:${owner}:${mode}:${c}`).setPlaceholder('Personagem').addOptions(xs.map(k=>({label:`Personagem ${p38Slot(k)} • ${safe(d.rgs[k].nome).slice(0,65)}`,value:k}))))]));}if(action==='rg'){await syncTarget(i,owner);const k=i.values[0];db.update(d=>{const r=d.v41Institucional?.[owner];if(!r?.codigos.includes(code)||r.escolhas?.[code]||!p38Keys(owner).includes(k)||!p38Approved(d.rgs[k]))throw Error('Vínculo ou RG indisponível.');r.escolhas[code]={uid:k,rg:d.rgs[k].numero};syncData(d,owner,[...r.codigos.map(c=>INST41[c][0]),...(r.alto?[ALTO41]:[])]);});return u.reply(i,'Identidade funcional vinculada ao personagem escolhido.');}throw Error('Controle inválido.');}
 // V46: consulta de identidade funcional própria ou de outro membro, somente leitura.
 async function funcional(i){
  if(i.guildId!==G41)throw Error('Este comando é exclusivo do Gramado Brasil Roleplay.');
  const owner=i.options.getUser('pessoa')?.id||i.user.id,slot=i.options.getInteger('personagem'),self=owner===i.user.id;
  if(slot!=null&&![1,2].includes(slot))throw Error('Personagem inválido.');
  await i.deferReply({flags:64});
  await syncTarget(i,owner);
  const d=db.read(),rec=d.v41Institucional?.[owner];
  const keys=p38Keys(owner).filter(k=>p38Approved(d.rgs[k])&&(slot==null||p38Slot(k)===slot));
  const pending=(rec?.codigos||[]).filter(c=>!rec.escolhas?.[c]);
  const text=content=>({type:10,content}),sep=()=>({type:14,divider:true,spacing:1});
  const parts=[text('# 🪪 Identidade funcional'),text('-# Gramado Brasil Roleplay • Registro institucional'),sep(),text(`**Titular:** <@${owner}>`)];
  if(!keys.length)parts.push(text(slot==null?(self?'Nenhum RG aprovado. Solicite seu RG antes de vincular uma funcional.':'O membro não possui RG aprovado.'):`Personagem ${slot} não possui RG aprovado.`));
  for(const uid of keys){
   const rg=d.rgs[uid],docs=byGroup(documents(d,uid,rg.numero).filter(x=>x.tipo==='funcional'&&x.v41Instituicao));
   parts.push(sep(),text(`## 👤 Personagem ${p38Slot(uid)}
**Nome:** ${safe(rg.nome).slice(0,100)}
**RG:** \`${safe(rg.numero).slice(0,40)}\``));
   if(!docs.length)parts.push(text('Nenhuma identidade funcional emitida para este personagem.'));
   for(const x of docs){
    const st=state(x),label={ativo:'🟢 Ativa',suspenso:'🟡 Suspensa',revogado:'🔴 Revogada',vencido:'🔴 Vencida',arquivado:'⚪ Arquivada'}[st]||'Indisponível';
    parts.push(text(`### ${safe(x.instituicao).slice(0,100)}
**Classificação:** ${safe(x.cargo).slice(0,70)||'Integrante'}
**Matrícula:** \`${safe(x.matricula||x.id).slice(0,60)}\`
**Emissão:** ${date(x.em)}
**Validade:** ${x.validade?date(x.validade):'Vínculo institucional'}
**Situação:** ${label}${st==='suspenso'&&x.suspensoAte?'\n**Suspensa até:** '+date(x.suspensoAte):''}`));
   }
  }
  if(pending.length){
   parts.push(sep(),text('**Vínculo pendente**\n'+pending.map(c=>INST41[c][1]).join(' • ')+'\n'+(p38Keys(owner).some(k=>p38Approved(d.rgs[k]))?(self?'Selecione qual personagem representa sua instituição.':'Aguardando seleção de personagem pelo titular.'):'Aguardando aprovação de RG.')));
   if(self&&p38Keys(owner).some(k=>p38Approved(d.rgs[k])))parts.push(u.row(u.button(`f41:${owner}:self`,'Vincular personagem',u.ButtonStyle.Primary,'👤')).toJSON());
  }
  parts.push(sep(),text('-# Documento exclusivamente RP • Consulta de identidade funcional • Gramado Brasil Roleplay'));
  // Discord limits total Text Display content per message to 4000 characters.
  const pages=[];let page=[],len=0;
  for(const part of parts){const size=part.content?.length||0;if(len+size>3700||page.length>=30){pages.push(page);page=[text('# 🪪 Identidade funcional • Continuação'),text(`**Titular:** <@${owner}>`)];len=page.reduce((n,p)=>n+p.content.length,0);}page.push(part);len+=size;}
  if(page.length)pages.push(page);
  const payload=(components,extra=0)=>({flags:32768|extra,components:[{type:17,accent_color:0x1f3a70,components}],allowedMentions:{parse:[]}});
  await i.editReply(payload(pages[0]));
  for(const p of pages.slice(1))await i.followUp(payload(p,64));
 }
 module.exports={painel,dispatch,consulta,issue,change,state,allowed,syncData,syncOwner,syncMember,syncGuild,syncTarget,offerBinding,bindDispatch,funcional};
};

function p38BankControl(id){return /^eco:(?:rank43|atualizar|p38switch|pix|pix_person|pix_company|pix_company_page|pix_company_recipient|pix_page|pix_manual|pix_recipient|pixform|pixok|pixno|extrato|multas|pagarmulta|choosefine|multaform|fineconfirm|finepay|fine_pay|multapay|pagar|invest|consultabvg|wallet|orders|bvginstrucoes|buy|sell|chooseasset|tradeform|instantform|tradeok|tradeno|trade|orderform|ordercancel|cancelorder|cancelorderform|v35_center|v35_fixed|v35_fixedpage|v35_crypto|v35_cryptopage|v35_cryptorefresh|v35_cwallet|v35_chist|v35_salary|v35_apply|v35_redeem|v35_cb|v35_cs|v35_ct|v35_chart|v35_yes|v35_no|v35_product|v35_coin|v35_applyform|v35_redeemform|v35_coinform)(?::|$)/.test(id);}
async function p38Dispatch(i,db,rg,economia){
                if(!i.isChatInputCommand()&&typeof i.customId==='string'&&i.customId.startsWith('p38')){
                    const raw=i.customId;let m;
                    if((m=/^p38b([12]):([\w]{1,20}):(eco:.+)$/.exec(raw))){
                        const key=p38Key(i.user.id,Number(m[1])),a=db.read().economia?.contas?.[key];
                        if(!a||a.numero!==m[2])throw Error('Este painel pertence a uma conta encerrada ou substituída. Use /banco consultar.');
                        if(!p38BankControl(m[3]))throw Error('Controle não pertence ao painel bancário pessoal.');
                        const ctx=p38Scope(i,key,`p38b${m[1]}:${m[2]}:`,m[3]);
                        if(i.isButton())await economia.button(ctx);else if(i.isStringSelectMenu()||i.isUserSelectMenu()||i.isRoleSelectMenu())await economia.select(ctx);else if(i.isModalSubmit())await economia.modalHandler(ctx);return true;
                    }
                    if((m=/^p38open([12]):(eco:p38(?:open:[12]|switch))$/.exec(raw))){if(!i.isButton())throw Error('Ação inválida.');if(m[2].startsWith('eco:p38open:')&&m[2].slice(-1)!==m[1])throw Error('Personagem incorreto.');await economia.button(p38Scope(i,p38Key(i.user.id,Number(m[1])),`p38open${m[1]}:`,m[2]));return true;}
                    if((m=/^p38r2:(rg1:novo:\d{22}|rg2|rg_continuar)$/.exec(raw))){const ctx=p38Scope(i,p38Key(i.user.id,2),'p38r2:',m[1]);if(i.isButton())await rg.button(ctx);else if(i.isModalSubmit())await rg.modalHandler(ctx);return true;}
                }


 return false;
}

// V42 — Central de suporte. Armazenamento e permissões independentes dos demais módulos.
__embeddedFactories['tickets42']=function(module,exports,require){
 const db=require('./store'),cfg=require('./config'),dis=require('./disciplina');
 const C=Object.freeze({category:'1579370340969357472',support:'1529857773775360251',ratings:'1529645518471303259',logs:'1579370630804017212'});
 const cats={denuncia:['🚨','Denúncias',0xed4245,'Reporte violações das regras ou irregularidades na comunidade.','Identifique os envolvidos, descreva os acontecimentos, informe quando ocorreram e apresente evidências.'],apelacao:['⚖️','Apelações',0xe0ad49,'Solicite a revisão de uma punição aplicada em sua conta.','Informe a punição, explique sua versão dos fatos e apresente evidências. A revisão não garante a revogação.'],tecnico:['🔧','Suporte técnico',0x5865f2,'Receba auxílio com erros no bot, comandos e sistemas do servidor.','Informe o comando ou sistema afetado, como ocorreu o erro e envie capturas, se possível. Nunca envie senhas ou tokens.'],outros:['📋','Outros assuntos',0x35a66f,'Solicite orientações e assistência sobre outros assuntos.','Explique a sua solicitação, inclua os detalhes relevantes e aguarde a equipe.']};
 const ticketNotifyRoles=Object.freeze(['1531410769223221289','1531410607939649568','1531410484652408892']);
 const staffIds=[...new Set([...dis.permissions.cargos.map(x=>x.id),...cfg.STAFF_ROLE_IDS,...ticketNotifyRoles])];
 // V43: todos os cargos Staff têm as mesmas permissões de ticket.
 const staff=i=>i.guildId===G41&&roles41(i.member).some(r=>staffIds.includes(r));
 const manager=staff;
 const requireStaff=i=>{if(!staff(i))throw Error('Acesso exclusivo à Staff.');};
 const requireManager=requireStaff;
 const get=d=>{d.ticketsV42??={next:0,items:{},panel:null};const s=d.ticketsV42;if(!Number.isSafeInteger(s.next)||s.next<0||!s.items||typeof s.items!=='object'||Array.isArray(s.items))throw Error('Dados de tickets inválidos; registros preservados.');return s;};
 const read=()=>get(db.read());const mutate=(id,fn)=>db.update(d=>{const t=get(d).items[id];if(!t)throw Error('Ticket não encontrado.');return fn(t);});
 const ticket=id=>{const t=read().items[id];if(!t)throw Error('Ticket não encontrado.');return t;};
 // V43: não registrar novos logs de ações; históricos V42 permanecem intactos.
 const mark=()=>{};
 const esc=(x,n=1000)=>String(x??'').slice(0,n).replace(/@/g,'＠').replace(/</g,'＜').replace(/([\\`*_~|>\[\]])/g,'\\$1');
 const fmt=t=>`<t:${Math.floor(t/1000)}:f>`;const mention=id=>id?`<@${id}>`:'`Não atribuído`';
 const proto=t=>'GBRP-'+String(t.id).padStart(4,'0');
 const txt=content=>({type:10,content}),sep=()=>({type:14,divider:true,spacing:1});
 const btn=(id,label,style=2)=>({type:2,custom_id:'t42:'+id,label,style});const row=(...components)=>({type:1,components});
 const sel=(id,placeholder,options)=>row({type:3,custom_id:'t42:'+id,placeholder,options,min_values:1,max_values:1});
 const userSel=(id,placeholder)=>row({type:5,custom_id:'t42:'+id,placeholder,min_values:1,max_values:1});
 const view=(parts,color=0x35a66f,priv=false,users=[])=>({flags:32768|(priv?64:0),components:[{type:17,accent_color:color,components:parts}],allowedMentions:{parse:[],users:[...new Set(users.filter(Boolean))],repliedUser:false}});
 const foot=()=>txt('-# Gramado Brasil Roleplay • Central de Suporte');
 const title=s=>txt('# '+s);
 const publicPanel=()=>view([title('Gramado Brasil Roleplay'),txt('## 🎫 Central de Suporte\nSeja bem-vindo(a)! Este espaço é destinado à assistência de todos os membros da comunidade. Nossa equipe está à disposição para esclarecer dúvidas, analisar solicitações e solucionar problemas.'),sep(),txt('## 📂 Categorias de atendimento\n'+Object.values(cats).map(c=>`> ${c[0]} **${c[1]}** — ${c[3]}`).join('\n')),sep(),txt('## 📢 Orientações de atendimento\n> • Escolha a categoria correspondente à sua solicitação.\n> • Descreva a situação com clareza e apresente evidências, quando necessário.\n> • Evite abrir tickets duplicados e mantenha o respeito.'),sep(),txt('**⚠️ Aviso importante**\nA utilização indevida do sistema ou o fornecimento intencional de informações falsas poderá resultar em medidas administrativas.\n\n**💚 Agradecemos por fazer parte da nossa comunidade!**'),sep(),sel('category','Selecione uma categoria de atendimento',Object.entries(cats).map(([value,c])=>({label:c[1],value,emoji:{name:c[0]},description:c[3].slice(0,100)}))),foot()]);
 const confirm=(k,owner)=>{const c=cats[k];if(!c)throw Error('Categoria inválida.');return view([title(`${c[0]} Central de ${c[1]==='Outros assuntos'?'Atendimento Geral':c[1]}`),txt('-# Gramado Brasil Roleplay | Central de Suporte'),sep(),txt(c[3]),sep(),txt('## 📑 Informações necessárias\n'+c[4]),sep(),txt('**Deseja prosseguir com seu atendimento?**\nSeu ticket será privado e analisado pela equipe responsável.'),row(btn(`open:${k}:${owner}`,'📩 Abrir ticket',3),btn(`cancel:${owner}`,'Cancelar')),foot()],c[2],true);};
 const modal=(i,id,label,fields)=>i.showModal({custom_id:'t42:'+id,title:label,components:fields.map(([key,name,max,style=2])=>row({type:4,custom_id:key,label:name,style,required:true,min_length:1,max_length:max}))});
 const field=(i,k,n)=>{const v=i.fields.getTextInputValue(k).trim();if(!v||v.length>n)throw Error('Preencha o campo corretamente.');return v;};
 const ok=(i,content)=>i.deferred?i.editReply({content,allowedMentions:{parse:[]}}):i.reply({content,flags:64,allowedMentions:{parse:[]}});
 const defer=i=>i.deferReply({flags:64});
 const channel=async(g,id)=>{const c=await g.channels.fetch(id);if(!c||c.guildId!==G41)throw Error('Canal não encontrado no Gramado: '+id);return c;};
 const textChannel=async(g,id)=>{const c=await channel(g,id);if(!c.isTextBased()||typeof c.send!=='function')throw Error('Canal de texto inválido: '+id);return c;};
 const logsChannel=async g=>{const ch=await textChannel(g,C.logs);if(ch.permissionsFor(g.roles.everyone)?.has('ViewChannel'))throw Error('Proteja o canal de logs: @everyone não pode visualizar transcrições.');return ch;};
 const locks=new Set();async function locked(key,fn){if(locks.has(key))throw Error('Já existe uma operação em andamento. Tente novamente.');locks.add(key);try{return await fn();}finally{locks.delete(key);}}
 const openState=t=>t.state==='open';const duration=ms=>`${Math.max(0,Math.round(ms/60000))} min`;
 const overwrite=(g,t,closed=false)=>{const userAllow=['ViewChannel','ReadMessageHistory',...(closed?[]:['SendMessages','AttachFiles','EmbedLinks'])];const deny=closed?['SendMessages','AttachFiles','CreatePublicThreads','CreatePrivateThreads','SendMessagesInThreads']:['CreatePublicThreads','CreatePrivateThreads','SendMessagesInThreads'];return [{id:g.id,type:0,deny:['ViewChannel','SendMessages','CreatePublicThreads','CreatePrivateThreads','SendMessagesInThreads']},...staffIds.filter(id=>g.roles.cache.has(id)).map(id=>({id,type:0,allow:['ViewChannel','ReadMessageHistory',...(closed?[]:['SendMessages','AttachFiles','EmbedLinks'])],deny})),...new Set([t.owner,...(t.participants||[])])].map(x=>typeof x==='string'?{id:x,type:1,allow:userAllow,deny}:x).concat([{id:g.client.user.id,type:1,allow:['ViewChannel','ReadMessageHistory','SendMessages','ManageChannels','ManageMessages','AttachFiles','EmbedLinks']}]);};
 const panel=t=>{const c=cats[t.cat];const active=openState(t);return view([title('Gramado Brasil Roleplay'),txt(`## 🎫 Central de Suporte | ${proto(t)}\nOlá, ${mention(t.owner)}! Descreva sua solicitação com clareza e aguarde nossa equipe.\n**Equipe de atendimento:** ${ticketNotifyRoles.map(id=>`<@&${id}>`).join(' ')}`),sep(),txt(`## 📑 Informações do atendimento\n**Solicitante:** ${mention(t.owner)}\n**Categoria:** ${c[0]} ${c[1]}\n**Abertura:** ${fmt(t.created)}\n**Responsável:** ${mention(t.handler)}\n**Situação:** ${active?(t.handler?'🟢 Em atendimento':'🟡 Aguardando atendimento'):'🔒 Encerrado'}\n**Prioridade:** ${t.priority||'Normal'}`),sep(),txt('## 📋 Motivo da solicitação\n'+esc(t.reason,1200)),sep(),txt(active?'**Orientações**\n> Apresente evidências quando necessário. Mantenha o respeito e evite mencionar a equipe repetidamente.':`**Encerramento:** ${esc(t.closeReason)}\n**Encerrado por:** ${mention(t.closedBy)}`),...(active?[row(btn(`claim:${t.id}`,'🙋 Assumir atendimento',3),btn(`manage:${t.id}`,'⚙️ Gerenciar'),btn(`close:${t.id}`,'🔒 Encerrar',4))]:[row(btn(`reopen:${t.id}`,'🔓 Reabrir',3),btn(`retry:${t.id}`,'🔄 Sincronizar avaliação'),btn(`delete:${t.id}`,'🗑️ Excluir',4))]),foot()],c[2]);};
 const review=t=>view([title(cfg.EMOJI_BRASAO+' FICHA DE AVALIAÇÃO'),txt(`**Solicitante:** ${mention(t.owner)}\n**Atendido por:** ${mention(t.reviewHandler||t.handler||t.closedBy)}${t.rating?`\n**Avaliação:** ${'⭐'.repeat(t.rating.stars)} \`${t.rating.stars}/5\``:''}`),sep(),...(t.rating?[txt('**Comentário do solicitante**\n> '+esc(t.rating.comment,600).replace(/\n/g,'\n> ')),txt('-# '+fmt(t.rating.at)+' • Gramado Brasil Roleplay')]:[txt('Como foi sua experiência? Selecione uma nota e justifique sua avaliação. Não inclua informações privadas.'),sel(`stars:${t.id}`,'Selecione sua avaliação',[1,2,3,4,5].map(n=>({label:'⭐'.repeat(n)+' — '+n+'/5',value:String(n)}))),foot()])],0x35a66f,false,t.rating?[]:[t.owner,t.reviewHandler||t.handler||t.closedBy]);
 async function refresh(g,t){if(!t.channel||!t.panel)return;const ch=await textChannel(g,t.channel);const m=await ch.messages.fetch(t.panel);await m.edit(panel(t));}
 async function log(g,t,action,by,detail='',files=[]){const ch=await logsChannel(g);return ch.send({content:`**🎫 ${proto(t)} | ${action}**\nSolicitante: ${mention(t.owner)}\nResponsável: ${mention(t.handler||t.closedBy)}\nCategoria: ${cats[t.cat][1]}\nAutor da ação: ${mention(by)}${detail?'\n'+esc(detail,1200):''}`,allowedMentions:{parse:[]},files});}
 
 async function create(i,k,reason){return locked('owner:'+i.user.id,async()=>{const g=i.guild;const s=read();if(Object.values(s.items).some(t=>t.owner===i.user.id&&['open','creating','closing'].includes(t.state)))throw Error('Você já possui um ticket aberto.');const category=await channel(g,C.category);if(category.type!==4)throw Error('A categoria de tickets está configurada incorretamente.');const t=db.update(d=>{const a=get(d),id=String(++a.next);const x={id,owner:i.user.id,cat:k,reason,created:Date.now(),state:'creating',participants:[],history:[],priority:'Normal'};mark(x,i,'abertura');a.items[id]=x;return x;});let ch;try{ch=await g.channels.create({name:`${k}-${String(t.id).padStart(4,'0')}`,type:0,parent:C.category,topic:`GBRP ${proto(t)} | ${t.owner}`,permissionOverwrites:overwrite(g,t),reason:'Central de suporte GBRP'});mutate(t.id,x=>{x.channel=ch.id;x.state='open';});const msg=await ch.send({...panel(ticket(t.id)),allowedMentions:{parse:[],users:[t.owner],roles:[...ticketNotifyRoles],repliedUser:false}});mutate(t.id,x=>{x.panel=msg.id;});}catch(e){if(ch){try{await ch.delete('Falha de criação do ticket');mutate(t.id,x=>{x.state='failed';});}catch{mutate(t.id,x=>{x.state='open';x.channel=ch.id;});throw Error('Canal criado, mas painel incompleto. Staff deve verificar '+ch.id);}}else mutate(t.id,x=>{x.state='failed';});throw e;}return ok(i,`Seu ticket foi criado: <#${ch.id}>`);});}
 const html=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const url=x=>/^https:\/\//i.test(String(x))?html(x):'';
 async function transcript(ch,t){let before,all=[];for(;;){const page=await ch.messages.fetch({limit:100,...(before?{before}:{})});if(!page.size)break;const arr=[...page.values()];all.push(...arr);const next=arr.reduce((min,m)=>BigInt(m.id)<BigInt(min)?m.id:min,arr[0].id);if(next===before)throw Error('Falha na paginação da transcrição.');before=next;if(page.size<100)break;}
 all.sort((a,b)=>BigInt(a.id)<BigInt(b.id)?-1:1);const header=`<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>${proto(t)}</title><style>body{font:15px system-ui;background:#15171b;color:#e3e5e8;max-width:900px;margin:40px auto;padding:20px}article{border-top:1px solid #444;padding:12px;white-space:pre-wrap;overflow-wrap:anywhere}small{color:#a5b0ba}a{color:#85c4ff}</style><h1>${proto(t)} — Transcrição</h1><p>Solicitante: ${html(t.owner)} | Atendente: ${html(t.handler||t.closedBy||'Não atribuído')} | ${html(cats[t.cat][1])}</p><p>Motivo de encerramento: ${html(t.closeReason||'Em andamento')}</p><p>Anexos são links do Discord e podem expirar. Mensagens excluídas antes da coleta não estão disponíveis.</p>`;
 const lines=all.map(m=>{const attachments=[...(m.attachments?.values()||[])].map(a=>`<a href="${url(a.url)}">${html(a.name)}</a>`).join(' · ');const displays=[];function walk(x){if(x.type===10&&x.content)displays.push(x.content);for(const c of x.components||[])walk(c);}for(const c of m.components||[])walk(c.toJSON?c.toJSON():c);return `<article><b>${html(m.author?.tag||m.author?.username||'Desconhecido')}</b> <small>${html(m.author?.id)} | ${new Date(m.createdTimestamp).toISOString()}</small><br>${html(m.content||'')}${displays.length?'\n'+html(displays.join('\n')):''}${attachments?'\nAnexos: '+attachments:''}${m.embeds?.length?'\n'+html(JSON.stringify(m.embeds.map(e=>e.toJSON?e.toJSON():e))):''}</article>`;});
 const files=[];let chunk=header;for(const line of lines){if(Buffer.byteLength(chunk+line)>4_000_000&&chunk!==header){files.push(chunk+'</html>');chunk=header;}chunk+=line;}files.push(chunk+'</html>');return files.map((x,j)=>({attachment:Buffer.from(x),name:`${proto(t)}-transcricao-${j+1}.html`}));}
 async function archive(g,t){const ch=await textChannel(g,t.channel),files=await transcript(ch,t);for(let j=0;j<files.length;j++)await log(g,t,`Transcrição ${j+1}/${files.length}`,t.closedBy||t.handler,`Abertura: ${new Date(t.created).toISOString()} | Encerramento: ${t.closedAt?new Date(t.closedAt).toISOString():'Em andamento'}\nJustificativa: ${t.closeReason||'Não encerrado'}`,[files[j]]);}
 async function syncClosed(g,id){let t=ticket(id);if(t.state!=='closed')throw Error('Ticket não encerrado.');const ch=await textChannel(g,t.channel);await ch.permissionOverwrites.set(overwrite(g,t,true));await refresh(g,t);t=ticket(id);if(!t.reviewMessage){const ratings=await textChannel(g,C.ratings);const m=await ratings.send(review(t));mutate(id,x=>{x.reviewMessage=m.id;});}await refresh(g,ticket(id));}
 async function close(i,t,reason,result){return locked('ticket:'+t.id,async()=>{t=ticket(t.id);if(!openState(t))throw Error('Ticket já encerrado.');mutate(t.id,x=>{x.state='closed';x.closedAt=Date.now();x.closedBy=i.user.id;x.closeReason=reason;x.result=result;x.reviewHandler??=x.handler||((x.owner!==i.user.id)?i.user.id:null);x.archived=false;mark(x,i,'encerramento',reason);});try{await refresh(i.guild,ticket(t.id));await syncClosed(i.guild,t.id);}catch(e){console.error('[V42 encerramento]',e.message);return ok(i,'Ticket encerrado, mas houve falha ao publicar a avaliação: '+e.message+'. Use Sincronizar avaliação antes de excluir.');}return ok(i,'Ticket encerrado. Avaliação publicada. A transcrição será enviada na exclusão.');});}
 const manage=t=>view([title('⚙️ Gerenciamento de atendimento'),txt(`-# ${proto(t)} • Acesso administrativo`),sep(),txt('## 👥 Participantes'),row(btn(`add:${t.id}`,'Adicionar membro'),btn(`remove:${t.id}`,'Remover membro')),sep(),txt('## 📂 Organização'),row(btn(`rename:${t.id}`,'Renomear'),btn(`recategorize:${t.id}`,'Alterar categoria'),btn(`transfer:${t.id}`,'Transferir')),sep(),txt('## 📋 Controle'),row(btn(`priority:${t.id}`,'Prioridade'),btn(`notify:${t.id}`,'Notificar'),btn(`release:${t.id}`,'Liberar')),row(btn(`close:${t.id}`,'Encerrar',4)),foot()],0x35a66f,true);
 const list=()=>Object.values(read().items).filter(x=>!['failed','creating'].includes(x.state));
 const adminPanel=()=>{const a=list(),op=a.filter(openState);return view([title('🎫 Administração de tickets'),sep(),txt(`## 📊 Visão geral\n**Abertos:** \`${op.length}\`\n**Aguardando:** \`${op.filter(t=>!t.handler).length}\`\n**Em atendimento:** \`${op.filter(t=>t.handler).length}\`\n**Encerrados:** \`${a.filter(t=>['closed','deleted'].includes(t.state)).length}\`\n**Avaliações:** \`${a.filter(t=>t.rating).length}\``),sep(),row(btn('list:open:0','Consultar tickets'),btn('rank:all:0','Ranking'),btn('list:closed:0','Histórico')),row(btn('publish','Publicar painel',1),btn('admin','Atualizar')),foot()],0x35a66f,true);};
 const listView=(mode,page)=>{const a=list().filter(t=>mode==='open'?openState(t):['closed','deleted'].includes(t.state)).sort((a,b)=>Number(b.id)-Number(a.id));const pages=Math.max(1,Math.ceil(a.length/10));page=Math.max(0,Math.min(page,pages-1));return view([title(mode==='open'?'📋 Tickets abertos':'📁 Histórico de tickets'),sep(),txt(a.slice(page*10,page*10+10).map(t=>`**${proto(t)}** • ${mention(t.owner)} • ${cats[t.cat][1]}\n${t.channel&&t.state!=='deleted'?`<#${t.channel}>`:'Canal excluído'} | ${mention(t.handler||t.closedBy)}`).join('\n\n')||'Nenhum registro.'),row(btn(`list:${mode}:${Math.max(0,page-1)}`,'Anterior'),btn(`list:${mode}:${Math.min(pages-1,page+1)}`,'Próxima'),btn('admin','Voltar')),txt(`-# Página ${page+1}/${pages}`)],0x35a66f,true);};
 const rank=(mode,page)=>{const now=new Date().toLocaleString('sv-SE',{timeZone:'America/Sao_Paulo'}).slice(0,7);const a=list().filter(t=>t.closedAt&&(! (mode==='month')||new Date(t.closedAt).toLocaleString('sv-SE',{timeZone:'America/Sao_Paulo'}).slice(0,7)===now));const map={};for(const t of a){const id=t.reviewHandler||t.handler||t.closedBy;if(!id)continue;const z=map[id]??={id,n:0,stars:0,r:0,ms:0};z.n++;z.ms+=Math.max(0,t.closedAt-(t.claimedAt||t.created));if(t.rating){z.stars+=t.rating.stars;z.r++;}}const xs=Object.values(map).sort((a,b)=>b.n-a.n||b.r-a.r);const pages=Math.max(1,Math.ceil(xs.length/10));page=Math.max(0,Math.min(page,pages-1));return view([title('📊 Ranking de atendimento'),txt(mode==='month'?'Mês atual':'Histórico geral'),sep(),txt(xs.slice(page*10,page*10+10).map((z,j)=>`**${page*10+j+1}.** ${mention(z.id)} • ${z.n} tickets\n⭐ ${z.r?(z.stars/z.r).toFixed(1)+'/5':'Sem notas'} (${z.r}) • ${duration(z.ms/z.n)} de atendimento médio`).join('\n\n')||'Nenhum atendimento encerrado.'),row(btn('rank:all:0','Geral'),btn('rank:month:0','Mensal'),btn(`rank:${mode}:${Math.max(0,page-1)}`,'Anterior'),btn(`rank:${mode}:${Math.min(pages-1,page+1)}`,'Próxima'),btn('admin','Voltar')),txt(`-# Página ${page+1}/${pages}`)],0x35a66f,true);};
 async function publish(i){requireManager(i);return locked('publish',async()=>{const ch=await textChannel(i.guild,C.support);let m;const old=read().panel;if(old){try{m=await ch.messages.fetch(old);}catch(e){if(e.code!==10008)throw e;}}if(m)await m.edit(publicPanel());else{m=await ch.send(publicPanel());db.update(d=>{get(d).panel=m.id;});}return ok(i,`Painel publicado/atualizado em <#${C.support}>.`);});}
 async function command(i){requireStaff(i);return i.reply(adminPanel());}
 async function dispatch(i){if(i.guildId!==G41)throw Error('Servidor não autorizado.');const [a,b,c]=i.customId.slice(4).split(':');const val=i.values?.[0];if(a==='category'){if(i.channelId!==C.support)throw Error('Painel inválido.');return i.reply(confirm(val,i.user.id));}if(a==='cancel'){if(b!==i.user.id)throw Error('Solicitação de outra pessoa.');return i.update(view([txt('Solicitação cancelada.')],0x35a66f));}if(a==='open'||a==='new'){if(c!==i.user.id||!cats[b]||i.channelId!==C.support)throw Error('Solicitação inválida.');if(a==='open')return modal(i,`new:${b}:${c}`,'Abrir ticket',[['reason','Motivo do atendimento',1200]]);const reason=field(i,'reason',1200);await defer(i);return create(i,b,reason);}
 if(['admin','list','rank','publish'].includes(a)){requireStaff(i);if(a==='admin')return i.reply(adminPanel());if(a==='list')return i.reply(listView(b,+c||0));if(a==='rank')return i.reply(rank(b,+c||0));await defer(i);return publish(i);}
 let t=ticket(b);if(['stars','rating'].includes(a)){if(i.channelId!==C.ratings||i.user.id!==t.owner||!t.reviewMessage||!['closed','deleted'].includes(t.state)||t.rating)throw Error('Avaliação indisponível ou não pertence a você.');if(i.message&&i.message.id!==t.reviewMessage)throw Error('Mensagem de avaliação inválida.');if(a==='stars'){if(!/^[1-5]$/.test(val))throw Error('Nota inválida.');return modal(i,`rating:${b}:${val}`,'Motivo da avaliação',[['comment','Justifique sua nota (comentário público)',600]]);}if(!/^[1-5]$/.test(c))throw Error('Nota inválida.');const comment=field(i,'comment',600);await defer(i);return locked('ticket:'+b,async()=>{t=ticket(b);if(t.rating||!['closed','deleted'].includes(t.state))throw Error('Avaliação indisponível.');mutate(b,x=>{x.rating={stars:+c,comment,at:Date.now(),by:i.user.id};mark(x,i,'avaliação',String(c));});const ch=await textChannel(i.guild,C.ratings);const m=await ch.messages.fetch(t.reviewMessage);try{await m.edit(review(ticket(b)));}catch(e){console.error('[V42 avaliação]',e.message);return ok(i,'Avaliação salva, mas a publicação falhou. A Staff pode sincronizar a avaliação.');}return ok(i,'Avaliação registrada. Obrigado!');});}
 requireStaff(i);if(i.channelId!==t.channel)throw Error('Use os controles dentro do ticket correspondente.');if(!openState(t)&&!['reopen','retry','delete','deleteyes'].includes(a))throw Error('Ticket encerrado.');if(openState(t)&&['reopen','retry','delete','deleteyes'].includes(a))throw Error('Encerre o ticket primeiro.');
 if(a==='manage')return i.reply(manage(t));if(a==='close'){if(t.owner===i.user.id)throw Error('Outro membro da Staff deve encerrar seu ticket.');return modal(i,`closeform:${b}`,'Encerrar atendimento',[['reason','Motivo do encerramento',800],['result','Resultado do atendimento',100,1]]);}
 if(a==='add'||a==='remove'||a==='transfer')return i.reply(view([title('Selecionar membro'),userSel(`${a}pick:${b}`,'Selecione a pessoa')],0x35a66f,true));
 if(a==='rename')return modal(i,`renameform:${b}`,'Renomear ticket',[['name','Novo nome do canal',60,1]]);
 if(a==='recategorize')return i.reply(view([title('Alterar categoria'),sel(`catpick:${b}`,'Nova categoria',Object.entries(cats).map(([value,x])=>({label:x[1],value})))],0x35a66f,true));
 if(a==='priority')return i.reply(view([title('Alterar prioridade'),sel(`prioritypick:${b}`,'Prioridade',['Baixa','Normal','Alta','Urgente'].map(x=>({label:x,value:x})))],0x35a66f,true));
 if(a==='delete'){requireManager(i);return i.reply(view([title('Excluir canal definitivamente?'),txt('A transcrição será enviada ao canal de logs antes da exclusão. Se o envio falhar, o canal será preservado.'),row(btn(`deleteyes:${b}`,'Confirmar exclusão',4))],0xed4245,true));}
 if(a==='closeform'&&t.owner===i.user.id)throw Error('Outro membro da Staff deve encerrar seu ticket.');const reason=a==='closeform'?field(i,'reason',800):null,result=a==='closeform'?field(i,'result',100):null;await defer(i);if(a==='closeform')return close(i,t,reason,result);
 return locked('ticket:'+b,async()=>{t=ticket(b);const g=i.guild,ch=await textChannel(g,t.channel);if(!openState(t)&&!['reopen','retry','deleteyes'].includes(a))throw Error('Ticket encerrado.');if(openState(t)&&['reopen','retry','deleteyes'].includes(a))throw Error('Ticket ainda aberto.');let detail='';
 if(a==='claim'){if(t.owner===i.user.id)throw Error('Você não pode assumir o próprio ticket.');if(t.handler&&t.handler!==i.user.id)throw Error('Ticket já assumido por outro atendente. Use Transferir.');if(t.handler===i.user.id)return ok(i,'Você já é o responsável.');mutate(b,x=>{x.handler=i.user.id;x.claimedAt=Date.now();mark(x,i,'assumiu');});await ch.send(view([title('✅ Atendimento iniciado'),txt(`Seu atendimento foi assumido por ${mention(i.user.id)}.`),foot()]));}
 else if(a==='release'){mutate(b,x=>{x.handler=null;x.claimedAt=null;mark(x,i,'liberou');});}
 else if(a==='transferpick'){const m=await g.members.fetch(val);if(!staff({guildId:G41,member:m})||m.user.bot||val===t.owner)throw Error('Selecione um membro da Staff válido.');mutate(b,x=>{x.handler=val;x.claimedAt=Date.now();mark(x,i,'transferiu',val);});}
 else if(a==='addpick'||a==='removepick'){if(!/^\d{17,20}$/.test(val)||val===t.owner)throw Error('Participante inválido.');if(a==='addpick'){const m=await g.members.fetch(val);if(m.user.bot)throw Error('Não é possível adicionar bots.');}const p=new Set(t.participants||[]);if(a==='addpick')p.add(val);else p.delete(val);await ch.permissionOverwrites.set(overwrite(g,{...t,participants:[...p]}));mutate(b,x=>{x.participants=[...p];mark(x,i,a,val);});detail=val;}
 else if(a==='renameform'){const name=field(i,'name',60).normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9-]+/g,'-').replace(/^-+|-+$/g,'');if(!name)throw Error('Nome inválido.');await ch.setName(name);mutate(b,x=>mark(x,i,'renomeou',name));detail=name;}
 else if(a==='catpick'){if(!cats[val])throw Error('Categoria inválida.');mutate(b,x=>{x.cat=val;mark(x,i,'categoria',val);});}
 else if(a==='prioritypick'){if(!['Baixa','Normal','Alta','Urgente'].includes(val))throw Error('Prioridade inválida.');mutate(b,x=>{x.priority=val;mark(x,i,'prioridade',val);});}
 else if(a==='notify'){await ch.send({content:`${mention(t.owner)} sua presença foi solicitada pela equipe de atendimento.`,allowedMentions:{parse:[],users:[t.owner]}});mutate(b,x=>mark(x,i,'notificou'));}
 else if(a==='transcript'){return ok(i,'A transcrição é gerada somente ao excluir o ticket.');}
 else if(a==='retry'){await syncClosed(g,b);if(t.rating&&t.reviewMessage){const rc=await textChannel(g,C.ratings);await (await rc.messages.fetch(t.reviewMessage)).edit(review(t));}return ok(i,'Avaliação sincronizada.');}
 else if(a==='reopen'){await ch.permissionOverwrites.set(overwrite(g,t,false));mutate(b,x=>{x.state='open';x.archived=false;delete x.v43DeleteArchive;mark(x,i,'reabertura');});}
 else if(a==='deleteyes'){requireManager(i);if(!t.reviewMessage)await syncClosed(g,b);t=ticket(b);if(!t.v43DeleteArchive){await archive(g,{...t,closedBy:t.closedBy||i.user.id});mutate(b,x=>{x.archived=true;x.v43DeleteArchive=Date.now();});}await ch.delete('Ticket encerrado '+proto(t));mutate(b,x=>{x.state='deleted';mark(x,i,'exclusão');});return ok(i,'Canal excluído; transcrição enviada ao canal de logs.');}
 else throw Error('Operação desconhecida.');
 await refresh(g,ticket(b));return ok(i,'Atendimento atualizado.');});}
 module.exports={C,cats,staffIds,staff,manager,get,command,dispatch,publicPanel,review,panel,transcript,overwrite,adminPanel,rank,html};
};

function iniciarBot() {
    (function (require) {
        'use strict';
        // Conversão para Node.js / discord.js 14 do bot Gramado Brasil Roleplay.
        // Nunca colocar token aqui. Use DISCORD_TOKEN em Startup / variáveis de ambiente.
        require('dotenv').config();
        const { Client, GatewayIntentBits, Partials, SlashCommandBuilder, Events, PermissionFlagsBits } = require('discord.js');
        const c = require('./src/config'), db = require('./src/store'), u = require('./src/util');
        const whitelist = require('./src/whitelist'), rg = require('./src/rg'), police = require('./src/police'), ssu = require('./src/ssu'), admin = require('./src/admin'), economia = require('./src/economia'), disciplina = require('./src/disciplina'), comunicados = require('./src/comunicados');
        const { createCampaign, DEADLINE } = __externalRequire('./rg-photo-campaign');
        const campaign = createCampaign({ db, rg, u, config: c, p38Owner, p38Slot, p38Target, p38Option });
        const token = process.env.DISCORD_TOKEN;
        if (!token) {
            console.error('❌ Configure DISCORD_TOKEN no painel da Discloud ou no arquivo .env privado.');
            process.exit(1);
        }
        const client = new Client({ intents: [GatewayIntentBits.Guilds, GatewayIntentBits.GuildMembers, GatewayIntentBits.GuildMessages, GatewayIntentBits.DirectMessages, GatewayIntentBits.MessageContent, GatewayIntentBits.GuildMessageReactions], partials: [Partials.Channel, Partials.Message, Partials.Reaction, Partials.User] });
        global.__gbrp_client = client;
        const restricted = cmd => cmd.setDefaultMemberPermissions(0n).setDMPermission(false);
        const commands = [
            ...(campaign.isOpen() ? [campaign.definition(SlashCommandBuilder)] : []),
            restricted(new SlashCommandBuilder().setName('painel').setDescription('Painéis do Gramado Brasil Roleplay')
                .addSubcommand(x => x.setName('whitelist').setDescription('Envia painel de whitelist (staff)').addAttachmentOption(o => o.setName('banner').setDescription('Imagem opcional')))
                .addSubcommand(x => x.setName('adm').setDescription('Cria ou atualiza painel administrativo fixo'))
                .addSubcommand(x => x.setName('documentos').setDescription('Gerencia funcionais automáticas e portes RP'))
                .addSubcommand(x => x.setName('punicao').setDescription('Central disciplinar da staff'))
                .addSubcommand(x => x.setName('ticket').setDescription('Central de suporte e administração de tickets'))
                .addSubcommandGroup(g => g.setName('banco').setDescription('Administração Banrisul RP').addSubcommand(x => x.setName('staff').setDescription('Painel bancário administrativo')))),
            new SlashCommandBuilder().setName('banco').setDescription('Banrisul RP').setDMPermission(false).addSubcommand(x=>x.setName('consultar').setDescription('Consultar conta bancária privada')),
            restricted(new SlashCommandBuilder().setName('empresa').setDescription('Empresas RP').addSubcommand(x=>x.setName('banco').setDescription('Consultar banco empresarial'))),
            restricted(new SlashCommandBuilder().setName('faccao').setDescription('Painel exclusivo de faccionados').addSubcommand(x=>x.setName('consultar').setDescription('Consultar carteira RP'))),
            new SlashCommandBuilder().setName('cassino').setDescription('Central de entretenimento do servidor').setDMPermission(false),
            restricted(new SlashCommandBuilder().setName('judicial').setDescription('Medidas financeiras judiciais RP')
               .addSubcommand(x=>x.setName('bloquear-conta').setDescription('Bloquear integralmente a conta bancária').addUserOption(o=>o.setName('pessoa').setDescription('Cidadão').setRequired(true)).addIntegerOption(p38Option))
               .addSubcommand(x=>x.setName('desbloquear-conta').setDescription('Desbloquear integralmente a conta bancária').addUserOption(o=>o.setName('pessoa').setDescription('Cidadão').setRequired(true)).addIntegerOption(p38Option))
               .addSubcommand(x=>x.setName('processos').setDescription('Registrar mandados bancários já concedidos no RP'))),
            restricted(new SlashCommandBuilder().setName('painel-rg').setDescription('Envia painel de RG (staff)').addAttachmentOption(o => o.setName('banner').setDescription('Imagem opcional'))),
            new SlashCommandBuilder().setName('funcional').setDescription('Consulte identidades funcionais RP').setDMPermission(false).addUserOption(o=>o.setName('pessoa').setDescription('Membro a consultar (opcional)').setRequired(false)).addIntegerOption(p38Option),
            new SlashCommandBuilder().setName('rg').setDescription('Consulta RG de um cidadão').setDMPermission(false).addUserOption(o => o.setName('pessoa').setDescription('Cidadão').setRequired(true)).addIntegerOption(p38Option),
            restricted(new SlashCommandBuilder().setName('rg-editar').setDescription('Edita RG de alguém (staff)').addUserOption(o => o.setName('pessoa').setDescription('Cidadão').setRequired(true)).addIntegerOption(p38Option)),
            restricted(new SlashCommandBuilder().setName('rg-apagar').setDescription('Exclui RG e histórico policial (staff)').addUserOption(o => o.setName('pessoa').setDescription('Cidadão').setRequired(true)).addIntegerOption(p38Option)),
            restricted(new SlashCommandBuilder().setName('rg-verificar').setDescription('Verifica RGs incompletos ou sem publicação (staff)').addIntegerOption(o => o.setName('pagina').setDescription('Página, 40 RGs por vez').setMinValue(1))),
            restricted(new SlashCommandBuilder().setName('ssu').setDescription('Liga ou fecha SSU').addSubcommand(o => o.setName('on').setDescription('Liga o SSU')).addSubcommand(o => o.setName('off').setDescription('Fecha o SSU'))),
            restricted(new SlashCommandBuilder().setName('votacao').setDescription('Votação do horário SSU')
                .addSubcommand(o => o.setName('manual').setDescription('Abre votação manual').addStringOption(s => s.setName('horarios').setDescription('Ex: 13:00 17:30 18:30')))
                .addSubcommand(o => o.setName('cancelar').setDescription('Cancela a votação atual'))),
            restricted(new SlashCommandBuilder().setName('policial').setDescription('Registros policiais do roleplay')
                .addSubcommand(o => o.setName('consultar').setDescription('Consulta histórico e documentos policiais de um RG').addUserOption(s => s.setName('pessoa').setDescription('Cidadão').setRequired(true)).addIntegerOption(p38Option))
                .addSubcommand(o => o.setName('registrar').setDescription('Registra ocorrência policial').addUserOption(s => s.setName('pessoa').setDescription('Cidadão').setRequired(true))
                .addStringOption(s => s.setName('tipo').setDescription('Tipo de ocorrência').setRequired(true).addChoices(...Object.entries(c.TIPOS_POLICIAIS).map(([value, name]) => ({ name, value })))).addIntegerOption(p38Option))
                .addSubcommand(o => o.setName('editar').setDescription('Edita registro policial').addStringOption(s => s.setName('codigo').setDescription('Ex.: POL000001').setRequired(true)))
                .addSubcommand(o => o.setName('excluir').setDescription('Exclui registro policial').addStringOption(s => s.setName('codigo').setDescription('Código do registro').setRequired(true)))
                .addSubcommand(o => o.setName('sincronizar').setDescription('Sincroniza publicação de multa ou prisão').addStringOption(s => s.setName('codigo').setDescription('Código do registro').setRequired(true)))
                .addSubcommand(o => o.setName('procurados').setDescription('Lista procurados e mandados ativos'))
                .addSubcommand(o => o.setName('financeiro').setDescription('Comunicados e extratos autorizados PC/PF'))),
            ...disciplina.commandDefinitions().map(restricted),
            ...comunicados.definitions()
        ];
        const definitions = commands.map(x => x.toJSON());
        async function verifyConfig() {
            const problems = [];
            const requirements = {
                STAFF_CHANNEL_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory'],
                RG_STAFF_CHANNEL_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'AttachFiles', 'ReadMessageHistory'],
                RG_CANAL_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'AttachFiles', 'ReadMessageHistory'],
                SSU_CHANNEL_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory', 'ManageMessages'],
                VOTACAO_CHANNEL_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'AddReactions', 'ReadMessageHistory', 'ManageMessages'],
                CANAL_MULTAS_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory'],
                CANAL_PRISOES_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory'],
                CANAL_LOGS_POLICIA_ID: ['ViewChannel', 'SendMessages', 'EmbedLinks'],
                REGISTRO_BANCO: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory'],
                INTEL_FINANCEIRA: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory'],
                AUDITORIA_FINANCEIRA: ['ViewChannel', 'SendMessages', 'EmbedLinks'],
                CANAL_BVG: ['ViewChannel', 'SendMessages', 'EmbedLinks'],
                PUNICOES_PUBLICO: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory'],
                PUNICOES_AUDITORIA: ['ViewChannel', 'SendMessages', 'EmbedLinks', 'ReadMessageHistory']
            };
            const channelPermissions = {
                ViewChannel: 'Ver canal', SendMessages: 'Enviar mensagens', EmbedLinks: 'Inserir links',
                AttachFiles: 'Anexar arquivos', ReadMessageHistory: 'Ler histórico',
                ManageMessages: 'Gerenciar mensagens', AddReactions: 'Adicionar reações'
            };
            for (const [key, names] of Object.entries(requirements)) {
                try {
                    const extraIds={REGISTRO_BANCO:economia.config().registro,INTEL_FINANCEIRA:economia.config().intel,AUDITORIA_FINANCEIRA:economia.config().audit,CANAL_BVG:economia.config().bolsa,PUNICOES_PUBLICO:disciplina.permissions.publico,PUNICOES_AUDITORIA:disciplina.permissions.auditoria};
                    const channel = await u.channel(client, extraIds[key]||c[key]);
                    const member = channel.guild.members.me || await channel.guild.members.fetchMe();
                    const perm = channel.permissionsFor(member);
                    if (!perm)
                        throw Error('Não foi possível conferir as permissões do canal');
                    const missing = names.filter(name => !perm.has(PermissionFlagsBits[name]));
                    if (missing.length)
                        problems.push(`${key}: faltam ${missing.map(n => channelPermissions[n]).join(', ')}`);
                    if (['CANAL_LOGS_POLICIA_ID','INTEL_FINANCEIRA','AUDITORIA_FINANCEIRA','PUNICOES_AUDITORIA'].includes(key) && u.isPublic(channel))
                        problems.push('Canal de auditoria policial visível para @everyone.');
                }
                catch (error) {
                    problems.push(`${key}: ${error.message}`);
                }
            }
            for (const guild of client.guilds.cache.values()) {
                if(guild.id!==G41)continue;
                try {
                    await guild.roles.fetch();
                }
                catch (error) {
                    problems.push(`Não pude consultar cargos em ${guild.name}: ${error.message}`);
                }
                let me;
                try {
                    me = guild.members.me || await guild.members.fetchMe();
                }
                catch (error) {
                    problems.push(`Não pude consultar o próprio bot em ${guild.name}: ${error.message}`);
                }
                for (const key of ['WHITELIST_ROLE_ID', 'UNVERIFIED_ROLE_ID']) {
                    const role = guild.roles.cache.get(c[key]);
                    if (!role)
                        problems.push(`${key}: cargo não encontrado em ${guild.name}`);
                    else if (me && (!me.permissions.has(PermissionFlagsBits.ManageRoles) || role.position >= me.roles.highest.position))
                        problems.push(`${key}: o bot precisa de Gerenciar Cargos e seu cargo deve estar acima de ${role.name}`);
                }
                for (const id of [...Object.values(INST41).map(x=>x[0]),ALTO41,EMP41,FAC41])
                    if (!guild.roles.cache.has(id))
                        problems.push('Cargo policial não encontrado: ' + id);
                for (const id of Object.keys(c.ADMIN_ROLE_LEVELS))
                    if (!guild.roles.cache.has(id))
                        problems.push('Cargo administrativo não encontrado: ' + id);
                if (!c.STAFF_ROLE_IDS.some(id => guild.roles.cache.has(id)))
                    problems.push('Nenhum cargo de STAFF_ROLE_IDS encontrado em ' + guild.name);
                for (const x of disciplina.permissions.cargos)
                    if (!guild.roles.cache.has(x.id))
                        problems.push('Cargo disciplinar não encontrado: ' + x.nome + ' (' + x.id + ')');
                const sus = guild.roles.cache.get(disciplina.permissions.suspenso);
                if (!sus) problems.push('Cargo Suspenso não encontrado em ' + guild.name);
                else if (me && (!me.permissions.has(PermissionFlagsBits.ManageRoles) || sus.position >= me.roles.highest.position))
                    problems.push('Cargo Suspenso: o bot precisa de Gerenciar Cargos e hierarquia superior.');
                // Banimentos disciplinares são registros; a aplicação é manual pela staff.
            }
            if (problems.length)
                problems.forEach(p => console.error('[configuração]', p));
            else
                console.log('[configuração] canais, cargos e permissões conferidos: tudo certo.');
        }
        let readyOnce = false;
        client.once(Events.ClientReady, async () => {
            console.log(`Bot online como ${client.user.tag}`);
            try {
                db.read();
                db.backup('inicio');
                const g = await client.guilds.fetch(G41);
                const registered = await g.commands.set(definitions.filter(command => command.name !== 'atualizar' || campaign.isOpen()));
                campaign.setRegistration(registered.find(command => command.name === 'atualizar'));
                await client.application.commands.set([]);
                console.log('Comandos exclusivos do Gramado:', g.id);
                await __load('documentos').syncGuild(g).catch(e=>console.error('[V41 funcionais]',e.message));
                await verifyConfig();
            }
            catch (e) {
                console.error('ERRO DE INICIALIZAÇÃO — confira MySQL, token, cargos e IDs:', e);
                if (e.message?.includes('Dados JSON'))
                    process.exit(1);
            }
            readyOnce = true;
            if (campaign.isOpen()) setTimeout(() => campaign.tick(client).catch(e => console.error('[atualizar rg]', e.message)), DEADLINE - Date.now()).unref();
            setInterval(async () => {
                try {
                    await campaign.tick(client).catch(e=>console.error('[atualizar rg]',e.message));
                    await ssu.scheduled(client);
                    await police.clearDeleted(client);
                    await police.flushLogs(client, 15);
                    await economia.investmentsTick(client).catch(e=>console.error('[economia/V35]',e));
                    await economia.tick(client);
                    await economia.casinoTick(client).catch(e=>console.error('[cassino/V37]',e));
                    await disciplina.tick(client);
                }
                catch (e) {
                    console.error('[agendador]', e);
                }
            }, 30000).unref();
            setInterval(async () => { try {
                await rg.clearDrafts();
                const g=client.guilds.cache.get(G41);if(g)await __load('documentos').syncGuild(g).catch(e=>console.error('[V41 funcionais]',e.message));
                await whitelist.clearExpired();
            }
            catch (e) {
                console.error('[limpeza]', e);
            } }, 300000).unref();
        });
        client.on(Events.InteractionCreate, async (i) => {
            try {
                if(i.guildId!==G41){
                    if(!i.guildId&&!i.isChatInputCommand()){
                        if(i.isButton()&&['wl_enviar','wl_refazer'].includes(i.customId)&&await whitelist.button(i))return;
                        if(i.isModalSubmit()&&await whitelist.modalHandler(i))return;
                    }
                    return u.reply(i,'Este bot é exclusivo do Gramado Brasil Roleplay.');
                }
                if (!i.isChatInputCommand() && i.customId?.startsWith('rgfoto:')) { await campaign.review(i); return; }
                if(!i.isChatInputCommand()&&i.customId?.startsWith('t42:')){await __load('tickets42').dispatch(i);return;}
                if(!i.isChatInputCommand()&&i.customId?.startsWith('p41:')){await disciplina.panelDispatch(i);return;}
                if(!i.isChatInputCommand()&&i.customId?.startsWith('f41:')){await __load('documentos').bindDispatch(i);return;}
                if(await p38Dispatch(i,db,rg,economia))return;
                if(!i.isChatInputCommand()&&i.customId?.startsWith('doc39:')){await __load('documentos').dispatch(i);return;}
                if (i.isChatInputCommand()) {
                    // Distribuição explícita: /rg e /rg-editar não possuem subcomando.
                    // Não dependemos do valor retornado por interaction.reply() (que pode ser undefined).
                    const name = i.commandName;
                    if (name === 'atualizar') { await campaign.submit(i); return; }
                    if (name === 'funcional') { await __load('documentos').funcional(i);return; }
                    if (name === 'painel' && i.options.getSubcommand(false)==='ticket') { await __load('tickets42').command(i);return; }
                    if (name === 'painel' && i.options.getSubcommand(false)==='punicao') { await disciplina.panel(i);return; }
                    if (name === 'painel' && i.options.getSubcommand(false)==='documentos') { await __load('documentos').painel(i); return; }
                    if (name === 'painel') {
                        const group = i.options.getSubcommandGroup(false);
                        const sub = i.options.getSubcommand(false);
                        if (group === 'banco' && sub === 'staff')
                            await economia.command(i);
                        else if (sub === 'whitelist')
                            await whitelist.command(i);
                        else if (sub === 'adm')
                            await admin.command(i);
                        else
                            await u.reply(i, 'Subcomando de painel não reconhecido.');
                    }
                    else if (name === 'painel-rg' || name === 'rg' || name === 'rg-editar' || name === 'rg-apagar' || name === 'rg-verificar') {
                        await rg.command(i);
                        if(name==='rg'&&i.options.getUser('pessoa')?.id===i.user.id)await __load('documentos').offerBinding(i);
                    }
                    else if (name === 'banco' || name === 'empresa' || name === 'faccao' || name === 'cassino' || name === 'judicial')
                        await economia.command(i);
                    else if (name === 'policial') {
                        if(i.options.getSubcommand(false)==='financeiro') await economia.investigationPanel(i);
                        else await police.command(i);
                    }
                    else if (name === 'historico')
                        await disciplina.command(i);
                    else if (name === 'comunicado')
                        await comunicados.command(i);
                    else if (name === 'ssu' || name === 'votacao')
                        await ssu.command(i);
                    return;
                }
                else if (i.isButton()) {
                    if (await comunicados.button(i))
                        return;
                    if (await disciplina.button(i))
                        return;
                    if (await economia.button(i))
                        return;
                    if (await whitelist.button(i))
                        return;
                    if (await rg.button(i))
                        return;
                    if (await police.button(i))
                        return;
                    if (await admin.button(i))
                        return;
                }
                else if (i.isRoleSelectMenu()) {
                    if (await economia.select(i)) return;
                }
                else if (i.isStringSelectMenu() || i.isUserSelectMenu()) {
                    if (await disciplina.select(i)) return;
                    if (await economia.select(i)) return;
                }
                else if (i.isModalSubmit()) {
                    if (await comunicados.modalHandler(i))
                        return;
                    if (await disciplina.modalHandler(i))
                        return;
                    if (await economia.modalHandler(i))
                        return;
                    if (await whitelist.modalHandler(i))
                        return;
                    if (await rg.modalHandler(i))
                        return;
                    if (await police.modalHandler(i))
                        return;
                    if (await admin.modalHandler(i))
                        return;
                }
            }
            catch (e) {
                await u.handleError(i, e);
                if (i.isChatInputCommand() && i.commandName === 'policial') {
                    await police.log(client, i, `/policial ${i.options.getSubcommand(false) || '?'}`, 'Erro no comando', { detalhes: e.message }).catch(() => { });
                }
                else if (i.isButton() && (i.customId?.startsWith('pol_del_') || i.customId?.startsWith('pol_page:'))) {
                    const codigo = i.customId?.startsWith('pol_del_') ? i.customId.split(':')[1] : null;
                    await police.log(client, i, '/policial • botão', 'Erro no botão',
                        { codigo, detalhes: (e?.message || String(e)).slice(0, 700) }).catch(() => { });
                }
            }
        });
        const sync41=m=>{if(m.guild.id===G41)__load('documentos').syncMember(m).catch(e=>console.error('[V41 vínculo]',e.message));};
        client.on(Events.GuildMemberAdd,sync41);
        client.on(Events.GuildMemberUpdate,(_old,m)=>sync41(m));
        client.on(Events.GuildMemberRemove,m=>{try{if(m.guild.id===G41)__load('documentos').syncOwner(m.id,[]);}catch(e){console.error('[V41 saída]',e.message);}});
        client.on(Events.MessageCreate, async (m) => { try {
            if(m.guildId&&m.guildId!==G41)return;
            await whitelist.dmMessage(m);
        }
        catch (e) {
            console.error('Erro ao receber resposta por DM:', e);
            await m.channel.send('⚠️ Falha ao registrar resposta. Avise a staff.').catch(() => { });
        } });
        client.on(Events.MessageReactionAdd, (reaction, user) => {if(reaction.message.guildId===G41)ssu.reactionAdd(reaction,user).catch(e=>console.error('Erro nas reações:',e));});
        client.on(Events.Error, e => console.error('[discord.client]', e));
        process.on('unhandledRejection', e => console.error('[unhandledRejection]', e));
        process.on('uncaughtException', e => { console.error('[uncaughtException]', e); process.exit(1); });
        for (const signal of ['SIGTERM', 'SIGINT'])
            process.once(signal, () => { console.log(`${signal}: encerrando bot`); client.destroy(); process.exit(0); });
        // Valida o estado MySQL antes de conectar ao Discord.
        try {
            db.startMysql();
            campaign.initialize();
            campaign.expire();
        }
        catch (e) {
            console.error('❌ Inicialização cancelada para preservar dados:', e.message);
            process.exit(1);
        }
        console.log('[GBRP] VERSÃO BANRISUL-BVG-V46-FUNCIONAIS-2026-12-08 + DISCIPLINAR-V4 | persistência MySQL');
        client.login(token).catch(e => { console.error('Discord recusou login. Confira DISCORD_TOKEN e intents:', e.message); process.exit(1); });
    })(__load);
}
// Executa o bot somente ao rodar `node bot.js`.
// O código também pode ser importado por testes sem conectar ao Discord.
if (require.main === module)
    iniciarBot();
module.exports = { iniciarBot, __load, p38Key, p38Owner, p38Slot, p38Scope, p38ScopedPayload, p38Target, p38Dispatch, p38BankControl };
