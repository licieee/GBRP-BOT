'use strict';

const { randomUUID } = require('node:crypto');

const DEADLINE = Date.parse('2026-12-20T17:00:00-03:00');
const DEADLINE_TEXT = '20/12/2026 às 17h (horário de Brasília)';
const STAFF_ROLE = '1580085792506904596';

function createCampaign({ db, rg, u, config, p38Owner, p38Slot, p38Target, p38Option, now = Date.now }) {
    let registration;
    let ticking = false;
    const isOpen = () => now() < DEADLINE;
    const matching = (record, entry) => !!record && record.numero === entry?.numero;
    const eligible = record => !!record?.numero && (record.status || 'aprovado') === 'aprovado' && !record.excluindoV38;

    function initialize() {
        if (!isOpen() || db.read().campanhaFotoRG) return;
        db.update(data => {
            if (data.campanhaFotoRG) return;
            const entries = {};
            for (const [uid, record] of Object.entries(data.rgs)) {
                if (eligible(record)) entries[uid] = { numero: record.numero, status: 'aguardando' };
            }
            data.campanhaFotoRG = { deadline: DEADLINE, entries };
        });
    }

    function definition(Builder) {
        return new Builder().setName('atualizar').setDescription('Atualização temporária do RG').setDMPermission(false)
            .addSubcommand(sub => sub.setName('rg').setDescription('Envia nova foto para um RG já existente')
                .addAttachmentOption(option => option.setName('foto').setDescription('Nova foto JPG, PNG, GIF ou WEBP (até 8 MB)').setRequired(true))
                .addIntegerOption(p38Option));
    }

    function reviewButtons(uid, requestId) {
        return [u.row(
            u.button(`rgfoto:aprovar:${uid}:${requestId}`, 'Aprovar', u.ButtonStyle.Success),
            u.button(`rgfoto:negar:${uid}:${requestId}`, 'Declinar', u.ButtonStyle.Danger),
        )];
    }

    async function submit(i) {
        if (!isOpen()) return u.reply(i, 'O prazo de atualização de foto encerrou em ' + DEADLINE_TEXT + '.');
        const uid = p38Target(i, i.user);
        return u.locked('rguser:' + uid, async () => {
            const initial = db.read();
            const entry = initial.campanhaFotoRG?.entries[uid];
            if (!matching(initial.rgs[uid], entry) || !eligible(initial.rgs[uid]))
                return u.reply(i, 'Este personagem não tem um RG que precise de atualização.');
            if (entry.status === 'aprovado') return u.reply(i, 'A foto deste RG já foi aprovada.');
            if (entry.status === 'pendente') return u.reply(i, 'A foto deste RG já aguarda avaliação da staff.');

            await u.defer(i);
            const attachment = i.options.getAttachment('foto', true);
            const content = await u.downloadUpload(attachment);
            const ext = u.detectImage(content);
            if (!ext) throw Error('Envie uma imagem PNG, JPG, GIF ou WEBP.');
            const ch = await u.channel(i.client, config.RG_STAFF_CHANNEL_ID);
            if (u.isPublic(ch)) throw Error('O canal de revisão de RG precisa ser privado.');
            if (!isOpen()) throw Error('O prazo de atualização encerrou durante o envio.');

            const requestId = randomUUID();
            const photoId = 'rg:' + requestId;
            const filename = 'foto' + ext;
            db.saveAttachment(photoId, content);
            let message;
            try {
                const embed = rg.rgEmbed(initial.rgs[uid], uid, 'Atualização de foto do RG').setImage('attachment://' + filename);
                message = await ch.send({
                    embeds: [embed],
                    files: [{ attachment: content, name: filename }],
                    components: reviewButtons(uid, requestId),
                    allowedMentions: { parse: [] },
                });
                db.update(data => {
                    const current = data.campanhaFotoRG?.entries[uid];
                    if (!isOpen() || !matching(data.rgs[uid], current) || !eligible(data.rgs[uid]) ||
                        !['aguardando', 'negado'].includes(current.status))
                        throw Error('O envio encerrou ou o RG mudou. O pedido não foi registrado.');
                    Object.assign(current, {
                        status: 'pendente', requestId, photoId, filename, messageId: message.id,
                        enviadoEm: now(),
                    });
                });
            } catch (error) {
                db.removeAttachment(photoId);
                if (message) await message.delete().catch(() => {});
                throw error;
            }
            return u.respond(i, `Foto enviada para análise do **personagem ${p38Slot(uid)}**. A aprovação precisa ocorrer até ${DEADLINE_TEXT}.`);
        });
    }

    async function review(i) {
        if (!u.hasRole(i, STAFF_ROLE)) return u.reply(i, 'Somente a staff autorizada pode analisar essas fotos.');
        if (!isOpen()) return u.reply(i, 'O prazo de análise encerrou em ' + DEADLINE_TEXT + '.');
        if (i.channelId !== config.RG_STAFF_CHANNEL_ID) return u.reply(i, 'Use o canal de revisão de RG.');
        const [, action, uid, requestId] = i.customId.split(':');
        const approve = action === 'aprovar';
        if (!approve && action !== 'negar') return;
        const getPending = data => {
            const entry = data.campanhaFotoRG?.entries[uid];
            if (entry?.status !== 'pendente' || entry.requestId !== requestId || entry.messageId !== i.message?.id ||
                !matching(data.rgs[uid], entry) || !eligible(data.rgs[uid]))
                throw Error('Este pedido já foi analisado ou deixou de corresponder ao RG.');
            return entry;
        };
        if (i.isButton()) {
            getPending(db.read());
            return i.showModal(u.modal(i.customId, approve ? 'Aprovar foto' : 'Declinar foto', [
                ['motivo', 'Motivo da decisão', { long: true, max: 500 }],
            ]));
        }
        if (!i.isModalSubmit()) return;
        const reason = u.value(i, 'motivo');
        if (!reason) throw Error('Informe o motivo da decisão.');
        await u.defer(i);
        return u.locked('rguser:' + uid, async () => {
            let oldPhoto;
            const pending = getPending(db.read());
            if (approve && !db.readAttachment(pending.photoId))
                throw Error('A imagem do pedido não foi encontrada no banco. Peça um novo envio após declinar o pedido.');
            db.update(data => {
                if (!isOpen()) throw Error('O prazo de análise encerrou.');
                const entry = getPending(data);
                entry.status = approve ? 'aprovado' : 'negado';
                entry.motivo = reason.slice(0, 500);
                entry.staff = i.user.id;
                entry.decididoEm = now();
                if (approve) {
                    const record = data.rgs[uid];
                    oldPhoto = record.fotoAnexo;
                    record.foto = entry.filename;
                    record.fotoAnexo = entry.photoId;
                    delete record.arquivo;
                    entry.publicar = true;
                }
            });
            db.removeAttachment(approve ? oldPhoto : pending.photoId);
            const decision = approve ? 'aprovada' : 'declinada';
            const status = `Foto ${decision} por <@${i.user.id}>. Motivo: ${reason}`;
            await i.message.edit({ content: status, components: [], allowedMentions: { parse: [] } }).catch(() => {});
            await u.dm(i.client, p38Owner(uid), `A foto do personagem ${p38Slot(uid)} foi ${decision}. Motivo: ${reason}` +
                (approve ? '' : '\nVocê pode reenviar com /atualizar rg antes do prazo.'));
            return u.respond(i, `Foto ${decision}. Decisão registrada no banco.`);
        });
    }

    function expire() {
        if (isOpen()) return false;
        const campaign = db.read().campanhaFotoRG;
        if (!campaign || campaign.encerradoEm) return false;
        db.backup('antes_prazo_rg');
        const discarded = db.update(data => {
            const current = data.campanhaFotoRG;
            const attachments = [];
            for (const [uid, entry] of Object.entries(current.entries)) {
                const record = data.rgs[uid];
                if (entry.status === 'aprovado') continue;
                if (entry.status === 'pendente') attachments.push(entry.photoId);
                if (matching(record, entry) && eligible(record)) {
                    delete data.rgs[uid];
                    entry.status = 'excluido';
                }
            }
            current.encerradoEm = now();
            return attachments;
        });
        for (const attachment of discarded) db.removeAttachment(attachment);
        return true;
    }

    async function publish(client, uid, entry) {
        return u.locked('rguser:' + uid, async () => {
            const record = db.read().rgs[uid];
            if (matching(record, entry) && record.fotoAnexo === entry.photoId) {
                const found = await rg.locate(client, record);
                if (found.status === 'inacessível') throw Error('Publicação do RG inacessível.');
                if (found.msg) {
                    const attachment = db.readAttachment(entry.photoId);
                    if (!attachment) throw Error('Foto aprovada ausente do banco.');
                    const embed = rg.rgEmbed(record, uid).setImage('attachment://' + entry.filename);
                    await found.msg.edit({
                        embeds: [embed], attachments: [], files: [{ attachment, name: entry.filename }],
                        allowedMentions: { parse: [] },
                    });
                }
            }
            db.update(data => { data.campanhaFotoRG.entries[uid].publicar = false; });
        });
    }

    async function tick(client) {
        if (ticking) return;
        ticking = true;
        try {
            expire();
            if (!isOpen() && registration) {
                try {
                    await registration.delete();
                    registration = null;
                } catch (error) {
                    if (Number(error.code) === 10063) registration = null;
                    else console.warn('[atualizar rg] remoção do comando:', error.message);
                }
            }
            const pending = Object.entries(db.read().campanhaFotoRG?.entries || {})
                .filter(([, entry]) => entry.publicar && (!entry.tentativaEm || now() - entry.tentativaEm >= 300000))
                .slice(0, 5);
            for (const [uid, entry] of pending) {
                try { await publish(client, uid, entry); }
                catch (error) {
                    db.update(data => { data.campanhaFotoRG.entries[uid].tentativaEm = now(); });
                    console.warn('[atualizar rg] publicação:', error.message);
                }
            }
        } finally { ticking = false; }
    }

    return { initialize, definition, isOpen, submit, review, expire, tick, setRegistration: command => { registration = command; } };
}

module.exports = { createCampaign, DEADLINE, STAFF_ROLE };
