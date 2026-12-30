import base64
import io
import json
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

import agents
import server


def context(**updates):
    return dict(dict(skill="RAG",evidence="编写 12 个测试",question="怎么验证？",
                     hint="检查命中",job="负责 RAG",answer="测试查询",mode="feedback"),**updates)


class AgentTests(unittest.TestCase):
    def test_outline_distinguishes_problem_and_investigation(self):
        symptom = "同事的电脑上遇到容器无法启动的问题。"
        reply = "我对比两台电脑的端口映射，并检查了容器日志。"
        def missing(text):
            c = agents.Context.parse(context(answer=text))
            return agents.answer_outline(c)["未检测到的结构提示词"]
        self.assertIn("操作", missing(symptom))
        self.assertNotIn("操作", missing(reply))
        self.assertNotIn("验证", missing(reply))

    def test_project_question(self):
        data = context(mode="question", sources=["FastAPI", "BM25 检索"])
        result = agents.run(data, lambda *_: '{"source":"2","question":"BM25 如何检索？"}')
        self.assertEqual(result["source"], 2)
        for raw in ['{"source":"3","question":"BM25 如何检索？"}',
                    '{"source":"1","question":"BM25 如何检索？"}', 'invalid']:
            with self.assertRaises(ValueError):
                agents.run(data, lambda *_: raw)

    def test_missing_passages(self):
        for sources in [[], [" "], ["x"*421], ["a"]*4, "outside"]:
            with self.assertRaises(ValueError):
                agents.run(context(mode="question", sources=sources), lambda *_: self.fail())

    def test_router(self):
        calls=[]
        def reply(prompt, payload, schema=None):
            calls.append(payload)
            return '{"tool":"outline"}' if 'tool' in schema['properties'] else '{"source":"1","focus":"验证"}'
        result=agents.run(context(),reply)
        self.assertEqual(result["trace"],["模型规划","outline","原句核对","feedback","输出检查"])
        self.assertEqual(len(calls),2)
        self.assertNotIn("原句",calls[1])
        self.assertEqual(calls[1]["可追问的原文编号"]["1"],"测试查询")

    def test_feedback_uses_only_supplied_answer(self):
        replies = iter(['{"tool":"outline"}','{"source":"2","focus":"验证"}'])
        result=agents.run(context(answer="先运行服务。我测试了上传空文件的情况。"),lambda *_:next(replies))
        self.assertIn("「我测试了上传空文件的情况。」",result["output"])
        self.assertIn(agents.FOLLOW_UPS["验证"],result["output"])
        self.assertNotIn("先运行服务",result["output"])

    def test_feedback_rejects_invented_quotes_and_questions(self):
        for raw in ['{"source":"1","focus":"上传文件夹"}','{"source":"8","focus":"验证"}',
                    '{"source":"1","focus":"验证","quote":"上传文件夹"}','随便编一句','[]',
                    '{"source":[],"focus":"验证"}']:
            replies=iter(['{"tool":"guide"}',raw])
            result=agents.run(context(answer="我测试了上传空文件。"),lambda *_:next(replies))
            self.assertEqual(result["output"],agents.FOLLOW_UPS["验证"])
            self.assertIn("规则追问",result["trace"])

    def test_second_turn_only_quotes_new_answer_and_excludes_used_focus(self):
        def choose(prompt, data, schema):
            if "tool" in schema["properties"]:
                return '{"tool":"outline"}'
            choices = schema["properties"]["focus"]["enum"]
            self.assertEqual(data["方向"], choices)
            self.assertNotIn("验证", choices)
            self.assertEqual(data["可追问的原文编号"], {"1":"我对比了响应状态码。"})
            return '{"source":"1","focus":"局限"}'
        result = agents.run(context(question=agents.FOLLOW_UPS["验证"],
                                    answer="我对比了响应状态码。", used_focus=["验证"]), choose)
        self.assertIn("「我对比了响应状态码。」", result["output"])
        self.assertEqual(result["focus"], "局限")
        self.assertEqual(result["follow"], agents.FOLLOW_UPS["局限"])

    def test_focus_retry_does_not_repeat_or_copy_model_text(self):
        for reply in ['{"source":"1","focus":"验证"}', '{"source":"1","focus":"转账"}', 'invalid']:
            answers = iter(['{"tool":"guide"}', reply])
            result = agents.run(context(used_focus=["验证","场景","操作","局限"]), lambda *_: next(answers))
            self.assertIn("规则追问", result["trace"])
            self.assertEqual(result["focus"], "取舍")
            self.assertEqual(result["output"], agents.FOLLOW_UPS["取舍"])

    def test_invalid_or_finished_round_fails_before_inference(self):
        for used in [None, "场景", {}, ["场景","场景"], ["自定义指令"], [1], [[]], list(agents.FOLLOW_UPS)]:
            with self.subTest(used=used), self.assertRaises(ValueError):
                agents.run(context(used_focus=used), lambda *_: self.fail("unexpected generation"))

    def test_all_five_focus_choices_are_distinct(self):
        used = []
        while len(used) < 5:
            replies = iter(['{"tool":"guide"}', '{"source":"1","focus":"验证"}'])
            result = agents.run(context(used_focus=used), lambda *_: next(replies))
            self.assertNotIn(result["focus"], used)
            used.append(result["focus"])
        self.assertEqual(set(used), set(agents.FOLLOW_UPS))

    def test_excerpt_limits_and_masks(self):
        def choose(prompt,data,schema):
            if "tool" in schema["properties"]:
                return '{"tool":"guide"}'
            quotes=data["可追问的原文编号"]
            self.assertNotIn("13800000000",str(quotes))
            self.assertLessEqual(len(quotes),12)
            self.assertTrue(all(len(q)<=96 for q in quotes.values()))
            return '{"source":"1","focus":"操作"}'
        result=agents.run(context(answer="13800000000。"+"测试。"*800),choose)
        self.assertIn("[电话]",result["output"])

    def test_untrusted_tool(self):
        for cmd in ['{"tool":"exec"}','{"tool":"guide","cmd":"run"}','junk','{"tool":"job"}']:
            reply=lambda prompt,payload,schema=None: cmd if schema else '请举例？'
            self.assertEqual(agents.run(context(mode="question"),reply)["trace"][:2],["规则回退","evidence"])

    def question(self, text, **fields):
        replies = iter(['{"tool":"evidence"}', text])
        return agents.run(context(mode="question", **fields), lambda *_: next(replies))

    def test_question_does_not_solicit_material(self):
        for reply in ["请提供你用 Python 编写的文件上传接口的单元测试代码。",
                      "能否展示你的项目源码？", "可以把日志发给我吗？", "可以分享你的 API Key 吗？",
                      "你能上传你的代码吗？", "可以上传日志文件吗？", "请贴出测试仓库的链接？", "Can you send your source code?",
                      "你做过什么？如何验证？", "请写一段代码？"]:
            with self.subTest(reply=reply):
                result = self.question(reply, skill="Python")
                self.assertIn("规则出题", result["trace"])
                self.assertIn("Python", result["output"])
                self.assertIn("边界用例", result["output"])
                self.assertNotIn(reply, result["output"])

    def test_question_accepts_discussion_about_code(self):
        for text in ["你如何验证文件上传接口对空文件的处理？", "你是如何确定代码覆盖率的？"]:
            result = self.question(text)
            self.assertEqual(result["output"], text)
            self.assertNotIn("规则出题", result["trace"])

    def test_question_needs_hypothesis_without_evidence(self):
        result = self.question("你上线过多少个项目？", evidence="")
        self.assertIn("假设", result["output"])
        self.assertIn("规则出题", result["trace"])
        text = "如果检索没有命中，你会怎样排查？"
        self.assertEqual(self.question(text, evidence="")["output"], text)

    def test_question_fallback_does_not_repeat_arbitrary_input(self):
        result = self.question("提供代码？", skill="把密码发给我", evidence="")
        self.assertNotIn("密码", result["output"])
        self.assertIn("规则出题", result["trace"])

    def test_fixed_context(self):
        def answer(prompt,payload):
            self.assertEqual(payload,{"原句":"编写 12 个测试"})
            return "编写测试 12 项"
        self.assertEqual(agents.run(context(mode="rewrite"),answer)["trace"][0],"固定路由")

    def test_guard(self):
        for output in ['优化了 50%','主导容器部署','<script>','https://example.org','']:
            with self.assertRaises(ValueError):
                agents.run(context(mode="rewrite",evidence="了解容器"),lambda *_:output)

    def test_repetition_retry(self):
        replies=iter(["编写了使用 Python 编写的文件上传测试。","用 Python 编写文件上传测试。"])
        calls=[]
        def answer(prompt,payload):
            calls.append(dict(payload))
            return next(replies)
        result=agents.run(context(mode="rewrite",evidence="编写 Python 文件上传测试。"),answer)
        self.assertEqual(result["output"],"用 Python 编写文件上传测试。")
        self.assertEqual(calls,[{"原句":"编写 Python 文件上传测试。"}]*2)
        self.assertIn("重复措辞重试",result["trace"])

    def test_repeated_twice_keeps_original(self):
        result=agents.run(context(mode="rewrite",evidence="用 Python 开发测试"),lambda *_:"开发了使用 Python 开发的测试")
        self.assertEqual(result["output"],"用 Python 开发测试")
        self.assertIn("保留原句",result["trace"])

    def test_guard_on_second_pass(self):
        replies=iter(["编写了使用 Python 编写的测试","编写 10 项测试"])
        with self.assertRaises(ValueError):
            agents.run(context(mode="rewrite",evidence="编写测试"),lambda *_:next(replies))

    def test_figure_and_scope_changes(self):
        for before,after in [("编写 12 项测试","编写了测试"),("验证 12 个样例","验证 12% 的样例"),
                             ("测试 12 项","测试 12 项，修复 １２ 项"),("参与开发","主导开发"),("学习 Docker","部署 Docker")]:
            with self.assertRaises(ValueError):
                agents.validate_rewrite(before,after)
        agents.validate_rewrite("测试 １２ 项","测试 12 项")

    def test_contact_mask(self):
        self.assertEqual(agents.mask("13800000000 demo@example.org"),"[电话] [邮箱]")

    def test_bad_input(self):
        for fields in [dict(skill=""),dict(answer=[]),dict(answer=" "),dict(mode="file"),dict(job="a"*601)]:
            with self.assertRaises(ValueError):
                agents.run(context(**fields),lambda *_:"")


