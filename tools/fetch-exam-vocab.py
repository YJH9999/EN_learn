#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch-exam-vocab.py —— 从 english-exam.lazynote.cn（懒笔记 · 英语真题站）抓取词库语料

产出（data/ 下）：
  exam-vocab-cet4.json    四级高频词 1616（含考频 / CEFR / 简明释义 / 真题例句）
  exam-vocab-cet6.json    六级高频词 2143
  exam-vocab-kaoyan.json  考研高频词 1199

每个词条：
  { w, cefr, m, pos, f(句频=考频), ipa, total(真题句总数),
    dist(题型分布), ex:[{ e, c, h(本句释义), p(词性), s(出处), a(语境解析) }] }

用法：
  python tools/fetch-exam-vocab.py                 # 抓全部三本
  python tools/fetch-exam-vocab.py cet4 --ex 3     # 只抓四级，每词最多 3 条例句
  python tools/fetch-exam-vocab.py --ipa-only      # 只补音标（对已有 json 增量更新）
"""
import html
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import urllib.request

BASE = 'https://english-exam.lazynote.cn'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data', 'raw')   # 中间产物，不进仓库（见 .gitignore）

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')

BANKS = {
    'cet4': '/cet4/words/',
    'cet6': '/cet6/words/',
    'kaoyan': '/kaoyan/words/',
}


def get(url, retry=3):
    last = None
    for i in range(retry):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode('utf-8', 'ignore')
        except Exception as e:      # noqa: BLE001
            last = e
            time.sleep(0.6 * (i + 1))
    raise last


def text(s):
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).replace('\u00a0', ' ').strip()


ROW_RE = re.compile(
    r'<li role="row" class="freqrow".*?'
    r'href="(?P<href>/[^"]+)".*?'
    r'class="cefr[^"]*"[^>]*>\s*(?P<cefr>[A-C][12])\s*</span>.*?'
    r'class="freqrow__def"[^>]*>(?P<def>.*?)</span>.*?'
    r'class="freqrow__c num"[^>]*>\s*(?P<freq>\d+)\s*</span>',
    re.S)

ARIA_RE = re.compile(r'aria-label="[^"]*名\s*(?P<word>[^：]+)：(?P<pos>[^，]*)，?真题句频', re.S)


def parse_list(bank):
    """词表页：排名 / 单词 / CEFR / 简明释义 / 句频"""
    h = get(BASE + BANKS[bank])
    out = []
    for i, m in enumerate(ROW_RE.finditer(h), 1):
        slug = m.group('href').rstrip('/').split('/')[-1]
        body = m.group('def')
        # 释义里词性之间用 | 分隔：n. 账户；… | v. 解释
        parts = [text(p) for p in body.split('|')]
        pos = []
        for p in parts:
            pm = re.match(r'^([a-z]+\.(?:\s*/\s*[a-z]+\.)*)', p)
            if pm:
                pos.append(pm.group(1).strip())
        out.append({
            'w': html.unescape(urllib.parse.unquote(slug)),
            'cefr': m.group('cefr'),
            'm': ' | '.join(p for p in parts if p),
            'pos': ' / '.join(dict.fromkeys(pos)) if pos else '',
            'f': int(m.group('freq')),
            'r': i,
            '_href': m.group('href'),
        })
    return out


CARD_RE = re.compile(r'<li class="sentence-card".*?(?=<li class="sentence-card"|</ul>)', re.S)


def parse_detail(h, limit):
    """词条页：真题例句（含中文翻译、本句释义、语境解析、出处）"""
    total = 0
    mt = re.search(r'<em[^>]*>\s*(\d+)\s*个\s*</em>\s*英语[^<]*真题句', h)
    if not mt:
        mt = re.search(r'共\s*(\d+)\s*句', h)
    if mt:
        total = int(mt.group(1))

    dist = {}
    for name, n in re.findall(
            r'<dt class="section-bars__name"[^>]*>(.*?)</dt>.*?'
            r'<b class="num"[^>]*>\s*(\d+)\s*</b>', h, re.S):
        dist[text(name)] = int(n)

    ex = []
    for card in CARD_RE.findall(h)[:limit]:
        def pick(cls, end='</p>'):
            m = re.search(r'class="%s(?:\s[^"]*)?"[^>]*>(.*?)%s' % (cls, end), card, re.S)
            return text(m.group(1)) if m else ''

        en = pick('sentence-card__text')
        cn = pick('sentence-card__translation')
        if not en or not cn:
            continue
        year = pick('sentence-card__year', '</span>').replace(' ·', '·')
        badge = pick('sentence-card__badge', '</span>')
        module = pick('sentence-card__module', '</span>')
        exam = pick('sentence-card__exam', '</span>')
        src = ' · '.join(x for x in [exam, (year + ' ' + badge).strip(' ·'), module] if x)
        ma = re.search(r'class="sentence-card__analysis-text"[^>]*>(.*?)</p>', card, re.S)
        item = {
            'e': en,
            'c': cn,
            'h': pick('sentence-card__zh', '</span>'),
            'p': pick('sentence-card__pos', '</span>'),
            's': src,
        }
        if ma:
            item['a'] = text(ma.group(1))[:150]
        ex.append(item)
    return total, dist, ex


IPA_RE = re.compile(r'IPA\s*/([^/]{1,40})/')
PHON_RE = re.compile(r'class="[^"]*phonetic[^"]*"[^>]*>\s*/?([^<]{1,40})</')


def parse_ipa(h):
    m = IPA_RE.search(h)
    if m:
        return html.unescape(m.group(1)).strip().strip('/')
    m = PHON_RE.search(h)
    if m:
        return html.unescape(m.group(1)).strip().strip('/')
    return ''


def work(bank, item, limit, ipa_only):
    slug = urllib.parse.quote(item['w'].replace(' ', '-'))
    if not ipa_only:
        try:
            h = get(BASE + item['_href'])
            total, dist, ex = parse_detail(h, limit)
            item['total'] = total
            if dist:
                item['dist'] = dist
            item['ex'] = ex
        except Exception as e:      # noqa: BLE001
            item['ex'] = []
            item['err'] = 'sent:' + str(e)[:60]
    try:
        d = get(BASE + '/exam-words/%s/' % slug)
        ipa = parse_ipa(d)
        if ipa:
            item['ipa'] = ipa
    except Exception as e:          # noqa: BLE001
        item.setdefault('err', '')
        item['err'] = (item['err'] + '|ipa:' + str(e)[:40]).strip('|')
    item.pop('_href', None)
    return item


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opt = {a.split('=')[0]: a.split('=')[1] for a in sys.argv[1:] if '=' in a}
    limit = int(opt.get('--ex', '3'))
    ipa_only = '--ipa-only' in sys.argv
    banks = args or list(BANKS)
    for bank in banks:
        path = os.path.join(DATA, 'exam-vocab-%s.json' % bank)
        if ipa_only and os.path.exists(path):
            words = json.load(open(path, encoding='utf-8'))['words']
        else:
            print('· 读取 %s 词表 ...' % bank)
            words = parse_list(bank)
            print('  %d 词' % len(words))
        t0 = time.time()
        done = [0]

        def run(it):
            r = work(bank, it, limit, ipa_only)
            done[0] += 1
            if done[0] % 200 == 0:
                print('  %s %d/%d  %.0fs' % (bank, done[0], len(words), time.time() - t0))
            return r

        with ThreadPoolExecutor(max_workers=16) as pool:
            words = list(pool.map(run, words))
        out = {'bank': bank, 'source': BASE + BANKS[bank],
               'fetchedAt': time.strftime('%Y-%m-%d %H:%M'), 'count': len(words), 'words': words}
        os.makedirs(DATA, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        ok = sum(1 for w in words if w.get('ex'))
        ipa = sum(1 for w in words if w.get('ipa'))
        print('✓ %s: %d 词 / %d 有例句 / %d 有音标 → %s' % (bank, len(words), ok, ipa, path))


if __name__ == '__main__':
    import urllib.parse  # noqa: E402
    globals()['urllib'] = urllib
    main()
