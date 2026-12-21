// Cloudflare Pages Function（Advanced Mode）：GET /api/repos
// 由边缘节点代取 GitHub 仓库列表，缓存 10 分钟，所有访客共用一份结果。
// 可选环境变量 GH_TOKEN（Cloudflare Pages 项目 Settings → Variables and Secrets）：
// 配了就用它调 GitHub API（每小时 5000 次），没配就走匿名接口（每小时 60 次，按 Cloudflare 出口 IP 算）。
// 私有仓库、fork 在这里就滤掉，排除名单（草稿仓库）由页面按哈希再滤一次。

const GITHUB_API = 'https://api.github.com/users/Bullobis/repos?per_page=100&sort=pushed';
const CACHE_KEY = 'https://hub.kevrai.dpdns.org/__cache/api-repos-v1';
const CACHE_TTL = 600; // 秒

const KEEP_FIELDS = [
  'name', 'description', 'language', 'stargazers_count', 'forks_count', 'open_issues_count',
  'size', 'created_at', 'pushed_at', 'topics', 'license', 'html_url', 'homepage', 'fork', 'private'
];

function json(body, status, extra) {
  return new Response(JSON.stringify(body), {
    status,
    headers: Object.assign({ 'Content-Type': 'application/json; charset=utf-8' }, extra || {})
  });
}

async function fetchUpstream(env) {
  const headers = {
    'Accept': 'application/vnd.github+json',
    'User-Agent': 'Bullobis-hub-worker'
  };
  if (env && env.GH_TOKEN) headers['Authorization'] = 'Bearer ' + env.GH_TOKEN;
  const upstream = await fetch(GITHUB_API, { headers, cf: { cacheTtl: 0, cacheEverything: false } });
  if (!upstream.ok) {
    return { error: 'github ' + upstream.status, remaining: upstream.headers.get('x-ratelimit-remaining') };
  }
  const data = await upstream.json();
  if (!Array.isArray(data)) return { error: 'bad payload' };
  const slim = data
    .filter(function (r) { return r && r.name && !r.fork && !r.private; })
    .map(function (r) {
      const o = {};
      KEEP_FIELDS.forEach(function (k) { o[k] = r[k]; });
      o.license = r.license ? { spdx_id: r.license.spdx_id || null, name: r.license.name || null } : null;
      o.fork = false;
      o.private = false;
      return o;
    });
  return { list: slim, remaining: upstream.headers.get('x-ratelimit-remaining') };
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname !== '/api/repos') return env.ASSETS.fetch(request);
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return json({ error: 'method not allowed' }, 405, { 'Allow': 'GET, HEAD' });
    }
    const cache = caches.default;
    const key = new Request(CACHE_KEY, { method: 'GET' });
    let hit = await cache.match(key);
    let status = 'HIT';

    if (!hit) {
      status = 'MISS';
      let result;
      try {
        result = await fetchUpstream(env);
      } catch (e) {
        result = { error: 'fetch failed' };
      }
      if (!result.list) {
        return json({ error: result.error || 'upstream unavailable' }, 502, { 'Cache-Control': 'no-store', 'X-Data-Source': 'MISS-error' });
      }
      hit = new Response(JSON.stringify(result.list), {
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'public, max-age=' + CACHE_TTL,
          'X-Data-Source': 'github'
        }
      });
      ctx.waitUntil(cache.put(key, hit.clone()));
    }

    const res = new Response(request.method === 'HEAD' ? null : hit.body, hit);
    res.headers.set('Cache-Control', 'public, max-age=60');
    res.headers.set('X-Data-Source', status === 'HIT' ? 'edge-cache' : 'github');
    return res;
  }
};
