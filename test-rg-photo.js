'use strict';

const assert = require('node:assert/strict');
const { SlashCommandBuilder } = require('discord.js');
const { createCampaign, DEADLINE, STAFF_ROLE } = require('./rg-photo-campaign');
const { p38Key, p38Owner, p38Slot } = require('./bot');

const A = '111111111111111111';
const A2 = p38Key(A, 2);
const B = '222222222222222222';
const C = '333333333333333333';
const D = '444444444444444444';
const STAFF = '555555555555555555';
const CHANNEL = 'staff';
const photo = Buffer.from('89504e470d0a1a0a00000000', 'hex');
const records = {
    [A]: { numero: 'A', nome: 'Primeiro', status: 'aprovado' },
    [A2]: { numero: 'A2', nome: 'Segundo', status: 'aprovado' },
    [B]: { numero: 'B', nome: 'Legado' },
    [C]: { numero: 'C', nome: 'Será substituído' },
};
const other = { economia: { contas: { [B]: { saldo: 100 } } }, disciplina: { registros: { 1: { alvo: B } } } };
let state = { ...structuredClone(other), rgs: structuredClone(records) };
let clock = DEADLINE - 1000;
const images = new Map();
const backups = [];
const posts = [];
const sentDMs = [];
const publicEdits = [];
const db = {
    read: () => structuredClone(state),
    update(fn) {
        const next = structuredClone(state);
        const result = fn(next);
        state = next;
        return result;
    },
    saveAttachment: (id, bytes) => images.set(id, bytes),
    readAttachment: id => images.get(id),
    removeAttachment: id => images.delete(id),
    backup: () => backups.push(structuredClone(state)),
};
const u = {
    locked: (_key, fn) => fn(),
    row: (...buttons) => buttons,
    button: id => id,
    ButtonStyle: { Success: 3, Danger: 4 },
    reply: (_i, text) => text,
    respond: (_i, text) => text,
    defer: async () => {},
    value: (i, key) => i.fields[key].trim(),
    modal: (id, title, fields) => ({ id, title, fields }),
    hasRole: (i, role) => i.member.roles.includes(role),
    downloadUpload: async () => photo,
    detectImage: () => '.png',
    isPublic: () => false,
    dm: (_client, id, text) => sentDMs.push({ id, text }),
    channel: async () => ({
        async send(payload) {
            const message = { id: String(posts.length + 1), payload, edit: async () => {} };
            posts.push(message);
            return message;
        },
    }),
};
const settings = {
    db, u, p38Owner, p38Slot, config: { RG_STAFF_CHANNEL_ID: CHANNEL },
    p38Target: (i, user) => p38Key(user.id, i.slot),
    p38Option: o => o.setName('personagem').setDescription('Selecione o personagem'),
    rg: {
        rgEmbed: () => ({ setImage: url => ({ url }) }),
        locate: async () => ({ msg: { edit: async payload => publicEdits.push(payload) } }),
    },
    now: () => clock,
};
const submit = (id, slot = 1) => ({ user: { id }, slot, options: { getAttachment: () => ({}) } });
const reviewer = (message, customId, { reason = 'Imagem adequada', roles = [STAFF_ROLE], button = false } = {}) => ({
    message, customId, user: { id: STAFF }, channelId: CHANNEL, member: { roles }, fields: { motivo: reason },
    isButton: () => button, isModalSubmit: () => !button, showModal: async modal => modal,
});

(async () => {
    const campaign = createCampaign(settings);
    const command = campaign.definition(SlashCommandBuilder).toJSON();
    assert.equal(command.name, 'atualizar');
    assert.equal(command.options[0].name, 'rg');
    assert.equal(command.options[0].options[0].required, true);
    assert.equal(command.default_member_permissions, undefined);

    campaign.initialize();
    const approved = await campaign.submit(submit(A, 2));
    assert.match(approved, /personagem 2/);
    assert.match(await campaign.submit(submit(A, 2)), /já aguarda/);
    const first = posts[0];
    const [yes, no] = first.payload.components[0];
    assert.match(await campaign.review(reviewer(first, yes, { roles: ['outra-staff'] })), /Somente a staff/);
    await assert.rejects(campaign.review(reviewer(first, yes, { reason: '  ' })), /motivo/);
    const modal = await campaign.review(reviewer(first, no, { button: true }));
    assert.equal(modal.fields[0][0], 'motivo');
    await campaign.review(reviewer(first, no, { reason: 'Foto desfocada' }));
    assert.equal(state.campanhaFotoRG.entries[A2].status, 'negado');
    assert.match(sentDMs.at(-1).text, /Foto desfocada/);
    await campaign.submit(submit(A, 2));

    const second = posts[1];
    await assert.rejects(campaign.review(reviewer(first, yes)), /já foi analisado/);
    await campaign.review(reviewer(second, second.payload.components[0][0]));
    assert.equal(state.rgs[A2].numero, 'A2');
    assert.ok(images.get(state.rgs[A2].fotoAnexo).equals(photo));
    await campaign.tick({});
    assert.equal(publicEdits.length, 1);
    assert.ok(publicEdits[0].files[0].attachment.equals(photo));

    await campaign.submit(submit(B));
    state.rgs[C] = { numero: 'NOVO-C' };
    state.rgs[D] = { numero: 'NOVO-D' };
    clock = DEADLINE;
    const restarted = createCampaign(settings);
    await restarted.tick({});
    assert.deepEqual(Object.keys(state.rgs).sort(), [A2, C, D].sort());
    assert.deepEqual(state.economia, other.economia);
    assert.deepEqual(state.disciplina, other.disciplina);
    assert.ok(backups[0].rgs[A]);
    assert.equal(restarted.expire(), false);
    assert.match(await restarted.submit(submit(A)), /encerrou/);

    // A first deployment after the deadline never purges an unannounced cohort.
    state = { ...structuredClone(other), rgs: structuredClone(records) };
    const afterDeadline = createCampaign(settings);
    afterDeadline.initialize();
    assert.equal(afterDeadline.expire(), false);
    assert.deepEqual(state.rgs, records);
    console.log('OK: /atualizar rg, autorização, motivo, reenvio, publicação e expiração seletiva.');
})().catch(error => { console.error(error); process.exitCode = 1; });
