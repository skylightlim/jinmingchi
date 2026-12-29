// 极简 MQTT-over-WebSocket 中转（QoS 0、每条连接订阅一个主题），给 usb.mjs 和 party.mjs 用。
// 用法：server.on('upgrade', relay)
import { createHash } from 'node:crypto';

const subs = new Map(); // socket → 订阅的主题

function frame(op, body) {
  const n = body.length;
  let head;
  if (n < 126) head = Buffer.from([0x80 | op, n]);
  else if (n < 65536) head = Buffer.from([0x80 | op, 126, n >> 8, n & 255]);
  else { head = Buffer.alloc(10); head[0] = 0x80 | op; head[1] = 127; head.writeBigUInt64BE(BigInt(n), 2); }
  return Buffer.concat([head, body]);
}

export function relay(req, sock) {
  if (!req.headers['sec-websocket-key']) return sock.destroy();
  const accept = createHash('sha1').update(req.headers['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  sock.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\nSec-WebSocket-Protocol: mqtt\r\n\r\n`);
  sock.setNoDelay(true);
  let raw = Buffer.alloc(0), mq = Buffer.alloc(0);
  const send = (bytes) => sock.write(frame(2, Buffer.from(bytes)));
  const drop = () => { subs.delete(sock); sock.destroy(); };
  sock.on('error', drop);
  sock.on('close', drop);
  const eat = (chunk) => {
    raw = Buffer.concat([raw, chunk]);
    for (;;) { // WebSocket 帧
      if (raw.length < 2) break;
      let len = raw[1] & 127, i = 2;
      if (len === 126) { if (raw.length < 4) break; len = raw.readUInt16BE(2); i = 4; }
      else if (len === 127) return drop(); // 本游戏没有这么大的消息
      if (raw.length < i + 4 + len) break;
      const op = raw[0] & 15, mask = raw.subarray(i, i + 4), body = Buffer.from(raw.subarray(i + 4, i + 4 + len));
      for (let k = 0; k < len; k++) body[k] ^= mask[k & 3];
      raw = raw.subarray(i + 4 + len);
      if (op === 8) return drop();
      if (op === 9) sock.write(frame(10, body));
      else if (op <= 2) mq = Buffer.concat([mq, body]);
    }
    for (;;) { // MQTT 包
      if (mq.length < 2) return;
      let i = 1, mul = 1, len = 0, d;
      do { if (i >= mq.length) return; d = mq[i++]; len += (d & 127) * mul; mul *= 128; } while (d & 128);
      if (mq.length < i + len) return;
      const pkt = mq.subarray(0, i + len), body = pkt.subarray(i), type = pkt[0] >> 4;
      mq = mq.subarray(i + len);
      if (type === 1) send([0x20, 2, 0, 0]);
      else if (type === 8) { subs.set(sock, body.toString('utf8', 4, 4 + body.readUInt16BE(2))); send([0x90, 3, body[0], body[1], 0]); }
      else if (type === 3) {
        const topic = body.toString('utf8', 2, 2 + body.readUInt16BE(0)), out = frame(2, pkt);
        for (const [s, t] of subs) if (t === topic) s.write(out);
      }
      else if (type === 12) send([0xd0, 0]);
      else if (type === 14) return drop();
    }
  };
  sock.on('data', (chunk) => { try { eat(chunk); } catch { drop(); } }); // 坏包（比如只有两个字节的）只断发它的那一个，不能把整个中转站带倒
}
