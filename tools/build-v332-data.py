#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build-v332-data.py —— 生成 v3.3.2 的词库数据

输入：
  data/words.js               旧内置词库（BUILTIN_WORDS）
  data/raw/exam-vocab-cet4.json   站点四级高频词（fetch-exam-vocab.py 产出）
  data/raw/exam-vocab-cet6.json   站点六级高频词
  data/raw/exam-vocab-kaoyan.json 站点考研高频词
  ../1796306820619_1_四级词汇表.xlsx   文件夹里的四级词汇表（690 词）

输出：
  data/words.js            新的内置词库（新增考研 / 四级词汇表，四级六级补齐站点高频词）
  data/exam-corpus.js      真题语料（考频 / CEFR / 音标 / 真题例句）——只供「学习」「词库」用，
                           速记页不读这份数据
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data')
RAW = os.path.join(DATA, 'raw')      # fetch-exam-vocab.py 的产出目录
def find_xlsx():
    """找《四级词汇表》：优先 data/source/，其次工程根目录，最后回退到浏览器下载的原始文件名"""
    import glob
    cands = []
    cands += glob.glob(os.path.join(DATA, 'source', '*.xlsx'))
    cands += glob.glob(os.path.join(ROOT, '*四级词汇表*.xlsx'))
    cands += glob.glob(os.path.join(os.path.dirname(ROOT), '*四级词汇表*.xlsx'))
    cands += glob.glob(os.path.join(os.path.dirname(ROOT), '*1_四级词汇表.xlsx'))
    for c in cands:
        if os.path.exists(c):
            return c
    return ''


XLSX = find_xlsx()

POS_RE = r'(?:n|v|vt|vi|adj|adv|prep|conj|pron|art|num|aux|int|abbr|phrase)\.'
POS_SPLIT = re.compile(r'(?<=[；;，,。）)])\s*(?=(?:%s))' % POS_RE)


# ---------------------------------------------------------------- 清洗工具
def clean_text(s):
    if not s:
        return ''
    s = str(s).replace('\u200b', '').replace('\xa0', ' ').replace('\u3000', ' ')
    s = re.sub(r'[ \t]+', ' ', s).strip()
    return s


def clean_meaning(m):
    """释义规范化：去掉多余空格、中文标点前的空格、括号内空格，词性之间统一用 ｜ 分隔"""
    m = clean_text(m)
    if not m:
        return ''
    m = re.sub(r'\s+([，；、：。！？）)])', r'\1', m)
    m = re.sub(r'([（(])\s+', r'\1', m)
    m = re.sub(r'\s*；+\s*', '；', m)
    m = re.sub(r'\s*，\s*', '，', m)
    m = re.sub(r'[（(]', '（', m).replace(')', '）')
    m = re.sub(r'\s{2,}', ' ', m)
    # 词性之间加分隔符（v. 获取；n. 接近 → v. 获取 | n. 接近）
    parts = []
    for seg in POS_SPLIT.split(m):
        seg = seg.strip().strip('；;，, ').strip()
        if seg:
            parts.append(seg)
    return ' | '.join(parts) if parts else m.strip()


def clean_phonetic(p):
    """音标规范化：去斜杠、去 (for v.) 之类注释、去多余空格"""
    p = clean_text(p).strip('/').strip()
    p = re.sub(r'\((?:for [a-z.,]+|occas\.|also|pl\.|usu\.)\)', '', p, flags=re.I)
    p = p.replace('[', '').replace(']', '').replace('/', '')
    p = re.sub(r'\s*;\s*', '; ', p)
    p = re.sub(r'\s{2,}', ' ', p).strip(' ;,')
    return p


def clean_example(e):
    e = clean_text(e)
    if not e:
        return ''
    # 例句里成对引号被拆成半角 → 统一成中文引号
    if e.count('"') == 2:
        e = e.replace('"', '“', 1).replace('"', '”', 1)
    return e


def clean_translation(c):
    c = clean_text(c)
    if not c:
        return ''
    if c.count('"') == 2:
        c = c.replace('"', '“', 1).replace('"', '”', 1)
    if not re.search(r'[。！？…”」』]$', c) and len(c) > 6:
        c += '。'
    return c


def best_freq(c):
    """跨考试取最高考频（用于没有对应考试口径的场景，如 Excel 词表）"""
    fb = (c or {}).get('fb') or {}
    if not fb:
        return 0
    return max(fb.values())


