"""Local question records: search, import, append attempts, extract UI, export."""
import argparse
from datetime import datetime, timezone
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKC', text)
                   if not c.isspace() and not unicodedata.category(c).startswith('P'))


def key(q):
    return norm(q['question']), tuple(norm(x) for x in q.get('options', []))


def validate(q):
    if not isinstance(q, dict) or not isinstance(q.get('question'), str) or not q['question'].strip():
        raise ValueError('记录必须有非空question。')
    if not isinstance(q.get('options', []), list) or any(not isinstance(x, str) for x in q.get('options', [])):
        raise ValueError('options必须是字符串数组。')
    if not isinstance(q.get('answer', ''), str):
        raise ValueError('answer必须是字符串。')


def snapshot(q):
    return {k: q[k] for k in ('answer', 'result', 'status', 'evidence', 'updated_at') if k in q}


def verified(q):
    v = q.get('verification', {})
    if q.get('status') != 'verified_correct' or not q.get('answer', '').strip():
        return False
    if v.get('kind') == 'correct_message':
        # Require an affirmative feedback sentence, not counts or negated text.
        return bool(re.search(r'(?:^|[：:，,。！!\n])\s*(?:恭喜你?[，, ]*)?(?:答对了|回答正确)[！!。.\s]*$', str(v.get('text', ''))))
    if v.get('kind') == 'full_score':
        return isinstance(v.get('score'), (float, int)) and v.get('max_score', 0) > 0 and v['score'] == v['max_score']
    if v.get('kind') == 'official_answer':
        return bool(v.get('text')) and bool(v.get('evidence'))
    return False


def clean(q):
    """Only verified answer content belongs in the searchable bank."""
    return {k: v for k, v in q.items() if k not in ('attempts', 'note', 'candidate_answer', 'previous_answer')}


def upsert(bank, q):
    validate(q)
    if not verified(q):
        raise ValueError('正确答案题库只接收有明确验证证据的verified_correct记录。')
    q = clean(q)
    match = next((x for x in bank if x.get('id') == q.get('id')), None) if q.get('id') else None
    if match is not None and key(match) != key(q):
        raise ValueError('拒绝用已有id覆盖另一道题；新题请省略id。')
    if match is None:
        match = next((x for x in bank if key(x) == key(q)), None)
    if match is not None:
        for field in ('evidence', 'sources', 'images'):
            if field in match or field in q:
                values = list(match.get(field, []))
                for item in q.get(field, []):
                    if item not in values:
                        values.append(item)
                q[field] = values
        old_id = match['id']
        match.update(q)
        match['id'] = old_id
        result = match
    else:
        q['id'] = max((int(x['id']) for x in bank), default=0) + 1
        bank.append(q)
        result = q
    result['updated_at'] = datetime.now(timezone.utc).isoformat()
    return result


def search(bank, query, limit=5):
    target = norm(query)
    if not target:
        raise ValueError('查询不能为空。')
    scored = [(SequenceMatcher(None, target, norm(q['question'])).ratio(), q) for q in bank if verified(q)]
    return [dict(q, match_score=round(s, 4), exact_question=norm(q['question']) == target)
            for s, q in sorted(scored, key=lambda item: item[0], reverse=True)[:limit]]


