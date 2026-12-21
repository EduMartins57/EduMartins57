#!/usr/bin/env python3
"""Atualiza os cartões e o calendário com dados públicos do GitHub.
Usa somente a biblioteca padrão; --snapshot permite validar uma coleta já salva.
"""
import json, os, re, sys, math, datetime as dt
from collections import Counter
from pathlib import Path
from html import escape
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
USER=os.environ.get('PROFILE_USER','EduMartins57')
API='https://api.github.com'
TOKEN=os.environ.get('GITHUB_TOKEN','')
def get(url, api=False):
    headers={'User-Agent':'EM-GitHub-Portfolio/3.0'}
    if api:
        headers['Accept']='application/vnd.github+json'
        if TOKEN: headers['Authorization']='Bearer '+TOKEN
    with urlopen(Request(url,headers=headers),timeout=30) as r:
        return r.read().decode('utf-8')
def api(path):return json.loads(get(API+path,True))

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.cells={};self.tips={};self.active=None;self.txt=''
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='td' and a.get('data-date') and 'contribution-day-component' in a.get('id',''):
            self.cells[a['id']]=(a['data-date'],int(a.get('data-level',0)))
        if tag=='tool-tip' and a.get('for','').startswith('contribution-day-component'):
            self.active=a['for'];self.txt=''
    def handle_data(self,data):
        if self.active:self.txt+=data
    def handle_endtag(self,tag):
        if tag=='tool-tip' and self.active:
            m=re.search(r'([\d,]+) contributions? on',self.txt)
            self.tips[self.active]=int(m.group(1).replace(',','')) if m else 0
            self.active=None
    def days(self):
        if len(self.cells)<300 or len(self.tips)<len(self.cells):raise ValueError('Calendário incompleto; arquivos anteriores preservados.')
        return sorted([{'date':d,'level':l,'count':self.tips[k]} for k,(d,l) in self.cells.items()],key=lambda x:x['date'])
def collect(snapshot=None):
    if snapshot:
        p=Path(snapshot);user=json.loads((p/'user.json').read_text());repos=json.loads((p/'repos.json').read_text())
        cal=(p/'calendar.html').read_text()
        lang=Counter()
        for r in repos:
            if not r['fork']:
                lang.update(json.loads((p/('lang-'+r['name']+'.json')).read_text()))
    else:
        login=quote(USER,safe='')
        user=api('/users/'+login)
        repos=[];page=1
        while True:
            b=api(f'/users/{login}/repos?type=owner&per_page=100&page={page}')
            if not isinstance(b,list):raise ValueError('Resposta inválida da API.')
            repos.extend(b)
            if len(b)<100:break
            page+=1
        lang=Counter()
        for r in repos:
            if not r['fork'] and not r.get('private'):
                lang.update(api('/repos/'+login+'/'+quote(r['name'],safe='')+'/languages'))
        cal=get('https://github.com/users/'+login+'/contributions')
    parser=CalendarParser();parser.feed(cal);days=parser.days()
    return user,repos,lang,days

def text(x,y,content,size=24,fill='#edf2f8',weight=600,anchor='start'):
    return f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(content))}</text>'
