"""Run against a live local server and a real, locally installed Ollama model."""
import json
from agents import MATERIAL_REQUEST, repeated_action
from http.client import HTTPConnection


def request(data):
    conn=HTTPConnection("127.0.0.1",8787,timeout=125)
    try:
        conn.request("POST","/api/agent",json.dumps(data),{
            "Content-Type":"application/json","Origin":"http://127.0.0.1:8787"})
        response=conn.getresponse()
        body=json.load(response)
        assert response.status==200,body
        assert body["output"] and body["trace"][-1]=="输出检查",body
        return body
    finally:
        conn.close()


if __name__=="__main__":
    args=dict(skill="Python", job="用 Python 编写单元测试",evidence="用 Python 编写文件上传接口的单元测试。",
              hint="边界条件与复现步骤")
    q=request(dict(args,mode="question"))
    assert q["trace"][0]=="模型规划" and q["trace"][1] in ("guide","evidence")
    assert q["output"].endswith(("？", "?")) and not MATERIAL_REQUEST.search(q["output"]), q
    f=request(dict(args,mode="feedback",question=q["output"],answer="我测试了上传空文件的情况。"))
    assert f["trace"][0]=="模型规划" and f["trace"][1] in ("outline","guide","evidence")
    assert "原句核对" in f["trace"] and "「我测试了上传空文件的情况。」" in f["output"]
    assert "文件夹" not in f["output"]
    reply = "我断言接口返回状态码 400。"
    second = request(dict(args, mode="feedback", question=f["follow"],
                          answer=reply, used_focus=[f["focus"]]))
    assert "原句核对" in second["trace"] and "「"+reply+"」" in second["output"], second
    assert "空文件" not in second["output"] and second["focus"] != f["focus"], second
    assert second["follow"] != f["follow"] and second["model"] == f["model"], second
    f["next_turn"] = second
    w=request(dict(args,mode="rewrite"))
    assert w["trace"][1]=="evidence"
    assert "Python" in w["output"] and "测试" in w["output"] and not repeated_action(w["output"])
    assert "上传" in q["output"] or "测试" in q["output"] or "Python" in q["output"]
    assert "？" in f["output"] or "?" in f["output"]
    project = request(dict(mode="question", skill="BM25", job="用 BM25 实现检索",
                           sources=["BM25 检索使用词频与文档长度对候选段落进行评分。"]))
    assert project["source"] == 1 and project["model"] == q["model"]
    q["project"] = project
    for task in (q, f, w):
        print(json.dumps(task, ensure_ascii=False), flush=True)
