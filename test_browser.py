"""Independent end-to-end checks. Requires Playwright and a running RoleLens."""
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8787"
with sync_playwright() as api:
    browser = api.chromium.launch()
    for width in (1280,390):
        page = browser.new_page(viewport={"width":width,"height":900})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.set_default_timeout(6000)
        def click(selector):
            page.locator(selector).click()
        def fit():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),width
        page.goto(BASE)
        assert page.locator(".ring").inner_text()=="64%"
        fit()
        page.screenshot(path=f"screen-{width}.png",full_page=True)
        click('[data-filter="0"]')
        assert page.locator(".item").count()==1
        assert "LangGraph" in page.locator("#detail").inner_text()
        click('[data-filter="2"]')
        click('[data-act="polish"]')
        page.fill("#draft","使用 Python 与 FastAPI 搭建上传服务，命中率 99%。")
        assert "99%" in page.inner_text("#risk")
        page.fill("#draft","使用 Python 编写上传接口。")
        click('[data-act="adopt"]')
        click("#save")
        with page.expect_download() as down:
            click("#plain")
        assert "编写上传接口" in Path(down.value.path()).read_text(encoding="utf-8-sig")
        click("#exports .close")
        click('#start')
        fit()
        page.fill("#answer","用户反馈太慢，我分段测试了接口，但仍有风险。")
        click('[data-act="review"]')
        assert page.locator(".feedback .badge").count()==4
        page.fill("#answer","用户反馈太慢，测试后仍有风险。")
        assert not page.locator(".steps .on").count()
        assert "0 / 5" in page.locator(".work aside .between").inner_text()
        click('[data-act="review"]')
        page.fill("#supplement","复现后分段记录耗时，再对比修改前后。")
        click('[data-act="record"]')
        assert "补充回答 1" in page.inner_text(".follow")
        assert "已补充 1 / 5" in page.inner_text(".feedback")
        assert "追问最新补充" in page.inner_text('[data-act="feedback"]')
        page.fill("#supplement","我编写了计时脚本。")
        click('[data-act="record"]')
        assert "比初答多提到行动" in page.inner_text(".feedback")
        assert "补充回答 2" in page.inner_text(".follow")
        fit()
        click('[data-act="next"]')
        click('[data-act="finish"]')
        assert "1 / 5" in page.locator(".work section h2").inner_text()
        click('#save')
        with page.expect_download() as report:
            click('#report')
        content=Path(report.value.path()).read_text(encoding="utf-8-sig")
        assert "用户反馈太慢" in content and "复现后分段记录耗时" in content
        assert "已补充 2 / 5" in content and "比初答多提到行动" in content
        assert content.index("复现后分段记录") < content.index("计时脚本")
        click('#exports .close')
        click('#edit')
        page.fill("#title","<b>Test</b>")
        page.fill("#jd","要求 Python 和 Java")
        page.set_input_files("#file",{"name":"input.txt","mimeType":"text/plain","buffer":"实现 Python <img src=x>".encode()})
        page.wait_for_function("document.getElementById('cv').value.includes('img src')")
        click('#submit')
        assert not page.locator("#role b, #detail img").count()
        assert "50%" in page.inner_text(".ring")
        assert not errors,errors
        print("PASS",width)
        page.close()
    # A deterministic browser contract test. Real inference runs separately in test_live.py.
    page = browser.new_page()
    page.set_default_timeout(6000)
    sent = []
    def fixture(route):
        body = route.request.post_data_json
        sent.append(body)
        focus, prompt = [("验证","如何检查？"),("局限","边界条件是什么？")][len(sent)-1]
        route.fulfill(json={"output":"你的原话「"+body["answer"]+"」"+prompt, "focus":focus,
                            "follow":prompt, "trace":["原句核对","输出检查"]})
    page.route("**/api/status",lambda route:route.fulfill(json={"ready":True,"model":"fixture"}))
    page.route("**/api/agent",fixture)
    page.goto(BASE)
    page.get_by_text("本机模型在线",exact=True).wait_for()
    click("#start")
    page.fill("#answer","我编写了上传接口。")
    click('[data-act="feedback"]')
    page.locator(".feedback pre").wait_for()
    assert sent[0]["used_focus"] == []
    page.fill("#supplement","我断言返回状态码 400。")
    click('[data-act="record"]')
    assert not page.locator(".feedback pre").count()
    click('[data-act="feedback"]')
    page.locator(".feedback pre").wait_for()
    assert sent[1]["answer"] == "我断言返回状态码 400。"
    assert sent[1]["question"] == "如何检查？" and sent[1]["used_focus"] == ["验证"]
    assert "上传接口" not in page.inner_text(".feedback pre")
    assert "返回状态码 400" in page.inner_text(".feedback pre")
    for i in range(4):
        page.fill("#supplement",f"补充说明 {i}")
        click('[data-act="record"]')
    assert "已补充 5 / 5" in page.inner_text(".feedback")
    assert not page.locator("#supplement, [data-act=feedback]").count()
    page.once("dialog",lambda dialog:dialog.accept())
    click(".follow details:first-of-type summary")
    click('[data-prune="0"]')
    assert "已补充 4 / 5" in page.inner_text(".feedback")
    assert "验证" in page.inner_text('label[for="supplement"]')
    assert "返回状态码 400" not in page.inner_text(".follow")
    page.close()
    print("PASS multi-turn feedback")
    # A separate build, opened from disk with the network disabled.
    page = browser.new_page()
    page.context.set_offline(True)
    page.goto(Path("RoleLens.html").resolve().as_uri())
    assert page.locator(".ring").inner_text()=="64%"
    page.click("#start")
    page.fill("#answer","同事的电脑上遇到容器无法启动的问题。")
    page.click('[data-act="review"]')
    assert "操作" in page.inner_text('label[for="supplement"]')
    page.fill("#supplement","我对比两台电脑的端口映射，并检查了容器日志。")
    page.click('[data-act="record"]')
    assert "比初答多提到行动、验证" in page.inner_text(".feedback")
    page.click('[data-act="question"]')
    assert "离线规则" in page.inner_text("#help")
    page.locator("#help .close").click()
    page.get_by_text("项目知识库 · NoteTrace",exact=True).click()
    page.get_by_text("试用 BM25 源码",exact=True).click()
    assert "NoteTrace/search.js" in page.inner_text("#kbresults")
    assert "RRF" in page.inner_text("#kbresults")
    for mode in ("vector","bm25","hybrid"):
        page.select_option("#ranking",mode)
        assert "NoteTrace/search.js" in page.inner_text("#kbresults")
    page.on("dialog",lambda d:d.accept())
    page.get_by_text("用首段练习",exact=True).click()
    assert "本题依据" in page.inner_text(".work")
    print("PASS offline HTML")
    browser.close()
