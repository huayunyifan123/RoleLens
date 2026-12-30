"""Record only in CI against a fresh, synthetic Compose volume."""
from pathlib import Path
import json
import os
import subprocess
from playwright.sync_api import sync_playwright, expect
from imageio_ffmpeg import get_ffmpeg_exe

assert os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('COMPOSE_PROJECT_NAME')=='ci-isolation'
note=Path('knowledge.py').exists()
title='NoteTrace' if note else 'RoleLens'
url='http://127.0.0.1:'+('8765' if note else '8787')
secret=json.loads(subprocess.check_output(['docker','compose','exec','-T','app','cat','/data/accounts.json']))['alice']
sample=('图书馆闭馆前半小时停止借书，自助还书机全天开放。\n研讨室预约成功后十五分钟内签到。' if note else
        '项目通过幂等键识别重复订单，重试时直接返回首次处理结果。\n订单服务将处理状态写入数据库。')
question='图书馆闭馆后如何还书？' if note else '项目如何处理重复订单？'
with sync_playwright() as api:
    browser=api.chromium.launch()
    size={'width':1360,'height':850}
    ctx=browser.new_context(http_credentials={'username':'alice','password':secret},
        viewport=size,record_video_dir='footage',record_video_size=size,locale='zh-CN')
    page=ctx.new_page()
    video=page.video
    page.on('dialog',lambda dialog:dialog.accept())
    def caption(number,text,ms=2000):
        page.evaluate("""([title,number,text])=>{
            let banner=document.getElementById('demo-caption');
            if(!banner){
                banner=document.createElement('div');banner.id='demo-caption';
                banner.style.cssText='position:fixed;left:50%;transform:translateX(-50%);bottom:18px;z-index:999999;background:#122e35;color:white;box-shadow:0 6px 22px #0003;padding:12px 26px;border-radius:12px;pointer-events:none;font:500 21px/1.6 system-ui;white-space:nowrap';
                document.body.append(banner)
            }
            const tag=document.createElement('strong');tag.style.cssText='color:#9aead0;margin-right:20px';
            tag.textContent=title+'   /   '+number;
            banner.replaceChildren(tag,text);
        }""",[title,number,text])
        page.wait_for_timeout(ms)
    page.goto(url)
    doc=dict(name='借阅指南.txt' if note else '订单服务.txt',mimeType='text/plain',buffer=sample.encode())
    if note:
        expect(page.locator('#add')).to_be_enabled()
        caption('01','从一份借阅指南开始')
        page.set_input_files('#file',doc)
        expect(page.locator('#docs')).to_contain_text('借阅指南')
        caption('02','导入文本，保留每一段的出处')
        page.locator('#q').press_sequentially('自助还书机',delay=160)
        page.press('#q','Enter')
        page.locator('#chat details summary').first.click()
        caption('03','展开引用，核对原文和检索分数',3000)
    else:
        expect(page.locator('#start')).to_be_visible()
        caption('01','从岗位要求回到项目经历')
        page.click('#start')
        page.get_by_text('项目知识库 · NoteTrace',exact=True).click()
        page.fill('#kbquery','重复订单')
        page.set_input_files('#kbfile',doc)
        page.locator('#kbresults summary').first.click()
        expect(page.locator('#kbresults')).to_contain_text('幂等键')
        page.locator('#kbresults').scroll_into_view_if_needed()
        caption('02','检索项目原文，找到幂等处理的依据',3000)
        with page.expect_response(lambda r:r.url.endswith('/api/project')) as saved:
            page.click('[data-act=teamsave]')
        assert saved.value.ok
        caption('03','保存到当前账号，准备模拟面试')
    page.goto(url+'/workspace')
    expect(page.locator('#send')).to_be_enabled()
    caption('04','向已保存的材料提问')
    page.locator('#q').press_sequentially(question,delay=140)
    page.wait_for_timeout(650)
    page.click('#send')
    caption('05','先检索，再生成草稿并核验引用',1200)
    expect(page.locator('#status')).to_have_text('完成',timeout=245000)
    expect(page.locator('#sources')).to_contain_text('还书' if note else '重复订单')
    assert page.locator('#answer').inner_text().strip()
    caption('06','对照下方证据，检查回答中的事实',4700)
    ctx.close()
    path=video.path()
    browser.close()
ffmpeg=get_ffmpeg_exe()
subprocess.run([ffmpeg,'-loglevel','error','-y','-i',str(path),'-an','-c:v','libx264','-crf','18',
                '-pix_fmt','yuv420p','-movflags','+faststart','demo.mp4'],check=True)
assert Path('demo.mp4').stat().st_size>20000
subprocess.run([ffmpeg,'-v','error','-xerror','-i','demo.mp4','-f','null','-'],check=True)
