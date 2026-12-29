// 在 node 里跑网页版的场景代码：'three' 指到 vendor/ 里那份，浏览器才有的东西给个空壳。
import { registerHooks } from 'node:module';
const root = new URL('../../', import.meta.url).href;
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === 'three') return { url: root + 'vendor/three.module.min.js', shortCircuit: true };
    if (spec.startsWith('three/addons/')) return { url: root + 'vendor/jsm/' + spec.slice(13), shortCircuit: true };
    return next(spec, ctx);
  },
});
globalThis.location ??= { search: process.env.JMC_SEARCH || '', href: 'http://localhost/', protocol: 'http:', host: 'localhost' };
globalThis.self ??= globalThis; globalThis.window ??= globalThis;
globalThis.document ??= { createElement: () => ({ style: {}, getContext: () => null, classList: { toggle() {} } }), createElementNS: () => ({ style: {} }), querySelector: () => null, body: {} };
