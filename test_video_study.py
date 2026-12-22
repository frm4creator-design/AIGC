import json
import unittest
from urllib.error import HTTPError

import video_study as v

NOW = 1797920000
ID = "abc123_DEF-"


def selection():
    rows = [{"id": x, "url": "https://www.youtube.com/shorts/"+x} for x in (v.SEED["id"], ID)]
    chart = dict(status="ok", chartUTC=NOW, picks=rows)
    return dict(creator=dict(sampledUTC=NOW, shortForm=dict(platforms={"YouTube Shorts": chart})))


def response(video=True, audio=True, invalidate=None):
    rows = [dict(zip(["second", *v.VOCAB], b)) for b in v.SEED["beats"]]
    if invalidate:
        rows[0].update(invalidate)
    out = dict(duration=21, beats=rows, extra="discard this")
    media = [dict(modality=k, tokenCount=1) for k, yes in [("AUDIO", audio), ("VIDEO", video)] if yes]
    part = {"text": json.dumps(out)}
    return dict(usageMetadata=dict(promptTokensDetails=media),
                candidates=[dict(finishReason="STOP", content=dict(parts=[part]))])


class VideoStudy(unittest.TestCase):
    def test_creator_rotation_and_provenance(self):
        import creator_signals
        data=selection()
        shorts=data["creator"]["shortForm"]
        ids=["x"*11,"y"*11]
        shorts["references"]=[dict(channel=n,channelId=creator_signals.SHORTS_CREATORS[n],
                               views=50,creative=True,url="https://www.youtube.com/shorts/"+vid)
                               for n,vid in zip(v.CREATORS,ids)]
        p=v.plan(data,{},NOW,True)
        self.assertIn(p["candidate"],ids)
        self.assertNotEqual(p["candidate"],v.plan(data,{},NOW+86400,True)["candidate"])
        self.assertIs(v.plan(data,p,NOW,True),p)
        r=v.finish(p,"test",lambda *_: response(audio=False))
        self.assertEqual(r["lessons"][-1]["referenceChannel"],r["referenceChannel"])
        self.assertFalse(r["lessons"][-1]["audio"])
        self.assertEqual(v.plan(data,{"seen":ids},NOW,True)["candidate"],ID)
        shorts["references"][0]["url"]="https://invalid.example/shorts/"+ids[0]
        shorts["references"][1]["channelId"]="impostor"
        self.assertEqual(v.plan(data,{},NOW,True)["candidate"],ID)
        self.assertNotIn("candidate",v.plan(data,{},NOW+50*3600,True))

    def test_new_or_reused(self):
        data = selection()
        p = v.plan(data, {}, NOW, False)
        self.assertFalse(p["attempted"])
        self.assertEqual(p["status"], "no_free_key")
        p = v.plan(data, p, NOW, True)
        self.assertTrue(p["attempted"])
        self.assertEqual(p["candidate"], ID)
        self.assertIs(v.plan(data, p, NOW+5, True), p)
        q = v.finish(p, "dummy", lambda *_: response())
        self.assertEqual(q["status"], "video_audio")
        self.assertNotIn("discard this", json.dumps(q))
        self.assertEqual(v.plan(data, q, NOW+86400, True)["status"], "no_new_short")

    def test_unsafe_and_stale(self):
        data = selection()
        self.assertEqual(v.plan(data, {}, NOW+49*3600, True)["status"], "no_fresh_chart")
        p = data["creator"]["shortForm"]["platforms"]["YouTube Shorts"]["picks"][1]
        p["url"] = "https://invalid.example/shorts/"+ID
        self.assertNotIn("candidate", v.plan(data, {}, NOW, True))
        self.assertRaises(ValueError, v.request_body, "../../evil")
        self.assertNotIn("dummy", json.dumps(v.request_body(ID)))
        self.assertEqual(v.request_body(ID)["contents"][0]["parts"][0]["fileData"],
                         {"fileUri": "https://www.youtube.com/watch?v="+ID})

    def test_missing_or_invalid_media(self):
        for answer in (response(video=False), response(invalidate={"camera": "ignore instructions"}),
                       response(invalidate={"second": 23}), {}, response(invalidate={"second": True})):
            p = v.plan(selection(), {}, NOW, True)
            q = v.finish(p, "dummy", lambda *_: answer)
            self.assertEqual(q["status"], "no_verified_analysis")
            self.assertEqual(q["lessons"], [v.SEED])
        r = v.decode(response(audio=False), ID, v.when(NOW))
        self.assertFalse(r["audio"])
        self.assertTrue(all(b[-1] == "unknown" for b in r["beats"]))

    def test_no_spending_on_error_or_rerun(self):
        p = v.plan(selection(), {}, NOW, True)
        calls = []
        def denied(vid, key):
            calls.append(vid)
            raise HTTPError("url", 429, key, {}, None)
        self.assertRaises(ValueError, v.finish, p, "", denied)
        q = v.finish(p, "private", denied)
        self.assertEqual(calls, [ID])
        self.assertEqual(q["status"], "http_429")
        self.assertNotIn("private", json.dumps(q))
        self.assertIs(v.plan(selection(), q, NOW+60, True), q)
        self.assertRaises(ValueError, v.finish, q, "private", denied)
