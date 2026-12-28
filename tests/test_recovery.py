import base64,copy,hashlib,json,pathlib,re,os
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
fixture=root/'index.html'
demo=json.loads((root/'examples/workspace.json').read_text())['data']
initial='a'*40
remote={};sha=initial;receipt=None;writes=[];private=True
def fresh():
 global remote,sha,receipt,writes,private
 remote={'schema_version':1,'source':'MOCK ONLY','revision':1,'synced_at':'2026-01-01T00:00:00Z','data':copy.deepcopy(demo)}
 sha=initial;receipt=None;writes=[];private=True
def payload(x):return base64.b64encode(json.dumps(x,ensure_ascii=False).encode()).decode()
def route(r):
 global remote,sha,receipt,writes
 u=r.request.url
 if u.startswith('file:'):return r.continue_()
 if not u.startswith('https://api.github.com/repos/example-user/mock-private'):return r.abort()
 h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,PUT,OPTIONS'}
 if r.request.method=='OPTIONS':return r.fulfill(status=204,headers=h)
 if '/contents/' not in u:return r.fulfill(status=200,headers=h,json={'private':private,'full_name':'example-user/mock-private','default_branch':'main'})
 if 'read-receipt.json' in u:
  assert r.request.method=='GET'
  return r.fulfill(status=200,headers=h,json={'sha':'f'*40,'encoding':'base64','content':payload(receipt)}) if receipt else r.fulfill(status=404,headers=h,json={})
 if r.request.method=='GET':return r.fulfill(status=200,headers=h,json={'sha':sha,'encoding':'base64','content':payload(remote)})
 body=r.request.post_data_json
 if body['sha']!=sha:return r.fulfill(status=409,headers=h,json={})
 remote=json.loads(base64.b64decode(body['content']));sha=hashlib.sha1(json.dumps(remote,ensure_ascii=False).encode()).hexdigest();writes.append(copy.deepcopy(remote));return r.fulfill(status=200,headers=h,json={'content':{'sha':sha}})
def task(id):return next(t for t in remote['data']['tasks'] if t['id']==id)
def launch(pw,online=False,viewport={'width':1280,'height':800}):
 b=pw.chromium.launch(headless=True,**({'executable_path':os.environ['CHROMIUM_EXECUTABLE'],'args':['--no-sandbox','--disable-dev-shm-usage','--single-process','--no-zygote']} if os.environ.get('CHROMIUM_EXECUTABLE') else {'args':['--no-sandbox','--disable-dev-shm-usage']}))
 c=b.new_context(viewport=viewport,is_mobile=viewport['width']<500,has_touch=viewport['width']<500);c.route('**/*',route)
 p=c.new_page();errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.on('dialog',lambda d:d.accept())
 script="""localStorage.setItem('moye-community-opening-pref-v1','done');localStorage.setItem('moye-splash-v4','off');window.pendingEvents=[];window.mockExport=true;window.exported='';window.NativeDesk={windows:true,getToken:async()=>localStorage.getItem('TEST_TOKEN_630')||'',saveToken:async t=>localStorage.setItem('TEST_TOKEN_630',t),forgetToken:async()=>localStorage.removeItem('TEST_TOKEN_630'),setPending:async n=>window.pendingEvents.push(n),exportJson:async (raw,name)=>{window.exported=raw;return window.mockExport}};"""
 if online:script+="localStorage.setItem('TEST_TOKEN_630','github_pat_MOCK_TEST_NOT_A_REAL_TOKEN');localStorage.setItem('moye-community-repo-v1','example-user/mock-private');"
 c.add_init_script(script);p.goto(fixture.as_uri());p.wait_for_function('()=>!credentialLoading')
 if online:p.wait_for_function("()=>document.querySelector('#syncState').textContent==='已同步'")
 return b,p,errs
def add_task(p,title):
 p.locator('#newTop').click();p.locator('#f-title').fill(title);p.locator('#taskForm button[type=submit]').click()