def export(bank, target, root):
    bank = [clean(q) for q in bank if verified(q)]
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix.lower() == '.docx':
        from docx import Document
        from docx.shared import Inches, Pt
        from docx.oxml.ns import qn
        doc = Document()
        normal = doc.styles['Normal']
        normal.font.size = Pt(11)
        normal.font.name = 'Times New Roman'
        normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), '宋体')
        doc.add_heading('学习通课程题库', 0)
        doc.add_paragraph(f'共{len(bank)}条，仅收录系统确认正确的答案。未验证、错误和待批阅记录不在本题库内。')
        for q in bank:
            doc.add_heading(f"{q['id']}. {q.get('chapter', '')} · {q.get('type', '')}", 2)
            doc.add_paragraph(q['question'])
            for img in q.get('images', []):
                doc.add_picture(str(root / img), width=Inches(5.5))
            for option in q.get('options', []):
                doc.add_paragraph(option)
            doc.add_paragraph(q.get('answer_label', '记录答案：') + q.get('answer', '尚未作答'))
            for field in ('result', 'note'):
                if q.get(field):
                    doc.add_paragraph(q[field])
            for field in ('status', 'sources', 'evidence', 'attempts'):
                if q.get(field):
                    doc.add_paragraph(field + ': ' + json.dumps(q[field], ensure_ascii=False))
        doc.save(target)
    elif target.suffix.lower() == '.md':
        lines = ['# 学习通课程题库', '', f'共{len(bank)}条，仅收录系统确认正确的答案。', '']
        for q in bank:
            lines += [f"## {q['id']}. {q.get('chapter', '')} · {q.get('type', '')}", '', q['question'], '']
            for img in q.get('images', []):
                lines += [f'![题目附图](<{(root / img).resolve().as_posix()}>)', '']
            lines += q.get('options', []) + ['', q.get('answer_label', '记录答案：') + q.get('answer', '尚未作答'), '', q.get('result', ''), '', q.get('note', ''), '']
            for field in ('status', 'sources', 'evidence', 'attempts'):
                if q.get(field):
                    lines += [field + ': ' + json.dumps(q[field], ensure_ascii=False), '']
        target.write_text('\n'.join(lines), encoding='utf-8')
    else:
        raise ValueError('输出后缀须为.md或.docx。')


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    for name in ('search', 'upsert', 'import', 'export'):
        s = sub.add_parser(name)
        s.add_argument('--bank', required=True)
        if name == 'search':
            g = s.add_mutually_exclusive_group(required=True)
            g.add_argument('--query')
            g.add_argument('--query-file')
            s.add_argument('--limit', type=int, default=5)
        elif name == 'upsert':
            s.add_argument('--record', required=True)
            s.add_argument('--audit', help='独立原始记录，默认<bank>.audit.json')
        elif name == 'import':
            s.add_argument('--source', required=True)
        else:
            s.add_argument('--out', required=True)
    s = sub.add_parser('extract')
    s.add_argument('--xml', required=True)
    s.add_argument('--out', required=True)
    a = p.parse_args()
    if a.action == 'extract':
        result = [dict(n.attrib) for n in ET.parse(a.xml).iter('node')
                  if n.get('text') or n.get('content-desc')]
        save(a.out, result)
        print(f'导出{len(result)}个文本节点；请结合截图组装完整题面。')
        return
    if a.action in ('search', 'export') and not Path(a.bank).is_file():
        p.error('题库文件不存在；请检查 --bank 路径或先导入/创建题库。')
    bank = read(a.bank) if Path(a.bank).exists() else []
    if not isinstance(bank, list):
        raise ValueError('题库必须是JSON数组。')
    if a.action == 'search':
        query = a.query if a.query is not None else Path(a.query_file).read_text(encoding='utf-8-sig')
        print(json.dumps(search(bank, query, a.limit), ensure_ascii=False, indent=2))
    elif a.action == 'upsert':
        q = read(a.record)
        validate(q)
        audit_path = a.audit or str(Path(a.bank).with_suffix('.audit.json'))
        if Path(audit_path).resolve() == Path(a.bank).resolve():
            p.error('--audit 必须与 --bank 使用不同文件。')
        audit = read(audit_path) if Path(audit_path).exists() else []
        if not isinstance(audit, list):
            raise ValueError('独立操作记录必须是JSON数组。')
        record = upsert(bank, q) if verified(q) else None
        entry = dict(q, recorded_at=datetime.now(timezone.utc).isoformat())
        entry['bank_id'] = record['id'] if record else None
        entry['disposition'] = 'verified' if record else 'audit_only'
        audit.append(entry)
        save(audit_path, audit)
        if record is not None:
            save(a.bank, bank)
            print(json.dumps(record, ensure_ascii=False, indent=2))
        else:
            print('已存入独立待验证/操作记录；未加入正确答案题库。')
            if q.get('status') == 'verified_correct':
                print('警告：声称已验证，但验证证据未通过校验。', file=sys.stderr)
    elif a.action == 'import':
        source = read(a.source)
        if not isinstance(source, list):
            raise ValueError('导入文件必须是JSON数组。')
        count = 0
        for item in source:
            validate(item)
            if not verified(item):
                raise ValueError('导入文件含未验证答案，请先核验或移入独立记录。')
        for item in source:
            if any(key(q) == key(item) for q in bank):
                continue
            q = dict(item)
            q.pop('id', None)
            upsert(bank, q)
            count += 1
        save(a.bank, bank)
        print(f'导入{count}条，现有{len(bank)}条；仅导入已验证正确的答案。')
    else:
        export(bank, a.out, Path(a.bank).resolve().parent)
        print(a.out)


if __name__ == '__main__':
    main()
