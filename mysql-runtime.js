'use strict';

const { Worker, MessageChannel, receiveMessageOnPort, isMainThread, workerData } = require('node:worker_threads');

let worker;
let port;

function request(action, ...args) {
    if (!worker) {
        const channel = new MessageChannel();
        port = channel.port1;
        worker = new Worker(__filename, { workerData: channel.port2, transferList: [channel.port2] });
        worker.unref();
        port.unref();
    }
    const signal = new Int32Array(new SharedArrayBuffer(4));
    port.postMessage({ action, args, signal });
    if (Atomics.wait(signal, 0, 0, 20000) === 'timed-out') {
        // The server may have committed. Restart and reload authoritative state.
        console.error('[MySQL] Tempo limite atingido. Reinicie o bot para recarregar o banco.');
        process.exit(1);
    }
    const { error, value } = receiveMessageOnPort(port).message;
    if (error) throw Error(error);
    return value;
}

async function serve(port) {
    const mysql = require('mysql2/promise');
    const crypto = require('node:crypto');
    let connection;
    let lockName;
    const actions = {
        async start() {
            const url = new URL(process.env.DATABASE_URL);
            if (url.protocol !== 'mysql:' || !url.hostname || url.hash || url.search || !url.pathname.slice(1))
                throw Error('DATABASE_URL inválida.');
            connection = await mysql.createConnection({
                host: url.hostname.replace(/^\[|\]$/g, ''),
                port: Number(url.port || 3306),
                user: decodeURIComponent(url.username),
                password: decodeURIComponent(url.password),
                database: decodeURIComponent(url.pathname.slice(1)),
                connectTimeout: 8000,
                charset: 'utf8mb4',
            });
            connection.on('error', () => {
                // A lost session also loses the exclusive lock.
                process.exit(1);
            });
            lockName = 'gbrp:' + crypto.createHash('sha256').update(url.pathname).digest('hex').slice(0, 48);
            const [[lock]] = await connection.execute('SELECT GET_LOCK(?, 0) AS held', [lockName]);
            if (lock.held !== 1) throw Error('Já existe outra instância do GBRP neste banco.');
            await connection.query('CREATE TABLE IF NOT EXISTS gbrp_estado (id TINYINT UNSIGNED PRIMARY KEY, payload LONGBLOB NOT NULL) ENGINE=InnoDB');
            await connection.query('CREATE TABLE IF NOT EXISTS gbrp_anexos (id VARCHAR(100) CHARACTER SET ascii PRIMARY KEY, payload LONGBLOB NOT NULL) ENGINE=InnoDB');
            await connection.query('CREATE TABLE IF NOT EXISTS gbrp_backups (id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, criado TIMESTAMP DEFAULT CURRENT_TIMESTAMP, motivo VARCHAR(30) NOT NULL, payload LONGBLOB NOT NULL) ENGINE=InnoDB');
            let [[row]] = await connection.query('SELECT payload FROM gbrp_estado WHERE id=1');
            if (!row) {
                const [[source]] = await connection.query('SELECT payload, sha256 FROM gbrp_v46_1_snapshot WHERE snapshot_id=1');
                if (!source || !crypto.createHash('sha256').update(source.payload).digest().equals(source.sha256))
                    throw Error('Importe um snapshot V46.1 válido antes de iniciar o bot.');
                await connection.execute('INSERT INTO gbrp_estado (id, payload) VALUES (1, ?)', [source.payload]);
                row = source;
            }
            return row.payload.toString('utf8').replace(/^\uFEFF/, '');
        },
        async write(text) {
            await connection.execute('UPDATE gbrp_estado SET payload=? WHERE id=1', [Buffer.from(text)]);
        },
        async saveAttachment(id, content) {
            await connection.execute('INSERT INTO gbrp_anexos (id, payload) VALUES (?, ?)', [id, Buffer.from(content)]);
        },
        async readAttachment(id) {
            const [[row]] = await connection.execute('SELECT payload FROM gbrp_anexos WHERE id=?', [id]);
            return row?.payload ?? null;
        },
        async removeAttachment(id) {
            await connection.execute('DELETE FROM gbrp_anexos WHERE id=?', [id]);
        },
        async backup(reason) {
            await connection.execute('INSERT INTO gbrp_backups (motivo, payload) SELECT ?, payload FROM gbrp_estado WHERE id=1', [reason]);
            const [[old]] = await connection.query('SELECT id FROM gbrp_backups ORDER BY id DESC LIMIT 1 OFFSET 30');
            if (old) await connection.execute('DELETE FROM gbrp_backups WHERE id<=?', [old.id]);
        },
    };
    port.on('message', async ({ action, args, signal }) => {
        try {
            const value = await actions[action](...args);
            port.postMessage({ value });
        } catch (error) {
            if (action === 'start' && connection) await connection.end().catch(() => {});
            port.postMessage({ error: error.code ? 'Falha no MySQL (' + error.code + ').' : error.message });
        } finally {
            Atomics.store(signal, 0, 1);
            Atomics.notify(signal, 0);
        }
    });
}

if (!isMainThread) serve(workerData);
else {
    // Errors in the worker invalidate the in-process cache and its database lock.
    const start = () => {
        const state = request('start');
        worker.on('error', () => process.exit(1));
        worker.on('exit', () => process.exit(1));
        return state;
    };
    module.exports = { start, request };
}