def clip_note(a, limit=118):
    """语境解析截断在句末标点上，避免半句话断在词中间"""
    a = clean_text(a)
    if len(a) <= limit:
        return a
    cut = a[:limit]
    for sep in ('。', '；', '！', '？', '，'):
        i = cut.rfind(sep)
        if i >= limit * 0.45:
            return cut[:i + 1]
    return cut


def tier_of(freq):
    if freq is None:
        return 2
    if freq >= 40:
        return 1
    if freq >= 10:
        return 2
    return 3


# ---------------------------------------------------------------- 读入
def load_builtin():
    s = open(os.path.join(DATA, 'words.js'), encoding='utf-8').read()
    return json.loads(s[s.find('{'):s.rfind('}') + 1])


def load_site(bank):
    path = os.path.join(RAW, 'exam-vocab-%s.json' % bank)
    if not os.path.exists(path):
        return []
    return json.load(open(path, encoding='utf-8'))['words']


def clean_excel_phonetic(p, word=''):
    """Excel 里的音标形如 /ˈædvəkeɪt/ v.；/ˈædvəkət/ n. —— 去掉词性标注，多音标用 ; 分隔"""
    p = clean_text(p)
    p = re.sub(r'[（(]?\b(?:n|v|vt|vi|adj|adv|prep|conj|pron|art|num|aux|int|abbr)\s*\.\s*[）)]?', ' ', p)
    p = p.replace('/', ' ')
    p = re.sub(r'\s*[；;]\s*', '; ', p)
    p = re.sub(r'\s{2,}', ' ', p).strip(' ;,.')
    return p


def clean_excel_meaning(m):
    """Excel 释义里词性用空格分隔：v. 忽视；疏忽 n. 疏忽 → 拆成两段"""
    m = clean_text(m)
    m = re.sub(r'\s+(?=(?:n|v|vt|vi|adj|adv|prep|conj|pron|art|num|aux|int|abbr)\s*\.)', '；', m)
    return clean_meaning(m)


def load_excel():
    import openpyxl
    if not XLSX:
        print('! 没找到《四级词汇表》xlsx，跳过 Excel 词书')
        return []
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    out = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        out.append({'w': clean_text(row[0]), 'p': clean_excel_phonetic(row[1]),
                    'm': clean_excel_meaning(row[2])})
    return out


# ---------------------------------------------------------------- 语料
def build_corpus(site_banks):
    corpus = {}
    for bank, words in site_banks.items():
        for item in words:
            key = item['w'].strip().lower()
            if not key:
                continue
            cur = corpus.get(key)
            if not cur:
                dist = sorted((item.get('dist') or {}).items(), key=lambda kv: -kv[1])[:3]
                ex = []
                for i, e in enumerate((item.get('ex') or [])[:2]):
                    row = [clean_example(e.get('e')), clean_translation(e.get('c')),
                           clean_text(e.get('h')), clean_text(e.get('s'))]
                    if i == 0 and e.get('a'):
                        row.append(clip_note(e['a']))
                    ex.append(row)
                cur = corpus[key] = {
                    'c': item.get('cefr', ''),
                    'i': clean_phonetic(item.get('ipa', '')),
                    'fb': {},                 # 各考试里的考频（真题句数）
                    'tb': {},                 # 各考试里命中的真题句总数
                    'd': [[k, v] for k, v in dist],
                    'x': ex,
                }
            cur['fb'][bank] = item.get('f', 0)
            cur['tb'][bank] = item.get('total') or item.get('f', 0)
    return corpus


# ---------------------------------------------------------------- 词书
SHORT = {'cet4': 'CET-4', 'cet6': 'CET-6', 'kaoyan': '考研'}


def ensure_site_words(book, site_words, corpus):
    """把站点里有、词书里没有的高频词并进词书；返回新增数量"""
    have = {w['w'].strip().lower() for w in book}
    added = 0
    next_r = max([w.get('r') or 0 for w in book] or [0]) + 1
    for item in site_words:
        key = item['w'].strip().lower()
        if key in have:
            continue
        c = corpus.get(key, {})
        ex = (c.get('x') or [[]])[0]
        book.append({
            'w': item['w'].strip(),
            'p': c.get('i') or '',
            'm': clean_meaning(item.get('m')),
            'e': ex[0] if len(ex) > 0 else '',
            'ec': ex[1] if len(ex) > 1 else '',
            'r': next_r,
            'tier': tier_of(item.get('f')),
            'freq': item.get('f', 0),
        })
        have.add(key)
        next_r += 1
        added += 1
    return added