def box(x,y,w,h,fill='#111720',stroke='#343d49',r=15):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>'
def svg(w,h,body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>'
def number(v):return f'{v:,}'.replace(',','.')
def cards(user,repos,lang,days):
    public=[r for r in repos if not r.get('private') and not r['fork']]
    total=sum(d['count'] for d in days);active=sum(d['count']>0 for d in days)
    metrics=[('Repositórios públicos',user['public_repos']),('Contribuições (12 meses)',total),('Estrelas recebidas',sum(r['stargazers_count'] for r in public)),('Dias ativos (12 meses)',active),('Seguidores',user['followers']),('Seguindo',user['following'])]
    colors={'JavaScript':'#f1e05a','PHP':'#777bb4','CSS':'#663399','HTML':'#e34c26','Python':'#3572a5','Hack':'#878787','TypeScript':'#3178c6','C#':'#178600','TSQL':'#e38c00'}
    body=box(1,1,591,344)+box(608,1,591,344)
    body+=text(26,40,'Estatísticas do GitHub',28,'#ff5965',700)+text(633,40,'Linguagens mais utilizadas',28,'#ff5965',700)
    for n,(label,val) in enumerate(metrics):
        x=26+(n%2)*279;y=66+(n//2)*81
        body+=box(x,y,264,72,'#1b2430','#303b49',10)+text(x+13,y+24,label,18,'#b5c1cf',500)+text(x+13,y+58,number(val),29,'#f5f7fa',700)
    counts=lang.most_common(5);remaining=sum(lang.values())-sum(x[1] for x in counts)
    if remaining>0:counts.append(('Outras',remaining))
    denom=sum(lang.values())
    if not counts:body+=text(633,118,'Nenhuma linguagem encontrada.',21,'#b5c1cf')
    else:
        bar_x=633
        for name,count in counts:
            width=540*count/denom
            body+=f'<rect x="{bar_x:.2f}" y="66" width="{width:.2f}" height="16" fill="{colors.get(name,"#8b96a6")}"/>'
            bar_x+=width
        for i,(name,count) in enumerate(counts):
            y=118+i*34;color=colors.get(name,'#8b96a6')
            body+=f'<circle cx="641" cy="{y-7}" r="6" fill="{color}"/>'+text(658,y,name,22,'#e4eaf0',600)+text(1174,y,f'{100*count/denom:.1f}%'.replace('.',','),22,'#e4eaf0',600,'end')
    body+=text(26,331,'Dados públicos • '+days[-1]['date'][8:10]+'/'+days[-1]['date'][5:7]+'/'+days[-1]['date'][:4],17,'#8795a5',500)
    body+=text(633,331,'Por bytes nos repositórios próprios públicos',17,'#8795a5',500)
    return svg(1200,346,body)
def weeks(days):
    first=dt.date.fromisoformat(days[0]['date']);start=first-dt.timedelta(days=(first.weekday()+1)%7)
    grid={}
    for d in days:
        date=dt.date.fromisoformat(d['date']);delta=(date-start).days
        grid[(delta//7,delta%7)]=d
    return grid
def history(days):
    g=weeks(days);n=max(x for x,y in g)+1
    vals=[sum(g.get((x,y),{}).get('count',0) for y in range(7)) for x in range(n)]
    peak=max(1,max(vals));x0,y0=60,177;w=1100;h=101
    body=box(1,1,1198,228)+text(27,38,'Atividade semanal',28,'#ff5965',700)+text(1171,38,'Últimos 12 meses',20,'#aeb9c8',500,'end')
    ticks=list(range(peak+1)) if peak<=4 else sorted(set([0,round(peak/3),round(2*peak/3),peak]))
    for tick in ticks:
        y=y0-h*tick/peak;body+=f'<path d="M{x0} {y:.1f}H1160" stroke="#2c3644" stroke-dasharray="5 6"/>'+text(48,y+6,number(tick),16,'#8795a5',500,'end')
    points=[(x0+i*w/max(1,n-1),y0-v*h/peak) for i,v in enumerate(vals)]
    poly=' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
    body+=f'<polygon points="{x0},{y0} {poly} 1160,{y0}" fill="#b91633" opacity=".21"/><polyline points="{poly}" stroke="#ff495b" stroke-width="3" fill="none" stroke-linejoin="round"/>'
    for i in [0,n//4,n//2,3*n//4,n-1]:
        d=next((g[i,y]['date'] for y in range(7) if (i,y) in g),'')
        if d:body+=text(x0+i*w/max(1,n-1),209,d[8:10]+'/'+d[5:7],18,'#aeb9c8',500,'middle')
    return svg(1200,230,body)
def snake(days):
    grid=weeks(days);n=max(x for x,y in grid)+1
    colors=['#242e3a','#4c2431','#8c243b','#cf3c50','#ff7181']
    pitch=20;left=(1200-n*pitch)/2;top=56
    body=box(1,1,1198,249)+text(27,36,'Contribution Snake',27,'#ff5965',700)
    for (x,y),d in grid.items():
        body+=f'<rect x="{left+x*pitch:.1f}" y="{top+y*pitch}" width="15" height="15" rx="3" fill="{colors[min(4,d["level"])]}"><title>{d["date"]}: {d["count"]} contribuições</title></rect>'
    path=[]
    for x in range(n):
        ys=range(7) if x%2==0 else range(6,-1,-1)
        for y in ys:
            path.append((left+x*pitch+7.5,top+y*pitch+7.5))
    d='M'+' L'.join(f'{x:.1f} {y:.1f}' for x,y in path);length=(len(path)-1)*pitch
    body+=f'<path d="{d}" fill="none" stroke="#ff4b5b" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="72 {length+72}" stroke-dashoffset="72"><animate attributeName="stroke-dashoffset" from="72" to="{-length}" dur="34s" repeatCount="indefinite"/></path>'
    body+=text(27,226,'Calendário público de contribuições do GitHub',19,'#aeb9c8',500)
    body+=text(993,226,'Menos',17,'#aeb9c8',500,'end')
    for i,c in enumerate(colors):body+=f'<rect x="{1004+23*i}" y="212" width="16" height="16" rx="3" fill="{c}"/>'
    body+=text(1171,226,'Mais',17,'#aeb9c8',500,'end')
    return svg(1200,251,body)
def main():
    user,repos,lang,days=collect(sys.argv[2] if len(sys.argv)==3 and sys.argv[1]=='--snapshot' else None)
    assets={'estatisticas.svg':cards(user,repos,lang,days),'atividade.svg':history(days),'snake.svg':snake(days)}
    import xml.etree.ElementTree as ET
    for name,content in assets.items():ET.fromstring(content)
    for name,content in assets.items():(ROOT/'assets'/name).write_text(content,encoding='utf-8')
    print('Cartões atualizados:',user['login'],len(days),'dias',sum(d['count'] for d in days),'contribuições públicas')
if __name__=='__main__':main()
