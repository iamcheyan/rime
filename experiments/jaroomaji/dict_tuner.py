#!/usr/bin/env python3
"""调整Rime日语词典词频，提高正确表记的候选排名。

使用方式：
  python3 dict_tuner.py adjust --dict sbzr.chrome.extension/dicts.jp/jaroomaji.auxiliaries.dict.yaml --boost 正确词,错误词 --reduce 错误词
  python3 dict_tuner.py add-phrase --dict sbzr.chrome.extension/dicts.jp/jaroomaji.user.dict.yaml --phrase "着替えを忘れたら" --kana "きがえをわすれたら" --weight 90000
"""
import argparse
import re
from pathlib import Path


def parse_dict(path):
    """解析Rime dict.yaml，返回(entries, header_footer)"""
    entries = []
    header_footer = []
    in_entries = False
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.strip() == '...':
            in_entries = True
            header_footer.append(line)
            continue
        if not in_entries:
            header_footer.append(line)
            continue
        if not line.strip() or line.startswith('#'):
            header_footer.append(line)
            continue
        parts = line.split('\t')
        if len(parts) >= 3:
            entries.append({
                'text': parts[0],
                'kana': parts[1],
                'weight': int(parts[2]) if parts[2].isdigit() else 0,
                'extra': parts[3:] if len(parts) > 3 else [],
                'raw': line
            })
        else:
            header_footer.append(line)
    return entries, header_footer


def write_dict(path, entries, header_footer):
    """写回dict.yaml"""
    lines = list(header_footer)
    for e in entries:
        extra = '\t'.join(e['extra']) if e['extra'] else ''
        sep = '\t' if e['extra'] else ''
        lines.append(f"{e['text']}\t{e['kana']}\t{e['weight']}{sep}{extra}")
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def adjust_weights(dict_path, boost=None, reduce=None):
    """提高/降低特定词的权重"""
    entries, hf = parse_dict(dict_path)
    boost = boost or {}
    reduce = reduce or {}
    
    for e in entries:
        if e['text'] in boost:
            e['weight'] = boost[e['text']]
        if e['text'] in reduce:
            e['weight'] = reduce[e['text']]
    
    write_dict(dict_path, entries, hf)
    return entries


def add_phrase(dict_path, text, kana, weight=90000):
    """添加新词组到词典"""
    entries, hf = parse_dict(dict_path)
    # 检查是否已存在
    for e in entries:
        if e['text'] == text and e['kana'] == kana:
            e['weight'] = weight
            write_dict(dict_path, entries, hf)
            return f"updated: {text}\t{kana}\t{weight}"
    
    entries.append({
        'text': text,
        'kana': kana,
        'weight': weight,
        'extra': [],
        'raw': ''
    })
    entries.sort(key=lambda x: -x['weight'])
    write_dict(dict_path, entries, hf)
    return f"added: {text}\t{kana}\t{weight}"


def main():
    p = argparse.ArgumentParser(description='调整Rime日语词典词频')
    sub = p.add_subparsers(dest='cmd')
    
    adj = sub.add_parser('adjust')
    adj.add_argument('--dict', required=True)
    adj.add_argument('--boost', help="格式：词:权重,词:权重")
    adj.add_argument('--reduce', help="格式：词:权重,词:权重")
    
    add = sub.add_parser('add-phrase')
    add.add_argument('--dict', required=True)
    add.add_argument('--phrase', required=True)
    add.add_argument('--kana', required=True)
    add.add_argument('--weight', type=int, default=90000)
    
    args = p.parse_args()
    
    if args.cmd == 'adjust':
        boost = {}
        reduce = {}
        if args.boost:
            for item in args.boost.split(','):
                w, v = item.split(':')
                boost[w] = int(v)
        if args.reduce:
            for item in args.reduce.split(','):
                w, v = item.split(':')
                reduce[w] = int(v)
        adjust_weights(args.dict, boost, reduce)
        print("调整完成")
    elif args.cmd == 'add-phrase':
        result = add_phrase(args.dict, args.phrase, args.kana, args.weight)
        print(result)


if __name__ == '__main__':
    main()
