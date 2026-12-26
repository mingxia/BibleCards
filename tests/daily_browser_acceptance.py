"""Production UI regression for Daily Light; deterministic speech is simulated."""
from datetime import datetime, timezone, timedelta
from collections import Counter
from browser_acceptance import (
    DAILY, BIBLE, ROOT, URL, MOCK_SPEECH, btn, wait_guide, measure, visible,
    mark, layout, state, FAVS, sync_playwright, expect, os, re, subprocess, time,
)

COMPLETED = 'biblecards.daily-completed.v8'
ENTRIES = {(e['date'], e['period']): e for e in DAILY['entries']}

def expected(group):
    return ''.join(BIBLE['cards'][c][7][r][1] for c, r in group['rows'])

def fixed_date(page, date):
    month, day = map(int, date.split('-'))
    page.clock.set_fixed_time(datetime(2024, month, day, 12, tzinfo=timezone(timedelta(hours=8))))

def open_entry(page, period):
    btn(page,'今日晨晚读').click()
    page.get_by_role('button',name=re.compile('今日'+('晨读' if period=='morning' else '晚读'))).click()

def check_group(page, entry, i):
    group = entry['groups'][i]
    expect(page.locator('.footnote span')).to_have_text(f"经文 {i+1} / {len(entry['groups'])}")
    assert measure(page) == expected(group), (entry['date'],entry['period'],i,mark(page))
    if group.get('combinedBoundaries'):
        expect(page.locator('.daily-boundary')).to_contain_text('中文合并节完整保留')
        for boundary in group['combinedBoundaries']:
            assert boundary['label'] in page.locator('.verse-measure sup').all_text_contents(), (group,mark(page))
    else:
        expect(page.locator('.daily-boundary')).to_have_count(0)
    layout(page)

def read_group(page, entry, i):
    # Move across every visible page, not just to the next page.
    check_group(page,entry,i)
    parts=[]
    foot=f"经文 {i+1} / {len(entry['groups'])}"
    for _ in range(100):
        parts.append(visible(page))
        btn(page,'下一段经文').click()
        page.wait_for_timeout(50)
        if page.locator('.footnote span').inner_text()!=foot:
            assert i<len(entry['groups'])-1
            break
        if i==len(entry['groups'])-1 and ''.join(parts)==expected(entry['groups'][i]):
            break
    else:
        raise AssertionError('Failed to advance to the next reference group')
    assert ''.join(parts)==expected(entry['groups'][i]),(entry['date'],entry['period'],i,len(parts))

def read_entry(page, entry):
    for i in range(len(entry['groups'])):
        read_group(page,entry,i)
    expect(page.locator('.footnote span')).to_have_text(f"经文 {len(entry['groups'])} / {len(entry['groups'])}")

def main():
    server=subprocess.Popen(['node','scripts/serve-static.mjs'],cwd=ROOT,env=dict(os.environ,PORT='38127'))
    try:
        time.sleep(.5)
        with sync_playwright() as p:
            opts={'headless':True,'args':['--no-sandbox','--disable-gpu']}
            if os.environ.get('BIBLECARDS_CHROMIUM'):opts['executable_path']=os.environ['BIBLECARDS_CHROMIUM']
            browser=p.chromium.launch(**opts)
            c=browser.new_context(viewport={'width':360,'height':640},is_mobile=True,has_touch=True,locale='zh-CN',timezone_id='Asia/Shanghai')
            c.add_init_script(MOCK_SPEECH)
            page=c.new_page();errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            # Six merged verse boundaries, nonascending references, an intentional repeat,
            # both leap-day entries, corrected September 9 heading.
            cases={(e['date'],e['period']) for e in DAILY['entries'] if any(g.get('combinedBoundaries') for g in e['groups'])}
            duplicate=next(e for e in DAILY['entries'] if any(n>1 for n in Counter(tuple(r) for g in e['groups'] for r in g['rows']).values()))
            cases.update([('01-09','evening'),('02-29','morning'),('02-29','evening'),('09-09','morning'),(duplicate['date'],duplicate['period'])])
            for date,period in sorted(cases):
                fixed_date(page,date);page.goto(URL);wait_guide(page)
                open_entry(page,period);read_entry(page,ENTRIES[date,period])
                btn(page,'返回原阅读位置').click()
                expect(page.locator('.reference')).to_have_text('创世记 1:1-2')
                print(f'PASS {date} {period}: exact visible pages and return',flush=True)
            print(f'PASS all 6 combined boundaries, nonascending reference, intentional repeats, leap day, corrected 09-09, exact visible pages ({len(cases)} entries)',flush=True)
            fixed_date(page,'01-23');page.goto(URL);wait_guide(page);open_entry(page,'evening')
            e=ENTRIES['01-23','evening']
            for i in range(2):read_group(page,e,i)
            check_group(page,e,2)
            btn(page,'收藏经文').click()
            fav=state(page,FAVS)[0];assert fav=='daily:01-23:evening:2',fav
            btn(page,'完成本次晚读').click()
            before=state(page,COMPLETED);assert before==['2024-01-23-evening'],before
            fixed_date(page,'01-24');page.reload();wait_guide(page)
            btn(page,'设置及记录').click();page.get_by_role('button',name=re.compile('我的收藏')).click()
            page.locator('.dialog .small-item').click()
            check_group(page,e,2)
            expect(page.locator('.scope-pill')).to_contain_text('01-23 晚读')
            btn(page,'结束本次读经').click()
            assert state(page,COMPLETED)==before
            expect(page.locator('.reference')).to_have_text('创世记 1:1-2')
            print('PASS exact daily favourite, historical reopening, return and unchanged completion',flush=True)
            fixed_date(page,'01-09');page.reload();wait_guide(page);open_entry(page,'evening')
            e=ENTRIES['01-09','evening']
            btn(page,'连续朗读').click()
            page.wait_for_function("window.__speechTest.texts().length===1")
            for _ in range(200):
                if not page.locator('.header-status').count():break
                page.evaluate("window.__speechTest.finish()");page.wait_for_timeout(25)
            assert not page.locator('.header-status').count()
            assert ''.join(page.evaluate("window.__speechTest.texts()"))==''.join(map(expected,e['groups']))
            check_group(page,e,len(e['groups'])-1)
            assert state(page,COMPLETED)==before
            btn(page,'返回原阅读位置').click()
            page.wait_for_function("!!navigator.serviceWorker.controller")
            c.set_offline(True);page.reload();wait_guide(page)
            open_entry(page,'evening');check_group(page,e,0)
            btn(page,'返回原阅读位置').click()
            c.set_offline(False)
            assert not errors,errors
            print('PASS exact continuous mocked speech (original order, no adjacent verses), stops at entry boundary; actual offline daily reload',flush=True)
            c.close();browser.close()
    finally:
        server.terminate();server.wait()

if __name__=='__main__':main()
