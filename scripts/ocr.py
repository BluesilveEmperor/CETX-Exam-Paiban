# -*- coding: utf-8 -*-
"""调用 MinerU 云 API 把真题 PDF 转成 markdown + content_list.json。

用法: python scripts/ocr.py <pdf路径> [输出目录]

缓存目录默认 <cwd>/ocr，可用环境变量 CETX_OCR_DIR 覆盖。
需要 MINERU_OFFICIAL_API_TOKEN（sk- 开头）；MINERU_TOKEN 常返回 401。
"""
import io
import json
import os
import sys

from mineru import MinerU


def cache_dir():
    return os.environ.get('CETX_OCR_DIR') or os.path.join(os.getcwd(), 'ocr')


def run(pdf, outdir=None):
    outdir = outdir or cache_dir()
    os.makedirs(outdir, exist_ok=True)
    token = os.environ.get('MINERU_OFFICIAL_API_TOKEN') or os.environ.get('MINERU_TOKEN')
    if not token:
        raise SystemExit('缺少 MINERU_OFFICIAL_API_TOKEN')
    client = MinerU(token=token)
    res = client.extract(pdf, model='vlm', ocr=True, table=True, extra_formats=['docx'])
    stem = os.path.splitext(os.path.basename(pdf))[0]
    md = os.path.join(outdir, stem + '.md')
    js = os.path.join(outdir, stem + '.json')
    io.open(md, 'w', encoding='utf-8', newline='\n').write(res.markdown or '')
    cl = res.content_list or []
    io.open(js, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(cl, ensure_ascii=False, indent=1))
    print('ok', md, len(res.markdown or ''), 'chars,', len(cl), 'blocks')
    return md, js


if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
