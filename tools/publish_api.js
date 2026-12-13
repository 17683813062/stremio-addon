#!/usr/bin/env node
/**
 * 通过 GitHub REST API 发布静态站点到 gh-pages 分支。
 *
 * 为什么不用 git push：某些网络环境下 git over HTTPS 会走代理并失败
 * （CONNECT tunnel 502），而 API 走的是另一条链路，通常更稳。
 *
 * 流程：
 *   1. 为每个文件创建 blob
 *   2. 用当前分支 tree 作为 base_tree，追加新条目
 *   3. 创建 commit 并更新分支引用
 *
 * 用法:
 *   node tools/publish_api.js --repo <owner/name> --token <TOKEN> --dir <站点目录>
 */
const fs = require('fs');
const path = require('path');
const https = require('https');

const args = {};
process.argv.slice(2).forEach((a, i, arr) => {
  if (a.startsWith('--')) args[a.slice(2)] = arr[i + 1];
});

const REPO = args.repo;
const TOKEN = args.token;
const DIR = path.resolve(args.dir || 'dist');
const API = `https://api.github.com/repos/${REPO}`;

if (!REPO || !TOKEN) {
  console.error('用法: node tools/publish_api.js --repo owner/name --token TOKEN [--dir dist]');
  process.exit(1);
}

function api(method, endpoint, body) {
  return new Promise((resolve, reject) => {
    const data = body ? JSON.stringify(body) : null;
    const req = https.request(
      `${API}${endpoint}`,
      {
        method,
        headers: {
          Authorization: `Bearer ${TOKEN}`,
          Accept: 'application/vnd.github+json',
          'X-GitHub-Api-Version': '2022-11-28',
          'Content-Type': 'application/json',
          'User-Agent': 'stremio-publisher',
          ...(data ? { 'Content-Length': Buffer.byteLength(data) } : {}),
        },
        timeout: 60000,
      },
      (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          let json;
          try { json = JSON.parse(text); } catch { json = { raw: text }; }
          if (res.statusCode >= 200 && res.statusCode < 300) resolve(json);
          else reject(new Error(`${method} ${endpoint} -> ${res.statusCode}: ${text.slice(0, 300)}`));
        });
      },
    );
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(new Error('请求超时')); });
    if (data) req.write(data);
    req.end();
  });
}

/** 递归收集目录内所有文件（排除 .git 等内部目录） */
function collect(dir, base = '') {
  const out = [];
  const SKIP = new Set(['.git', 'node_modules', '.workbuddy']);
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(entry.name)) continue;
    const full = path.join(dir, entry.name);
    const rel = base ? `${base}/${entry.name}` : entry.name;
    if (entry.isDirectory()) out.push(...collect(full, rel));
    else out.push({ path: rel, full });
  }
  return out;
}

async function main() {
  const files = collect(DIR);
  console.log(`1/4 收集文件: ${files.length} 个`);

  // 1. 创建 blobs
  const entries = [];
  let done = 0;
  for (const f of files) {
    const content = fs.readFileSync(f.full).toString('base64');
    const blob = await api('POST', '/git/blobs', { content, encoding: 'base64' });
    entries.push({ path: f.path, mode: '100644', type: 'blob', sha: blob.sha });
    done++;
    if (done % 10 === 0 || done === files.length) console.log(`   blob ${done}/${files.length}`);
  }

  // 2. 取当前 gh-pages tree 作为基线（保留 .nojekyll 等）
  console.log('2/4 获取基线 tree');
  let baseTree = null;
  try {
    const ref = await api('GET', '/git/ref/heads/gh-pages');
    const commit = await api('GET', `/git/commits/${ref.object.sha}`);
    baseTree = commit.tree.sha;
    console.log(`   base_tree: ${baseTree}`);
  } catch (e) {
    console.log(`   无既有分支，从空树创建`);
  }

  // 3. 创建新 tree
  console.log('3/4 创建 tree');
  const treeBody = { tree: entries };
  if (baseTree) treeBody.base_tree = baseTree;
  const tree = await api('POST', '/git/trees', treeBody);
  console.log(`   tree: ${tree.sha}`);

  // 4. 提交并更新分支
  console.log('4/4 提交并更新分支');
  let parent;
  try {
    const ref = await api('GET', '/git/ref/heads/gh-pages');
    parent = ref.object.sha;
  } catch { /* 新分支 */ }

  const commitBody = { message: 'deploy: update site', tree: tree.sha };
  if (parent) commitBody.parents = [parent];
  const commit = await api('POST', '/git/commits', commitBody);

  try {
    await api('PATCH', '/git/refs/heads/gh-pages', { sha: commit.sha, force: true });
  } catch {
    await api('POST', '/git/refs', { ref: 'refs/heads/gh-pages', sha: commit.sha });
  }

  console.log(`发布完成: ${commit.sha}`);
  console.log(`站点地址: https://${REPO.split('/')[0]}.github.io/${REPO.split('/')[1]}/`);
}

main().catch((err) => {
  console.error('发布失败:', err.message);
  process.exit(1);
});
