import os,json,collections,datetime,html,re,sys,urllib.request,urllib.parse
from pathlib import Path
from html.parser import HTMLParser

def fetch(path):
    api=path.startswith('/')
    url='https://api.github.com'+path if api else path
    headers={'User-Agent':'1aur-profile'}
    if api and os.getenv('GH_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    if '--offline' in sys.argv or '--cache' in sys.argv:
        cache=Path('../cache')/urllib.parse.quote(path,safe='')
        if cache.exists(): return cache.read_text()
        if '--offline' in sys.argv: raise ValueError(path)
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=25) as resp:
        data=resp.read().decode()
    if '--cache' in sys.argv: cache.write_text(data)
    return data

def get(path): return json.loads(fetch(path))

repos=[]
page=1
while True:
    rows=get('/users/1aur/repos?per_page=100&page='+str(page))
    repos.extend(r for r in rows if not r['fork'] and not r['private'])
    if len(rows)<100: break
    page+=1
langs=collections.Counter()
for r in repos:
    langs.update(get('/repos/'+r['full_name']+'/languages'))
print(langs.most_common(6))
def count(query):
    data=get('/search/issues?per_page=1&q='+urllib.parse.quote('is:public is:pr '+query))
    if data['incomplete_results']: raise ValueError('Incomplete search')
    return data['total_count']
merged=count('author:1aur is:merged')
reviews=count('reviewed-by:1aur -author:1aur')
print(merged,reviews)
calendar=fetch('https://github.com/users/1aur/contributions')
class Calendar(HTMLParser):
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'data-date' in a and 'data-level' in a:
            days[datetime.date.fromisoformat(a['data-date'])]=int(a['data-level'])

days={}
Calendar().feed(calendar)
if len(days)<350: raise ValueError('Calendar format changed')
today=datetime.datetime.now(datetime.timezone.utc).date()
first=min(days)
first-=datetime.timedelta(days=(first.weekday()+1)%7)
svg=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 510" font-family="Arial,sans-serif">
<style>text{fill:#23243d}.bg{fill:#f6f6fc}.sub{fill:#505670}.track{fill:#e3e4f1}
@media(prefers-color-scheme:dark){text{fill:#f2f1fb}.bg{fill:#141829}.sub{fill:#b5bdd7}.track{fill:#282f46}}</style>
<rect class="bg" width="740" height="510" rx="16"/>''']
def label(x,y,t,size=15,style=''):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" {style}>{html.escape(str(t))}</text>')
for i,(num,title) in enumerate([(len(repos),'Public non-forks'),(merged,'Merged PRs'),(reviews,'Other authors’ PRs reviewed')]):
    x=26+211*i
    label(x,44,num,29,'font-weight="bold"')
    label(x,66,title,16,'class="sub"')
label(26,108,'Languages by bytes',20,'font-weight="bold"')
total=sum(langs.values())
for i,(name,n) in enumerate(langs.most_common(6)):
    y=138+i*26
    label(26,y,name)
    svg.append(f'<rect class="track" x="190" y="{y-11}" width="445" height="10" rx="5"/><rect fill="{["#df87ac","#9e8ce6","#70a9df","#5dbdb4","#de9778","#a692ba"][i]}" x="190" y="{y-11}" width="{445*n/max(langs.values()):.1f}" height="10" rx="5"/>')
    label(714,y,f'{n/total:.1%}',15,'text-anchor="end"')
label(26,313,'Contribution calendar',20,'font-weight="bold"')
label(714,313,today.strftime('Updated %d %b %Y'),14,'class="sub" text-anchor="end"')
for day,level in sorted(days.items()):
    offset=(day-first).days
    x=26+offset//7*12.7
    y=350+offset%7*13
    if day.day==1 and x<686: label(x,340,day.strftime('%b'),13,'class="sub"')
    color=['class="track"','fill="#bbb1ef"','fill="#a38be3"','fill="#8860cf"','fill="#653eb6"'][level]
    svg.append(f'<rect x="{x:.1f}" y="{y}" width="10.5" height="10.5" rx="2" {color}/>')
label(26,477,'Darker purple indicates more contributions on GitHub’s public calendar.',15,'class="sub"')
svg.append('</svg>')
def link(r):
    return f'[{r["name"]}]({r["html_url"]})'
by_name={r['name']:r for r in repos}
cards=[]
for name in ['sentiment-scope','dog-breed-classifier']:
    r=by_name[name]
    cards.append(f'**{link(r)}**<br>{r["language"]} · {r["license"]["spdx_id"] if r["license"] else "Source code ↗"}')
recent=sorted((r for r in repos if r['name']!='1aur' and r['pushed_at']),key=lambda r:r['pushed_at'],reverse=True)[:3]
block='\n| '+' | '.join(cards)+' |\n| --- | --- |\n\n'
block+='![GitHub public activity, language distribution and contribution calendar](./dashboard.svg)\n\n'
block+='The six languages shown are ranked by bytes across my public, non-forked repositories. PR counts cover public repositories across GitHub.\n\n'
block+='**Latest pushes to my public projects**\n\n'+'\n'.join('- '+r['pushed_at'][:10]+' · '+link(r) for r in recent)+'\n'
path=Path('README.md')
before,rest=path.read_text().split('<!-- stats:start -->')
_,after=rest.split('<!-- stats:end -->')
Path('dashboard.svg').write_text(''.join(svg))
path.write_text(before+'<!-- stats:start -->\n'+block+'\n<!-- stats:end -->'+after)