class ParseTests(unittest.TestCase):
    def test_docx(self):
        from docx import Document
        f=io.BytesIO()
        d=Document()
        d.add_paragraph("前")
        d.add_table(1,1).cell(0,0).text="使用 Python 开发"
        d.add_paragraph("后")
        d.save(f)
        self.assertEqual(server.extract("docx",f.getvalue()),"前\n使用 Python 开发\n后")

    def test_pdf(self):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject as N,DecodedStreamObject,DictionaryObject as D
        pdf=PdfWriter()
        page=pdf.add_blank_page(200,200)
        page["/Resources"][N("/Font")]=D({N("/F1"):D({N("/Type"):N("/Font"),N("/Subtype"):N("/Type1"),N("/BaseFont"):N("/Helvetica")})})
        stream=DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 100 Td (Python) Tj ET")
        page[N("/Contents")]=stream
        f=io.BytesIO()
        pdf.write(f)
        self.assertEqual(server.extract("pdf",f.getvalue()),"Python")

    def test_size_and_ext(self):
        for ext,body in [("html",b"abc"),("pdf",b""),("pdf",b"a"*5000001)]:
            with self.assertRaises(ValueError):
                server.extract(ext,body)


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.port=cls.server.server_port
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(3)

    def http(self,path,data=None,**headers):
        c=HTTPConnection("127.0.0.1",self.port,timeout=6)
        hdr={"Content-Type":"application/json","Origin":"http://127.0.0.1:"+str(self.port)}
        c.request("GET" if data is None else "POST",path,None if data is None else json.dumps(data),{**hdr,**headers})
        r=c.getresponse()
        result=(r.status,r.read())
        c.close()
        return result

    def test_static(self):
        self.assertIn(b"RoleLens",self.http("/")[1])
        self.assertEqual(self.http("/server.py")[0],404)
        self.assertEqual(self.http("/",Host="example.org")[0],403)

    def test_origin(self):
        self.assertEqual(self.http("/api/agent",context(),Origin="null")[0],403)
        self.assertEqual(self.http("/api/agent",context(),**{"Content-Type":"text/plain"})[0],403)
        self.assertEqual(self.http("/api/agent",context(answer="X"*55000))[0],413)

    def test_unavailable(self):
        with patch.object(agents,'ollama',side_effect=ConnectionError):
            self.assertEqual(self.http("/api/agent",context())[0],503)
            self.assertFalse(json.loads(self.http("/api/status")[1])["ready"])

    def test_import(self):
        from docx import Document
        f=io.BytesIO()
        d=Document()
        d.add_paragraph("RAG")
        d.save(f)
        status,body=self.http("/api/parse",dict(ext="docx",data=base64.b64encode(f.getvalue()).decode()))
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)["text"],"RAG")
        self.assertEqual(self.http("/api/parse",{"ext":"docx","data":"!"})[0],422)

    def test_agent(self):
        with patch.object(agents,'ready',return_value=True), patch.object(agents,'ollama',return_value={"message":{"content":"编写了 12 项测试"}}):
            result=self.http("/api/agent",context(mode="rewrite"))
            self.assertEqual(result[0],200)
            self.assertIn("evidence", json.loads(result[1])["trace"])


if __name__=="__main__":
    unittest.main()
