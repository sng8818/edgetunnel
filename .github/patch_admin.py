#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""edgetunnel _worker.js 部署前补丁：管理页面前端加速
1) Google Fonts 换国内镜像域名（fonts.googleapis.cn / fonts.gstatic.cn），避免阻塞渲染
2) 移除 static.cloudflareinsights.com 埋点脚本标签
幂等：重复执行不会叠加；官方改动匹配不到时保持原样并返回 0。
"""
import io
import sys
import os

PATCH_MARK = '__EDT_ADMIN_OPT__'

INJECT_FUNC = '''
// ''' + PATCH_MARK + ''' 管理页面响应优化（字体换国内镜像 + 去埋点）
function __EDT_管理页面前端优化(响应) {
	try {
		const 类型 = (响应.headers.get('content-type') || '').toLowerCase();
		if (!类型.includes('text/html')) return 响应;
		return new HTMLRewriter()
			.on('link[href]', {
				element(el) {
					const h = el.getAttribute('href');
					if (!h) return;
					if (h.indexOf('cloudflareinsights.com') !== -1) { el.remove(); return; }
					if (h.indexOf('fonts.googleapis.com') !== -1) el.setAttribute('href', h.replace('fonts.googleapis.com', 'fonts.googleapis.cn'));
					else if (h.indexOf('fonts.gstatic.com') !== -1) el.setAttribute('href', h.replace('fonts.gstatic.com', 'fonts.gstatic.cn'));
				}
			})
			.on('script[src]', {
				element(el) {
					const s = el.getAttribute('src') || '';
					if (s.indexOf('cloudflareinsights.com') !== -1) el.remove();
				}
			})
			.on('noscript', {
				text(t) {
					t.replace(t.text.replace(/fonts\\.googleapis\\.com/g, 'fonts.googleapis.cn').replace(/fonts\\.gstatic\\.com/g, 'fonts.gstatic.cn'));
				}
			})
			.transform(响应);
	} catch (e) { return 响应; }
}
'''

REPLACEMENTS = [
    ("return fetch(Pages静态页面 + '/login');",
     "return __EDT_管理页面前端优化(await fetch(Pages静态页面 + '/login'));"),
    ("return fetch(Pages静态页面 + '/admin' + url.search);",
     "return __EDT_管理页面前端优化(await fetch(Pages静态页面 + '/admin' + url.search));"),
]


def main(path):
    with io.open(path, 'r', encoding='utf-8') as f:
        src = f.read()

    if PATCH_MARK in src:
        print('[patch] already patched, skip: %s' % path)
        return 0

    applied = 0
    for old, new in REPLACEMENTS:
        if old in src:
            src = src.replace(old, new, 1)
            applied += 1
        else:
            print('[patch] pattern not found (upstream changed?): %s' % old[:70])

    if applied == 0:
        print('[patch] nothing to patch, keeping official source untouched: %s' % path)
        return 0

    src = src.rstrip() + '\n' + INJECT_FUNC
    with io.open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(src)
    print('[patch] applied %d replacement(s): %s' % (applied, path))
    return 0


if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join('edgetunnel-main', '_worker.js')
    sys.exit(main(target))
