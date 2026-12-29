// 手机 ↔ 大屏 的消息通道。
// 手机要读体感必须是 https 页面，https 页面又不能连局域网的 ws://，所以经公共 MQTT 中转（wss）。
// 只传随机编号、划桨时刻和力度，没有名字、画面或声音。
// ?net=local：同一浏览器的多个标签页之间直连（BroadcastChannel），断网调试用。

export const BROKERS = [
  'wss://broker.emqx.io:8084/mqtt',
  'wss://broker.hivemq.com:8884/mqtt',
  'ws://localhost:9001', // ?b=2：数据线调试，本机中转 tools/usb.mjs（npm run usb）
  // ?b=3：网页自己那台服务器上的中转，npm run party 用。同源，手机点过一次自签证书就连得上
  globalThis.location ? `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/mqtt` : '',
];

const enc = new TextEncoder(), dec = new TextDecoder();
const str = (s) => { const b = enc.encode(s); return [b.length >> 8, b.length & 255, ...b]; };
const varint = (n) => { const o = []; do { let d = n % 128; n = Math.floor(n / 128); if (n > 0) d |= 128; o.push(d); } while (n > 0); return o; };
const packet = (head, body) => { const out = new Uint8Array(1 + varint(body.length).length + body.length); out.set([head, ...varint(body.length)]); out.set(body, out.length - body.length); return out; };
const cat = (...parts) => { const n = parts.reduce((s, p) => s + p.length, 0), o = new Uint8Array(n); let i = 0; for (const p of parts) { o.set(p, i); i += p.length; } return o; };

// 极简 MQTT 3.1.1 客户端：QoS 0，只订阅一个主题；断线自动重连
class Mqtt {
  constructor(url, sub, onMsg, onStatus) {
    Object.assign(this, { url, sub, onMsg, onStatus, ws: null, buf: new Uint8Array(0), up: false, closed: false, wait: 500 });
    this._open();
  }
  _open() {
    if (this.closed) return;
    this.onStatus('connecting');
    let ws;
    try { ws = this.ws = new WebSocket(this.url, ['mqtt']); } catch (e) { this._retry(); return; }
    ws.binaryType = 'arraybuffer';
    ws.onopen = () => {
      const id = 'jmc' + Math.random().toString(36).slice(2, 12);
      ws.send(packet(0x10, new Uint8Array([...str('MQTT'), 4, 0x02, 0, 30, ...str(id)])));
    };
    ws.onmessage = (e) => { this.buf = cat(this.buf, new Uint8Array(e.data)); this._drain(); };
    ws.onclose = () => { if (this.ws !== ws) return; this._down(); this._retry(); };
    ws.onerror = () => { try { ws.close(); } catch (e) { /* 已关 */ } };
  }
  _down() { this.up = false; clearInterval(this.ping); this.onStatus('offline'); }
  _retry() { if (this.closed) return; clearTimeout(this.rt); this.rt = setTimeout(() => this._open(), this.wait); this.wait = Math.min(this.wait * 1.7, 8000); }
  _drain() {
    for (;;) {
      const b = this.buf; if (b.length < 2) return;
      let i = 1, mul = 1, len = 0, d;
      do { if (i >= b.length) return; d = b[i++]; len += (d & 127) * mul; mul *= 128; } while (d & 128);
      if (b.length < i + len) return;
      const type = b[0] >> 4, body = b.subarray(i, i + len);
      this.buf = b.slice(i + len);
      if (type === 2) { // CONNACK
        if (body[1] !== 0) { this.ws.close(); return; }
        this.ws.send(packet(0x82, new Uint8Array([0, 1, ...str(this.sub), 0])));
      } else if (type === 9) { // SUBACK
        this.up = true; this.wait = 500; this.onStatus('online');
        clearInterval(this.ping); this.ping = setInterval(() => this._send(new Uint8Array([0xc0, 0])), 20000);
      } else if (type === 3) { // PUBLISH
        const tl = (body[0] << 8) | body[1], qos = (b[0] >> 1) & 3, off = 2 + tl + (qos ? 2 : 0);
        try { this.onMsg(JSON.parse(dec.decode(body.subarray(off)))); } catch (e) { /* 不是本游戏的消息 */ }
      }
    }
  }
  _send(bytes) { if (this.ws && this.ws.readyState === 1) { this.ws.send(bytes); return true; } return false; }
  publish(topic, obj) { return this.up && this._send(packet(0x30, cat(new Uint8Array(str(topic)), enc.encode(JSON.stringify(obj))))); }
  close() { this.closed = true; clearTimeout(this.rt); clearInterval(this.ping); this._send(new Uint8Array([0xe0, 0])); try { this.ws.close(); } catch (e) { /* 已关 */ } }
}

// role: 'screen' 收 up、发 down；'phone' 反过来
export function link({ room, role, broker = 0, local = false, onMsg, onStatus = () => {} }) {
  const base = `jmc/v1/${room}/`, inbox = base + (role === 'screen' ? 'up' : 'down'), outbox = base + (role === 'screen' ? 'down' : 'up');
  if (local) {
    const rx = new BroadcastChannel(inbox), tx = new BroadcastChannel(outbox);
    rx.onmessage = (e) => onMsg(e.data);
    setTimeout(() => onStatus('online'), 0);
    return { send: (o) => { tx.postMessage(o); return true; }, close: () => { rx.close(); tx.close(); }, get up() { return true; }, url: 'local' };
  }
  const url = BROKERS[broker] || BROKERS[0], m = new Mqtt(url, inbox, onMsg, onStatus);
  return { send: (o) => m.publish(outbox, o), close: () => m.close(), get up() { return m.up; }, url };
}

export const randomRoom = () => { const A = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; let s = ''; const r = crypto.getRandomValues(new Uint8Array(5)); for (const x of r) s += A[x % A.length]; return s; };
