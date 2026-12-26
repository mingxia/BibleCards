"""Production-static-export browser smoke/regression suite.

Install playwright and a Chromium runtime separately. Run:
  npm run build
  python tests/browser_acceptance.py
Set BIBLECARDS_CHROMIUM to a custom executable; default is Playwright Chromium.
Speech events are intentionally mocked for deterministic logic checks, not
a substitute for listening on real Android/iOS devices.
"""
import json
import os
import re
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
BIBLE = json.loads((ROOT / 'public/data/bible-cards.json').read_text())
TOPICS = json.loads((ROOT / 'public/data/topic-library.json').read_text())
DAILY = json.loads((ROOT / 'public/data/daily.json').read_text())
LIB = TOPICS['localization']
ADDRESS = 'biblecards.address.v1'
POSITION = 'biblecards.topic-position.v1'
CONFIG = 'biblecards.settings.v8'
FAVS = 'biblecards.favorites.v8'
PROGRESS = 'biblecards.progress.v8'
URL = 'http://127.0.0.1:38127/'
MOCK_SPEECH = """
(() => {
  class Utterance { constructor(text){this.text=text} }
  let active=null;
  const issued=[];
  Object.defineProperty(window,'SpeechSynthesisUtterance',{value:Utterance,configurable:true});
  Object.defineProperty(window,'speechSynthesis',{value:{
    getVoices:()=>[{name:'Test Mandarin',lang:'zh-CN',localService:true}],
    get speaking(){return !!active},paused:false,resume(){},
    speak(u){active=u;issued.push(u);u.onstart?.()},
    cancel(){active=null}
  },configurable:true});
  window.__speechTest={texts:()=>issued.map(u=>u.text),finish:()=>{const u=active;active=null;u?.onend?.()},stale:()=>issued.at(-1)?.onend?.(),error:()=>{const u=active;active=null;u?.onerror?.({error:'network'})}};
})();
"""

def btn(page, name):
    return page.get_by_role('button',name=name,exact=True)

def wait_guide(page):
    page.locator('.reference').wait_for()
    if btn(page,'开始阅读').is_visible(): btn(page,'开始阅读').click()
    if btn(page,'稍后再说').is_visible(): btn(page,'稍后再说').click()

def state(page,key):
    return page.evaluate('(key)=>JSON.parse(localStorage.getItem(key))',key)

def mark(page):
    return page.locator('.reference').inner_text()

def measure(page):
    return ''.join(page.locator('.verse-measure .verse-text').all_text_contents())

def visible(page):
    return ''.join(page.locator('.verses .verse-text').all_text_contents())

def expected_passage(pid):
    return ''.join(BIBLE['cards'][s['cardId']][7][i][1]
                   for s in LIB['passageMappings'][pid]['slices'] for i in s['rowIndices'])

def layout(page):
    info=page.evaluate("""() => {
      const root=document.documentElement, v=document.querySelector('.verses');
      const foot=document.querySelector('.footer').getBoundingClientRect();
      return {width:root.clientWidth,scrollWidth:root.scrollWidth,foot:foot.bottom,viewport:innerHeight,
              verseHeight:v.clientHeight,verseScroll:v.scrollHeight,font:getComputedStyle(v.querySelector('.verse')).fontSize};
    }""")
    assert info['scrollWidth']<=info['width']+1, info
    assert info['foot']<=info['viewport']+1, info
    assert info['verseHeight']>0, info
    return info

def choose_topic(page, topic):
    page.locator('.scope-pill').click()
    cat=LIB['categoryLabels'][topic['categoryId']]
    page.get_by_role('button',name=re.compile('^'+re.escape(cat)+r'\s*\d+ 个主题')).click()
    label=LIB['topicLabels'][topic['id']]
    page.get_by_role('button',name=re.compile('^'+re.escape(label)+r'\s*·')).click()
    page.wait_for_function("(id)=>JSON.parse(localStorage.getItem('biblecards.settings.v8')).scope===id",arg=topic['id'])
    pid=state(page,POSITION)['id']
    assert pid in topic['passageIds'], (topic['id'],pid)
    assert measure(page)==expected_passage(pid), pid
    return pid

def touch(page,dx,dy,area='.verses',start_at_center=False):
    # Dispatch real CDP touch events at the centre of the text viewport.
    r=page.locator(area).bounding_box()
    x=r['x']+r['width']/2-(0 if start_at_center else dx/2); y=r['y']+r['height']/2-(0 if start_at_center else dy/2)
    cdp=page.context.new_cdp_session(page)
    cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
    for i in range(1,9):
        cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/8,'y':y+dy*i/8}]})
        time.sleep(.02)
    cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    cdp.detach()
    page.wait_for_timeout(450)

