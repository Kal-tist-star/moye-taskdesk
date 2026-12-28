"""Offline and mock GitHub interaction tests. No real token or repository is used."""
import base64, copy, hashlib, json, os, pathlib, re
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1]
DEMO=json.loads((ROOT/'examples/workspace.json').read_text())
SHA='a'*40
REPO='example-user/mock-private'
TOKEN='github_pat_FAKE_TEST_TOKEN_NOT_VALID'
remote=copy.deepcopy(DEMO); sha=SHA; writes=[];requests=[];private_repo=True
def route(r):
 global remote,sha
 url=r.request.url
 if url.startswith('file:'):return r.continue_()
 if not url.startswith('https://api.github.com/repos/'+REPO):return r.abort()
 requests.append(url)
 h={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,PUT,OPTIONS'}
 if r.request.method=='OPTIONS':return r.fulfill(status=204,headers=h)
 if '/contents/' not in url:return r.fulfill(status=200,headers=h,json={'private':private_repo,'full_name':REPO,'default_branch':'main'})
 if r.request.method=='GET':
  return r.fulfill(status=200,headers=h,json={'sha':sha,'encoding':'base64','content':base64.b64encode(json.dumps(remote,ensure_ascii=False).encode()).decode()})
 body=r.request.post_data_json
 assert r.request.method=='PUT'
 if body['sha']!=sha:return r.fulfill(status=409,headers=h,json={})
 remote=json.loads(base64.b64decode(body['content']));sha=hashlib.sha1(json.dumps(remote,ensure_ascii=False).encode()).hexdigest();writes.append(remote)
 return r.fulfill(status=200,headers=h,json={'content':{'sha':sha}})
def main():
 global private_repo
 with sync_playwright() as pw:
  settings={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
  if os.environ.get('CHROMIUM_EXECUTABLE'):
   settings.update(executable_path=os.environ['CHROMIUM_EXECUTABLE'],args=settings['args']+['--single-process','--no-zygote'])
  b=pw.chromium.launch(**settings)
  c=b.new_context(viewport={'width':1280,'height':800})
  c.route('**/*',route)
  c.add_init_script("""window.NativeDesk={windows:true,getToken:async()=>localStorage.getItem('TEST_ONLY_FAKE_TOKEN')||'',saveToken:async t=>localStorage.setItem('TEST_ONLY_FAKE_TOKEN',t),forgetToken:async()=>localStorage.removeItem('TEST_ONLY_FAKE_TOKEN')};""")
  p=c.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto((ROOT/'index.html').as_uri());p.wait_for_function("()=>document.querySelector('#syncState').textContent==='未连接'")
  assert p.locator('.simple-news').count()==1 and len(requests)==0
  assert p.locator('#nav .navbtn').count()==4
  p.screenshot(path=str(ROOT/'docs/demo-home.png'))
  # New task and offline persistence
  p.locator('#newTop').click();p.locator('#f-title').fill('虚构测试任务');p.locator('#f-next').fill('下一步');assert not p.locator('#f-notes').is_visible()
  p.locator('#taskForm button[type=submit]').click()
  p.reload();p.locator('#nav [data-view=tasks]').click();p.locator('#query').fill('虚构测试任务')
  assert p.locator('#resultList .simple-task').count()==1
  p.locator('#nav [data-view=settings]').click();p.locator('[data-gh-connect]').click()
  assert p.locator('#ghRepo').input_value()=='' and p.locator('#ghRemember').is_checked()
  p.locator('#ghRepo').fill(REPO);p.locator('#ghToken').fill(TOKEN);p.locator('#ghForm button.primary').click()
  p.wait_for_function("()=>document.querySelector('#syncState').textContent==='已同步'",timeout=20000)
  assert len(writes)==1 and any(t['title']=='虚构测试任务' for t in remote['data']['tasks'])
  p.reload();p.wait_for_function("()=>document.querySelector('#syncState').textContent==='已同步'")
  assert p.evaluate('credentialState')=='已从本机安全存储恢复'
  p.locator('#nav [data-view=tasks]').click();p.locator('#query').fill('虚构测试任务')
  p.locator('#resultList .task-check').click();p.locator('#completionResult').fill('演示：已完成')
  p.screenshot(path=str(ROOT/'docs/demo-complete.png'))
  p.locator('#completeForm button[type=submit]').click();p.wait_for_function("()=>document.querySelector('#syncState').textContent==='已同步'",timeout=20000)
  t=next(t for t in remote['data']['tasks'] if t['title']=='虚构测试任务');assert t['status']=='done' and t['progress']=='完成结果：演示：已完成' and t['next']==''
  assert p.evaluate("""()=>{const a=clone(data),l=clone(a),r=clone(a);l.tasks[0].status='doing';r.tasks[0].notes='remote';const m=mergeCloud(a,l,r);return m.merged.tasks[0].status==='doing'&&m.merged.tasks[0].notes==='remote'}""")
  assert p.evaluate("""()=>{const a=clone(data),l=clone(a),r=clone(a);l.tasks[0].notes='one';r.tasks[0].notes='two';return mergeCloud(a,l,r).clash.length===1}""")
  assert p.evaluate("""()=>{const a=clone(data);a.tasks[0].progress='x'.repeat(10001);try{normalize(a);return false}catch{return true}}""")
  p.locator('#nav [data-view=settings]').click();p.locator('[data-gh-connect]').click()
  assert p.locator('#ghRepo').get_attribute('readonly') is not None
  p.locator('#ghCancel').click();private_repo=False
  p.locator('[data-sync-now]').click();p.wait_for_function("()=>document.querySelector('#syncState').textContent==='仓库不安全'")
  old=len(writes);assert old==2 # no writes if repository is public
  p.locator('[data-gh-connect]').click();p.locator('#ghDisconnect').click()
  assert p.evaluate("localStorage.getItem('TEST_ONLY_FAKE_TOKEN')") is None
  p.reload();p.wait_for_function("()=>document.querySelector('#syncState').textContent==='未连接'")
  assert not errors,errors
  print('PASS: offline, task edit/complete, fresh config, mock private sync/import, remembered credential, public repository rejection, merge and limits')
  b.close()
  b=pw.chromium.launch(**settings)
  c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
  c.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
  p=c.new_page();p.goto((ROOT/'index.html').as_uri());assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  p.screenshot(path=str(ROOT/'docs/demo-mobile.png'));b.close()
  print('PASS: 390px responsive web layout (not native Android APK)')
if __name__=='__main__':main()