def screenshot(p,name):p.screenshot(path=str(root/'docs'/(name+'.png')))
def wait_synced(p):p.wait_for_function("()=>document.querySelector('#syncState').textContent==='已同步'",timeout=20000)
with sync_playwright() as pw:
 fresh();b,p,errs=launch(pw)
 assert p.locator('#syncNoticeTitle').inner_text()=='未连接 GitHub'
 add_task(p,'虚构离线任务')
 assert p.locator('#syncNoticeTitle').inner_text()=='未连接 GitHub · 有待同步修改';assert p.evaluate('window.pendingEvents.at(-1)')==1
 p.reload();p.wait_for_function("()=>document.querySelector('#syncNoticeTitle').textContent.includes('待同步修改')")
 p.locator('#nav [data-view=tasks]').click();p.locator('#query').fill('虚构离线任务');p.locator('#resultList .task-check').click();p.locator('#completionResult').fill('已完成模拟验证');p.locator('#completeForm button[type=submit]').click()
 assert p.locator('.toast-action').is_visible();p.locator('.toast-action').click();assert '完成结果：已完成模拟验证' in p.locator('#resultList').inner_text()
 p.locator('#syncNoticeAction').click();p.locator('#ghRepo').fill('example-user/mock-private');p.locator('#ghToken').fill('github_pat_MOCK_TEST_NOT_A_REAL_TOKEN');p.locator('#ghForm button.primary').click();wait_synced(p)
 assert p.locator('#syncHint').is_visible() and '尚未确认读取' in p.locator('#syncHint').inner_text()
 assert any(t['title']=='虚构离线任务' and t['status']=='done' for t in remote['data']['tasks'])
 receipt={'schema_version':1,'revision':remote['revision'],'sha':sha,'read_at':'2026-01-01T00:10:00Z'}
 p.locator('#syncNow').click();p.wait_for_function("()=>document.querySelector('#syncHint').textContent.includes('协作者已读取')")
 screenshot(p,'01-read-receipt')
 assert not errs,errs;b.close();print('PASS offline, complete jump, GitHub receipt mismatch/match and actual mock sync')
 # Test conflict preserving unrelated updates and stale revalidation
 fresh();b,p,errs=launch(pw,online=True)
 p.locator('#nav [data-view=tasks]').click();p.locator('#resultList [data-edit=demo-spec]').click();p.locator('#taskForm .task-more summary').first.click();p.locator('#f-notes').fill('本机备注')
 task('demo-spec')['notes']='云端备注';task('demo-exercise')['next']='云端独立更新';remote['revision']=2;sha='b'*40
 p.locator('#taskForm button[type=submit]').click();p.wait_for_function("()=>document.querySelector('#syncState').textContent==='需处理冲突'")
 assert p.locator('#cloudLocal').count()==0 and p.locator('#cloudRemote').count()==0
 p.locator('#syncNoticeAction').click();assert p.locator('.conflict-item').count()==1
 screenshot(p,'02-field-chooser')
 p.locator("input[name=choose0][value=local]").check()
 # Another remote update after opening chooser. Choosing stale field must not commit.
 task('demo-exercise')['next']='云端最新独立更新';remote['revision']=3;sha='c'*40
 p.locator('#conflictForm button[type=submit]').click()
 p.wait_for_function("()=>!document.querySelector('#modal').classList.contains('open')")
 assert not writes and p.locator('#syncNoticeTitle').inner_text().startswith('同步冲突')
 p.locator('#syncNoticeAction').click();p.locator("input[name=choose0][value=local]").check();p.locator('#conflictForm button[type=submit]').click()
 wait_synced(p);assert task('demo-spec')['notes']=='本机备注' and task('demo-exercise')['next']=='云端最新独立更新'
 assert p.evaluate("!!localStorage.getItem('moye-community-conflict-both-v2')")
 assert not errs,errs
 b.close();print('PASS field conflict preserves unrelated remote edit; stale choice invalidated; both-side backup saved')
 # Cache recovery actual previous version, no silent fallback
 fresh();b,p,errs=launch(pw)
 add_task(p,'上一份可恢复事项');add_task(p,'最近的未同步事项')
 p.evaluate("""()=>{let c=JSON.parse(localStorage.getItem('moye-community-cache-v1'));c.data.tasks[0].progress='x'.repeat(10001);localStorage.setItem('moye-community-cache-v1',JSON.stringify(c))}""")
 rawold=p.evaluate("localStorage.getItem('moye-community-cache-v1')")
 p.reload();p.wait_for_function('()=>recoveryMode===true')
 assert p.locator('#newTop').is_disabled() and p.locator('.recovery-card').is_visible() and p.locator('#missionSlot').is_hidden()
 assert p.evaluate("localStorage.getItem('moye-community-cache-v1')")==rawold
 assert p.locator('#recoverGood').is_disabled()
 screenshot(p,'03-recovery-locked')
 p.locator('#recoverExport').click();assert p.locator('#recoverGood').is_enabled()
 assert '最近的未同步事项' in json.loads(p.evaluate('window.exported'))['raw_cache']
 p.locator('#recoverGood').click();p.wait_for_function("()=>!recoveryMode")
 assert p.evaluate("data.tasks.some(t=>t.title==='上一份可恢复事项')")
 assert not p.evaluate("data.tasks.some(t=>t.title==='最近的未同步事项')")
 assert not errs,errs
 b.close();print('PASS corrupted local raw preserved, export required, previous-good recovery; most recent raw retained externally')
 # Cloud recovery only after export: no upload or raw replacement beforehand
 fresh();b,p,errs=launch(pw,online=True)
 add_task(p,'坏缓存时尚未同步')
 # Force immediate corrupt cache before debounce; reload, lock and confirm raw intact
 p.evaluate("""()=>{let c=JSON.parse(localStorage.getItem('moye-community-cache-v1'));c.data.tasks[0].progress='z'.repeat(10001);localStorage.setItem('moye-community-cache-v1',JSON.stringify(c))}""")
 rawold=p.evaluate("localStorage.getItem('moye-community-cache-v1')")
 p.reload();p.wait_for_function('()=>recoveryMode&&!credentialLoading')
 assert p.locator('#recoverCloud').is_disabled() and len(writes)==0 and p.evaluate("localStorage.getItem('moye-community-cache-v1')")==rawold
 p.locator('#recoverExport').click();assert p.locator('#recoverCloud').is_enabled()
 p.locator('#recoverCloud').click();p.wait_for_function('()=>!recoveryMode')
 assert len(writes)==0 and not p.evaluate("data.tasks.some(t=>t.title==='坏缓存时尚未同步')")
 assert '坏缓存时尚未同步' in json.loads(p.evaluate('window.exported'))['raw_cache']
 assert not errs,errs;b.close();print('PASS cloud recovery requires exported raw, reads cloud only, no push')
 # Limit and merge import tests
 fresh();b,p,errs=launch(pw)
 res=p.evaluate("""()=>{const a=clone(data);a.tasks[0].links=Array.from({length:16},(_,i)=>({label:'演示'+i,url:'https://example.com/'+i}));a.tasks[0].history=Array.from({length:101},(_,i)=>({at:'2026-01-01T00:00:00Z',text:'历史'+i}));const n=normalize(a);return[n.tasks[0].links.length,n.tasks[0].history.length]}""")
 assert res==[16,101]
 assert p.evaluate("""()=>{const a=clone(data);a.tasks[0].notes='恢复备份备注';const old=data.tasks[0].notes;merge(a);return data.tasks.some(t=>t.title.includes('导入副本')&&t.notes==='恢复备份备注')&&data.tasks[0].notes===old}""")
 b.close();print('PASS links/history preservation and non-destructive backup merge')
 # Narrow web layout actual larger touch target
 fresh();b,p,errs=launch(pw,viewport={'width':390,'height':844})
 rect=p.locator('.task-check').first.bounding_box();assert rect['width']>=44 and rect['height']>=44
 assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 screenshot(p,'04-mobile-touch');b.close();print('PASS 390px web, 44px completion target')
