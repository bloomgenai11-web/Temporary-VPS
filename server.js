/**
 * One Codespace. One shell. A countdown, then it stops.
 * There is no next machine.
 */

const express = require('express');
const fs = require('fs');
const http = require('http');
const net = require('net');
const path = require('path');
const { spawn } = require('child_process');
const { WebSocketServer } = require('ws');
require('dotenv').config({ path: path.join(__dirname, '.env') });

const PORT = parseInt(process.env.PORT || '3001', 10);
const LIFE_MS = Math.max(1, parseInt(process.env.LIFE_MINUTES || '150', 10)) * 60 * 1000;
const startedAt = Date.now();
const REPLAY_MAX = 200000;

let child = null;
let controlPort = 0;
let started = false;
let closed = false;
let replay = Buffer.alloc(0);
const sockets = new Set();

function leftMs() {
  return Math.max(0, LIFE_MS - (Date.now() - startedAt));
}

function broadcast(chunk) {
  const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
  replay = Buffer.concat([replay, buf]);
  if (replay.length > REPLAY_MAX) replay = replay.subarray(replay.length - REPLAY_MAX);
  for (const socket of sockets) {
    if (socket.readyState === 1) socket.send(buf);
  }
}

function resize(cols, rows) {
  if (!controlPort) return;
  const link = net.connect(controlPort, '127.0.0.1', () => {
    link.end(cols + ' ' + rows + '\n');
  });
  link.on('error', () => {});
}

function startPty() {
  if (started || closed) return;
  started = true;
  child = spawn('python3', [path.join(__dirname, 'plugins', 'pty_bridge.py')], {
    stdio: ['pipe', 'pipe', 'pipe'],
  });
  let header = Buffer.alloc(0);
  let ready = false;
  child.stdout.on('data', (chunk) => {
    if (ready) return broadcast(chunk);
    header = Buffer.concat([header, chunk]);
    const cut = header.indexOf(10);
    if (cut === -1) return;
    const line = header.subarray(0, cut).toString();
    const rest = header.subarray(cut + 1);
    controlPort = Number(line.trim().split(/\s+/)[1]) || 0;
    ready = true;
    if (rest.length) broadcast(rest);
  });
  child.stderr.on('data', (chunk) => {
    console.error('[SHELL]', chunk.toString().slice(0, 300));
  });
  child.on('exit', (code) => {
    if (closed) return;
    console.error('[SHELL] shell exited ' + code);
    child = null;
    started = false;
    controlPort = 0;
    setTimeout(startPty, 500);
  });
}

function doorUrl() {
  const name = process.env.CODESPACE_NAME || '';
  const domain = process.env.GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN || 'app.github.dev';
  if (!name) return 'http://127.0.0.1:' + PORT;
  return 'https://' + name + '-' + PORT + '.' + domain;
}

function stopMachine() {
  const name = process.env.CODESPACE_NAME || '';
  const token = process.env.GITHUB_TOKEN || '';
  if (!name || !token) return;
  fetch('https://api.github.com/user/codespaces/' + name + '/stop', {
    method: 'POST',
    headers: {
      Authorization: 'Bearer ' + token,
      Accept: 'application/vnd.github+json',
      'User-Agent': 'vps-once',
    },
  }).catch(() => {});
}

function endNow(reason) {
  if (closed) return;
  closed = true;
  console.log('[VPS] ' + reason);
  broadcast(Buffer.from('\r\n[' + reason + ']\r\n'));
  for (const socket of sockets) socket.close();
  if (child) child.kill('SIGKILL');
  stopMachine();
  setTimeout(() => process.exit(0), 1000);
}

const app = express();
app.use(express.static(path.join(__dirname, 'public')));
app.get('/api/health', (_req, res) => {
  res.json({
    ok: !closed && leftMs() > 0,
    leftMs: leftMs(),
    lifeMs: LIFE_MS,
    machine: process.env.CODESPACE_NAME || 'local',
  });
});
app.post('/api/stop', (_req, res) => {
  res.json({ ok: true, stopping: true });
  endNow('stopped early');
});

const server = http.createServer(app);
const wss = new WebSocketServer({ server, path: '/term' });
wss.on('connection', (socket) => {
  if (closed || leftMs() <= 0) {
    socket.close();
    return;
  }
  sockets.add(socket);
  if (replay.length) socket.send(replay);
  socket.on('message', (data) => {
    const text = data.toString();
    if (text.charCodeAt(0) === 123) {
      try {
        const msg = JSON.parse(text);
        if (msg && msg.t === 'resize') {
          resize(Number(msg.cols) || 80, Number(msg.rows) || 24);
          return;
        }
      } catch (e) {}
    }
    if (child && child.stdin.writable) child.stdin.write(data);
  });
  socket.on('close', () => sockets.delete(socket));
  socket.on('error', () => sockets.delete(socket));
});

server.listen(PORT, () => {
  startPty();
  const url = doorUrl();
  console.log('[VPS] countdown ' + Math.round(LIFE_MS / 60000) + ' minutes');
  console.log('[VPS] LINK OPEN ' + url);
  setTimeout(() => endNow('countdown ended'), LIFE_MS);
});


app.post('/exec', express.json(), (req, res) => {
  const cmd = (req.body && req.body.cmd) || '';
  if (!cmd) return res.status(400).json({error: 'no cmd'});
  const { exec } = require('child_process');
  exec(cmd, {timeout: 180000, maxBuffer: 20*1024*1024, shell: '/bin/bash'}, (err, stdout, stderr) => {
    res.json({
      stdout: stdout || '',
      stderr: stderr || '',
      code: err ? (err.code || 1) : 0
    });
  });
});