def build_kaoyan(site_words, corpus):
    book = []
    for i, item in enumerate(site_words, 1):
        c = corpus.get(item['w'].strip().lower(), {})
        ex = (c.get('x') or [[]])[0]
        book.append({
            'w': item['w'].strip(),
            'p': c.get('i') or '',
            'm': clean_meaning(item.get('m')),
            'e': ex[0] if len(ex) > 0 else '',
            'ec': ex[1] if len(ex) > 1 else '',
            'r': i,
            'tier': tier_of(item.get('f')),
            'freq': item.get('f', 0),
        })
    return book


def build_excel_book(rows, corpus, base_index):
    book = []
    for i, row in enumerate(rows, 1):
        key = row['w'].lower()
        c = corpus.get(key, {})
        hit = base_index.get(key)
        p = clean_phonetic(row['p']) or c.get('i', '') or (hit or {}).get('p', '')
        book.append({
            'w': row['w'],
            'p': p,
            'm': clean_meaning(row['m']) or (hit or {}).get('m', ''),
            'e': (hit or {}).get('e', ''),
            'ec': (hit or {}).get('ec', ''),
            'r': i,
            'tier': tier_of(best_freq(c)),
            'freq': best_freq(c),
        })
    return book


def polish_book(book, corpus):
    """existing entries: 修音标/释义格式，缺音标时用站点 IPA 补，缺例句时用真题例句补"""
    for w in book:
        w['w'] = clean_text(w.get('w'))
        w['m'] = clean_meaning(w.get('m'))
        w['p'] = clean_phonetic(w.get('p'))
        w['e'] = clean_example(w.get('e'))
        w['ec'] = clean_translation(w.get('ec'))
        c = corpus.get(w['w'].lower())
        if c:
            if not w['p'] and c.get('i'):
                w['p'] = c['i']
            if not w.get('e') and c.get('x'):
                w['e'] = c['x'][0][0]
                w['ec'] = c['x'][0][1]
    return book


def main():
    B = load_builtin()
    site = {b: load_site(b) for b in ('cet4', 'cet6', 'kaoyan')}
    corpus = build_corpus(site)
    print('语料：%d 词' % len(corpus))

    for bk in B:
        B[bk] = polish_book(B[bk], corpus)

    # 四级 / 六级：补齐站点高频词
    for bk in ('cet4', 'cet6'):
        n = ensure_site_words(B[bk], site[bk], corpus)
        print('%s：补入站点高频词 %d 个 → %d 词' % (bk, n, len(B[bk])))

    # 考研：整本新增
    B['kaoyan'] = build_kaoyan(site['kaoyan'], corpus)
    print('kaoyan：%d 词' % len(B['kaoyan']))

    # 四级词汇表（Excel）
    rows = load_excel()
    base_index = {}
    for bk, words in B.items():
        for w in words:
            base_index.setdefault(w['w'].lower(), w)
    B['xl-cet4'] = build_excel_book(rows, corpus, base_index)
    print('xl-cet4：%d 词（来自 Excel）' % len(B['xl-cet4']))

    total = sum(len(v) for v in B.values())
    print('合计 %d 词' % total)

    with open(os.path.join(DATA, 'words.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('// 内置词库数据（kajweb/dict 官方考纲词表 + 懒笔记真题语料，累积词量模式；'
                'tier 依考试真题词频划分：>=40高频/>=10掌握/>=1了解，freq=考试出现次数；仅用于学习）\n')
        f.write('window.BUILTIN_WORDS = %s;\n' % json.dumps(B, ensure_ascii=False, separators=(',', ':')))

    payload = {
        'source': 'https://english-exam.lazynote.cn/',
        'updatedAt': '2026-12-03',
        'banks': {b: len(v) for b, v in site.items()},
        'words': corpus,
    }
    with open(os.path.join(DATA, 'exam-corpus.js'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('// 真题语料：考频（真题句数）/ CEFR / 音标 / 真题例句与语境解析\n')
        f.write('// 来源：懒笔记 · 英语真题站（https://english-exam.lazynote.cn/）四级/六级/考研高频词\n')
        f.write('// 仅供「学习」与「词库」展示，速记页不读取本文件\n')
        f.write('window.EXAM_CORPUS = %s;\n' % json.dumps(payload, ensure_ascii=False, separators=(',', ':')))

    for f in ('words.js', 'exam-corpus.js'):
        p = os.path.join(DATA, f)
        print('%-16s %6.1f MB' % (f, os.path.getsize(p) / 1048576))


if __name__ == '__main__':
    main()
