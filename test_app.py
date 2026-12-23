import unittest
import app


class Demo(unittest.TestCase):
    def setUp(self):
        self.db = app.database(":memory:")
        self.addCleanup(self.db.close)
        app.record(self.db,"staff",dict(name="Test Person",rate="800"))
        self.form = dict(month="2027-01",day="2027-01-02",person="1",start="08:00",end="17:30")

    def test_time(self):
        for end,n in [("12:00",240),("13:15",300),("16:30",480),("17:30",540)]:
            self.assertEqual(app.paid("08:00",end),n)
        self.assertEqual(app.paid("13:15","14:00"),30)
        with self.assertRaises(ValueError):
            app.paid("16:30","08:00")

    def test_pay(self):
        app.record(self.db,"attendance",self.form)
        for kind,value in [("Salary","400"),("Advance","200")]:
            app.record(self.db,"payments",dict(self.form,kind=kind,amount=value))
        self.assertEqual(app.report(self.db,"2027-01")[0][1:],[1,"8:00","1:00","900.00","200.00","400.00","300.00"])
        self.assertEqual(app.report(self.db,"2027-02")[0][-1],"0.00")

    def test_duplicate(self):
        app.record(self.db,"attendance",self.form)
        with self.assertRaises(app.sqlite3.IntegrityError):
            app.record(self.db,"attendance",self.form)
        self.assertEqual(app.report(self.db,"2027-01")[0][1],1)

    def test_views(self):
        for view in app.PAGES:
            self.assertIn("Test Person",app.page(self.db,True,"abc",view,"2027-01"))


class LocalServer(unittest.TestCase):
    def test_browser_flow(self):
        import http.client
        import threading
        import urllib.parse
        import re
        import queue

        ready = queue.Queue()

        def run():
            db = app.database(":memory:")
            with app.serve(db) as server:
                ready.put(server)
                server.serve_forever(poll_interval=0.05)
            db.close()

        thread = threading.Thread(target=run,daemon=True)
        thread.start()
        server = ready.get(timeout=5)
        self.addCleanup(thread.join,2)
        self.addCleanup(server.shutdown)
        conn = http.client.HTTPConnection(server.host,timeout=5)
        self.addCleanup(conn.close)
        headers = {"Origin":"http://"+server.host}

        def request(path,status=200,**fields):
            conn.request("POST" if fields else "GET",path,urllib.parse.urlencode(fields),headers)
            response = conn.getresponse()
            body = response.read().decode()
            self.assertEqual(response.status,status,body[:100])
            if response.getheader("Set-Cookie"):
                headers["Cookie"] = response.getheader("Set-Cookie").split(";")[0]
            return body

        def token():
            return re.search('name=token value="(.*?)"',request("/"))[1]

        request("/export",404)
        request("/login",403,token="invalid")
        secret = app.secrets.token_hex(12)
        request("/login",303,token=token(),password=secret,demo="on")
        self.assertIn("Alex Demo",request("/"))
        request("/staff",303,token=token(),name="Jo Demo",rate="800")
        data = dict(person="4",day="2027-01-12",month="2027-01")
        request("/attendance",303,token=token(),start="08:00",end="12:00",**data)
        request("/payments",303,token=token(),kind="Advance",amount="75",**data)
        self.assertIn("Jo Demo,1,4:00,0:00,400.00,75.00,0.00,325.00",request("/export?month=2027-01"))
        request("/logout",303,token=token())
        self.assertNotIn("Jo Demo",request("/staff"))
        request("/login",400,token=token(),password="wrong-password")
        request("/login",303,token=token(),password=secret)
        self.assertIn("Jo Demo",request("/staff"))
