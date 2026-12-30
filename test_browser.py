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
        click('[data-act="next"]')
        click('[data-act="finish"]')
        assert "1 / 5" in page.locator(".work section h2").inner_text()
        click('#save')
        with page.expect_download() as report:
            click('#report')
        content=Path(report.value.path()).read_text(encoding="utf-8-sig")
        assert "用户反馈太慢" in content and "复现后分段记录耗时" in content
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
    # A separate build, opened from disk with the network disabled.
    page = browser.new_page()
    page.context.set_offline(True)
    page.goto(Path("RoleLens.html").resolve().as_uri())
    assert page.locator(".ring").inner_text()=="64%"
    page.click("#start")
    page.click('[data-act="question"]')
    assert "离线规则" in page.inner_text("#help")
    print("PASS offline HTML")
    browser.close()