def main():
    env=dict(os.environ,PORT='38127')
    server=subprocess.Popen(['node','scripts/serve-static.mjs'],cwd=ROOT,env=env)
    try:
        time.sleep(.45)
        with sync_playwright() as p:
            kw={'headless':True,'args':['--no-sandbox','--disable-gpu']}
            if os.environ.get('BIBLECARDS_CHROMIUM'):kw['executable_path']=os.environ['BIBLECARDS_CHROMIUM']
            browser=p.chromium.launch(**kw)
            errors=[]
            c=browser.new_context(viewport={'width':360,'height':640},is_mobile=True,has_touch=True,locale='zh-CN',timezone_id='Asia/Shanghai')
            page=c.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(URL)
            wait_guide(page)
            assert mark(page)=='创世记 1:1-2'
            assert layout(page)['font']=='32px'
            assert measure(page)==''.join(r[1] for r in BIBLE['cards'][0][7])
            page.wait_for_function("!!navigator.serviceWorker.controller")
            cdp=c.new_cdp_session(page)
            assert not cdp.send('Page.getAppManifest').get('errors')
            assert not cdp.send('Page.getInstallabilityErrors')['installabilityErrors']
            cdp.detach()
            print('PASS first-use, 32px, actual production HTML, service worker, installability checks',flush=True)
            touch(page,-120,0)
            expect(page.locator('.reference')).to_have_text('创世记 1:3-5')
            touch(page,120,0)
            expect(page.locator('.reference')).to_have_text('创世记 1:1-2')
            touch(page,90,90)
            expect(page.locator('.reference')).to_have_text('创世记 1:1-2')
            preview=page.locator('.edge-card strong').inner_text()
            touch(page,0,-120)
            assert mark(page).startswith(preview), (mark(page),preview)
            btn(page,'↶ 回到刚才').click()
            expect(page.locator('.reference')).to_have_text('创世记 1:1-2')
            print('PASS horizontal/vertical/diagonal touch and undo',flush=True)
            btn(page,'设置及记录').click()
            page.locator('#font-size').select_option('42')
            btn(page,'关闭').click()
            assert layout(page)['font']=='42px'
            btn(page,'经文定位').click()
            selects=page.locator('.dialog select')
            selects.nth(0).select_option('0')
            selects.nth(1).select_option('24')
            selects.nth(2).select_option('30')
            btn(page,'跳转到经文').click()
            assert state(page,ADDRESS)['verse']=='29-30'
            expect(page.locator('.verse.located')).to_have_count(1)
            assert state(page,PROGRESS)==306
            print('PASS 42px and combined-verse lookup',flush=True)
            # Select every official theme through its real menu, verify scope and full rendered text.
            for t in TOPICS['topics']:choose_topic(page,t)
            print('PASS all 37 themes through actual UI',flush=True)
            # Walk through every visible page of a long reviewed passage.
            long_id=max((p['id'] for p in TOPICS['passages']),key=lambda pid:len(expected_passage(pid)))
            long_topic=next(t for t in TOPICS['topics'] if long_id in t['passageIds'])
            page.evaluate('''([id,scope])=>{
                const c=JSON.parse(localStorage.getItem('biblecards.settings.v8'));
                c.scope=scope;localStorage.setItem('biblecards.settings.v8',JSON.stringify(c));
                localStorage.setItem('biblecards.topic-position.v1',JSON.stringify({id,anchor:0}));
            }''',[long_id,long_topic['id']])
            page.reload();wait_guide(page)
            collected=[];pages=0
            while state(page,POSITION) and state(page,POSITION)['id']==long_id:
                collected.append(visible(page));pages+=1
                assert pages<150,'Page transition did not reach following Bible card'
                btn(page,'下一段经文').click()
                page.wait_for_timeout(35)
            assert ''.join(collected)==expected_passage(long_id),(long_id,pages)
            print(f'PASS complete visible-page reading of {long_id} ({pages} pages)',flush=True)
            generosity=next(t for t in TOPICS['topics'] if t['id']=='generosity')
            pid=choose_topic(page,generosity)
            touch(page,0,120,area='.card-head',start_at_center=True)
            new=state(page,POSITION)['id']
            assert new!=pid and new in generosity['passageIds']
            assert measure(page)==expected_passage(new)
            btn(page,'↶ 回到刚才').click()
            assert state(page,POSITION)['id']==pid
            btn(page,'收藏经文').click()
            assert pid in state(page,FAVS)
            page.reload()
            wait_guide(page)
            assert state(page,POSITION)['id']==pid and measure(page)==expected_passage(pid)
            expect(btn(page,'取消收藏')).to_be_visible()
            btn(page,'设置及记录').click()
            page.get_by_role('button',name=re.compile('我的收藏')).click()
            assert page.locator('.dialog .small-item').count()==1
            page.locator('.dialog .small-item').click()
            assert state(page,POSITION)['id']==pid
            print('PASS theme random, return, favourite and reload',flush=True)
            btn(page,'今日晨晚读').click()
            page.get_by_role('button',name=re.compile('今日晨读')).click()
            assert '今日晨读' in page.locator('.scope-pill').inner_text()
            # Entry routing / return only; content accuracy audited independently.
            btn(page,'完成本次晨读').click()
            assert state(page,POSITION)['id']==pid
            btn(page,'今日晨晚读').click()
            expect(page.get_by_role('button',name=re.compile('今日晨读.*已完成'))).to_be_visible()
            btn(page,'关闭').click()
            page.wait_for_function("!!navigator.serviceWorker.controller")
            cache_list=page.evaluate("async()=>{const k=await caches.keys();return (await (await caches.open(k.find(x=>x.startsWith('biblecards-')))).keys()).map(r=>new URL(r.url).pathname)}")
            assert all('/data/'+f in cache_list for f in ['bible-cards.json','daily.json','topic-library.json'])
            assert '/data/topics.json' not in cache_list
            c.set_offline(True)
            page.reload()
            wait_guide(page)
            assert state(page,POSITION)['id']==pid
            assert measure(page)==expected_passage(pid)
            c.set_offline(False)
            assert not errors,errors
            print('PASS daily entry/return/completed status, real offline reload',flush=True)
            c.close()
            # Oversized sentence on a low-height phone at maximum font size.
            small=browser.new_context(viewport={'width':320,'height':480},is_mobile=True,has_touch=True,timezone_id='Asia/Shanghai')
            small.add_init_script("""localStorage.setItem('biblecards.progress.v8','1417');localStorage.setItem('biblecards.guide.v1','true');localStorage.setItem('biblecards.settings.v8',JSON.stringify({fontSize:42,rate:.9,morningTime:'07:00',eveningTime:'20:00',scope:'all'}));""")
            tiny=small.new_page();tiny.goto(URL);wait_guide(tiny)
            assert layout(tiny)['verseScroll']>layout(tiny)['verseHeight']
            before=mark(tiny)
            touch(tiny,0,-100)
            assert mark(tiny)==before, 'Long verse scroll incorrectly changed card'
            assert tiny.locator('.verses').evaluate('(v)=>v.scrollTop')>0
            touch(tiny,0,100)
            assert mark(tiny)==before and tiny.locator('.verses').evaluate('(v)=>v.scrollTop')==0
            btn(tiny,'下一段经文').click()
            assert tiny.locator('.verses').evaluate('(v)=>v.scrollTop')==0
            small.close()
            print('PASS maximum font long sentence scroll-before-random, prior scroll reset',flush=True)
            # Speech logic, using a deterministic fake voice.
            s=browser.new_context(viewport={'width':1280,'height':800},locale='zh-CN',timezone_id='Asia/Shanghai')
            s.add_init_script(MOCK_SPEECH)
            pg=s.new_page(); pg.on('pageerror',lambda e:errors.append(str(e)))
            pg.goto(URL);wait_guide(pg)
            btn(pg,'单读本卡').click()
            pg.wait_for_function("window.__speechTest.texts().length===1")
            expect(pg.locator('.header-status')).to_have_text('诵读中')
            expect(pg.locator('.verse.active')).to_have_count(1)
            pg.locator('.verse.active').click()
            expect(pg.locator('.header-status')).to_have_text('已暂停')
            pg.evaluate("window.__speechTest.stale()")
            expect(pg.locator('.header-status')).to_have_text('已暂停')
            pg.locator('.verse.active').click()
            pg.wait_for_function("window.__speechTest.texts().length===2")
            btn(pg,'结束').click()
            pg.evaluate("window.__speechTest.stale()")
            assert pg.locator('.header-status').count()==0
            btn(pg,'连续朗读').click()
            pg.wait_for_function("window.__speechTest.texts().length>=3")
            for _ in range(2):pg.evaluate("window.__speechTest.finish()");pg.wait_for_timeout(80)
            expect(pg.locator('.reference')).to_have_text('创世记 1:3-5')
            pg.evaluate("window.__speechTest.error()")
            assert pg.locator('.header-status').count()==0
            btn(pg,'设置及记录').click()
            pg.get_by_role('button',name=re.compile('听读记录')).click()
            expect(pg.locator('.dialog .small-item')).to_have_count(7)
            pg.keyboard.press('Escape')
            expect(pg.locator('.dialog h2')).to_have_text('设置')
            pg.keyboard.press('Escape')
            assert pg.locator('.dialog').count()==0
            assert not errors,errors
            layout(pg)
            print('PASS simulated speech start/pause/resume/stale callbacks/continuous/error and history, Escape',flush=True)
            s.close()
            browser.close()
    finally:
        server.terminate();server.wait()

if __name__=='__main__': main()
