// Страница для партнеров открыта только по приглашению (решение Владимира).
// Пускает с cookie opp (ссылка из бота Orbiq) или с сессией кабинета oc. Остальных возвращает на главную с окном «Доступ по приглашению».
export const config = { matcher: ['/partners', '/partners/:path*', '/ru/partners', '/ru/partners/:path*'] };

const enc = new TextEncoder();
const b64u = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
async function valid(tok, kinds) {
  const secret = process.env.SESSION_SECRET || ''; if (!secret || !tok || tok.indexOf('.') < 0) return false;
  const [p, s] = decodeURIComponent(tok).split('.');
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const good = b64u(await crypto.subtle.sign('HMAC', key, enc.encode(p)));
  if (!s || s.length !== good.length) return false; let d = 0; for (let i = 0; i < s.length; i++) d |= s.charCodeAt(i) ^ good.charCodeAt(i); if (d) return false;
  try { const o = JSON.parse(atob(p.replace(/-/g, '+').replace(/_/g, '/'))); if (o.exp && o.exp < Date.now()) return false; return !kinds || kinds.includes(o.k) || !o.k; } catch { return false; }
}
const cookie = (req, name) => { const m = (req.headers.get('cookie') || '').match(new RegExp('(?:^|;\\s*)' + name + '=([^;]+)')); return m ? m[1] : ''; };

export default async function middleware(req) {
  if (await valid(cookie(req, 'opp'), ['ppc'])) return;
  if (await valid(cookie(req, 'oc'), null)) return; // партнер или основатель с сессией кабинета
  const u = new URL(req.url); const ru = u.pathname.startsWith('/ru/');
  return Response.redirect(new URL((ru ? '/ru/' : '/') + '#partners', u.origin), 302);
}
