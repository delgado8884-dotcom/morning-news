# 아침 소식: keywords.txt 의 낱말로 뉴스를 모아 index.html 을 만들고 휴대폰에 알림을 보냅니다.
import html, json, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
PER_WORD = 8      # 낱말마다 보여 줄 기사 수
PER_ALERT = 5     # 알림에 넣을 제목 수

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=20).read()

def key(title):   # 같은 소식인지 비교할 때 쓰는 모양(기호와 띄어쓰기 빼기)
    return re.sub(r'[^0-9A-Za-z가-힣]', '', title)[:18]

def collect(word, used):
    url = ('https://news.google.com/rss/search?q=' + urllib.parse.quote(word + ' when:2d')
           + '&hl=ko&gl=KR&ceid=KR:ko')
    items = []
    for it in ET.fromstring(get(url)).iter('item'):
        press = it.findtext('source') or ''
        title = (it.findtext('title') or '').removesuffix(' - ' + press).strip()
        k = key(title)
        if not k or k in used:
            continue
        used.add(k)
        press = re.sub(r'^https?://(www\.)?|/.*$', '', press) if '://' in press else press
        when = parsedate_to_datetime(it.findtext('pubDate')).astimezone(KST)
        items.append(dict(title=title, press=press, when=when, link=it.findtext('link'), key=k))
    return sorted(items, key=lambda x: x['when'], reverse=True)[:PER_WORD]

def page(groups):
    e = html.escape
    body = ''
    for word, items in groups:
        rows = ''.join(
            f'<li><a href="{e(i["link"])}">{e(i["title"])}</a>'
            f'<small>{e(i["press"])} · {i["when"]:%m월 %d일 %H:%M}</small></li>' for i in items)
        body += f'<section><h2>{e(word)}</h2><ul>{rows or "<li>새 소식이 없어요</li>"}</ul></section>'
    return f'''<!DOCTYPE html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>나의 아침 소식</title>
<style>body{{margin:0 auto;max-width:1100px;padding:24px 16px;font:17px/1.55 sans-serif;color:#1b1d20;background:#f4f5f6;word-break:keep-all}}
h1{{margin:0}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px;margin-top:18px}}
section{{background:#fff;border-radius:12px;padding:18px}}h2{{margin:0 0 6px;font-size:20px;color:#b93a00}}
ul{{list-style:none;margin:0;padding:0}}li{{padding:10px 0;border-top:1px solid #e4e6e8}}a{{color:inherit;text-decoration:none;font-weight:600}}
small{{display:block;color:#666}}</style>
<h1>나의 아침 소식</h1><div>{NOW:%Y년 %m월 %d일 %H:%M} 새로 고침</div><main>{body}</main></html>'''

def alert(items):
    topic = os.environ.get('NTFY_TOPIC', '').strip()
    if not topic or not items:
        print('알림 건너뜀:', '주제 이름이 없어요' if not topic else '새 소식이 없어요')
        return
    msg = dict(topic=topic, title=f'아침 소식 {len(items)}건',
               message='\n'.join('• ' + i['title'] for i in items[:PER_ALERT]))
    if os.environ.get('PAGE_URL'):
        msg['click'] = os.environ['PAGE_URL']
    req = urllib.request.Request('https://ntfy.sh/', json.dumps(msg).encode(), {'Content-Type': 'application/json'})
    urllib.request.urlopen(req, timeout=20)
    print('알림 보냄')

words = [w.strip() for w in open('keywords.txt', encoding='utf-8-sig') if w.strip()]
used, groups, failed = set(), [], 0
for w in words:
    try:
        groups.append((w, collect(w, used)))
    except Exception as err:
        failed += 1
        groups.append((w, []))
        print('가져오기 실패:', w, err)
if failed == len(words):
    raise SystemExit('모든 낱말에서 실패했어요. 잠시 뒤 다시 실행해 보세요.')

seen = json.load(open('seen.json', encoding='utf-8')) if os.path.exists('seen.json') else []
new = []
for n in range(PER_WORD):            # 낱말마다 하나씩 돌아가며 담기
    new += [g[n] for _, g in groups if len(g) > n and g[n]['key'] not in seen]
open('index.html', 'w', encoding='utf-8').write(page(groups))
alert(new)
json.dump((seen + [i['key'] for i in new])[-500:], open('seen.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('모은 기사', sum(len(g) for _, g in groups), '건, 새 기사', len(new), '건')
