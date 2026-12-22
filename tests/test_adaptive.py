"""Integration tests running against a disposable copy of the original database."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
TMP=tempfile.TemporaryDirectory()
DB=Path(TMP.name)/"test.db"
source_db=Path(os.environ.get("TRINIVEX_TEST_SOURCE_DB", ROOT/"backend"/"trinivex.db"))
if source_db.is_file():
    shutil.copy2(source_db,DB)
    with sqlite3.connect(DB) as c:
        BASE={t:c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("users","responses","student_mastery","assessments")}
else:
    if "TRINIVEX_TEST_SOURCE_DB" in os.environ:
        raise FileNotFoundError(source_db)
    BASE=None
os.environ["TRINIVEX_DB_PATH"]=str(DB)
sys.path.insert(0,str(ROOT/"backend"))
from app import app
if BASE is None:
    with sqlite3.connect(DB) as c:
        BASE={t:c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("users","responses","student_mastery","assessments")}
from database import init_db
from engines.stark_engine import StarkEngine
from engines.strange_engine import StrangeEngine

class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
        from uuid import uuid4
        self.email=f"test-{uuid4().hex}@example.test"
        self.password="Test@12345"
        reg=self.client.post("/api/auth/register",json={"name":"QA learner","email":self.email,"password":self.password,"role":"student"})
        self.assertEqual(reg.status_code,201,reg.json)
        self.uid=reg.json["user"]["id"]
        self.auth={"Authorization":"Bearer "+reg.json["token"]}
        self.concepts=self.get("/api/concepts")["concepts"]
        self.cid=self.concepts[0]["concept_id"]
        self.other=self.concepts[1]["concept_id"]
    def get(self,path):
        r=self.client.get(path,headers=self.auth);self.assertEqual(r.status_code,200,(path,r.json));return r.json
    def post(self,path,data,status=(200,201)):
        r=self.client.post(path,headers=self.auth,json=data);self.assertIn(r.status_code,status,(path,r.status_code,r.json));return r.json
    def states(self):
        return {c["concept_id"]:c for c in self.get("/api/concepts")["concepts"]}
    def start(self,cid=None,target=10):
        return self.post("/api/assessment/start",{"concept_id":cid,"target_questions":target})
    def answer(self,d,correct=True,status=(200,)):
        q=d["question"]
        with sqlite3.connect(DB) as c:
            canonical=c.execute("select correct_option from questions where id=?",(q["id"],)).fetchone()[0]
            raw=c.execute("select option_order_json from assessments where id=?",(d["assessment"]["id"],)).fetchone()[0]
            order=json.loads(raw) if raw else list("ABCD")
            answer="ABCD"[order.index(canonical)]
        opt=answer if correct else next(x for x in "ABCD" if x!=answer)
        return self.post("/api/assessment/answer",{"assessment_id":d["assessment"]["id"],"question_id":q["id"],"delivery_token":d["assessment"]["delivery_token"],"selected_option":opt,"response_time_sec":5},status)
    def advance(self,d,correct=True):
        r=self.answer(d,correct)
        return {"assessment":r["assessment"],"question":r["next_question"],"remediation_material":r["remediation_material"],"result":r}
    def review(self,d):
        return self.post(f'/api/assessment/{d["assessment"]["id"]}/review',{"reviewed":True,"delivery_token":d["assessment"]["delivery_token"]})
    def switch(self,d,cid):
        return self.post(f'/api/assessment/{d["assessment"]["id"]}/switch-concept',{"concept_id":cid})
    def test_new_student_unassessed_everywhere(self):
        self.assertEqual(len(self.concepts),20)
        for c in self.concepts:
            self.assertIsNone(c["mastery_prob"]);self.assertIsNone(c["demonstrated_mastery_pct"])
            self.assertEqual(c["learning_state"],"not_assessed");self.assertEqual(c["current_difficulty"],"easy")
            self.assertGreater(c["bkt_prior"],0)
        d=self.get("/api/student/dashboard")
        self.assertIsNone(d["summary"]["overall_mastery_pct"])
        self.assertEqual(d["summary"]["state_counts"]["not_assessed"],20)
        self.assertEqual(d["progression"],[])
        self.assertTrue(all(s["mastery_pct"] is None for s in d["subject_performance"]))
        self.assertIsNone(self.get("/api/stark/overview")["profile"]["overall_mastery_pct"])
        self.assertTrue(all(q["difficulty"]=="easy" and q["current_mastery"] is None for q in self.get("/api/strange/overview")["ranked_candidates"]))
        self.assertEqual(self.get("/api/loki/overview")["fingerprint"]["active_unique"],0)
        self.assertTrue(all(s["mastery_pct"] is None for s in self.get("/api/analytics/overview")["subject_performance"]))
    def test_topic_continuity_and_gradual_progression_auto(self):
        d=self.start()
        cid=d["question"]["concept_id"]
        for expected in ["easy","easy","medium","medium","hard"]:
            self.assertEqual(d["question"]["concept_id"],cid)
            self.assertEqual(d["question"]["difficulty"],expected)
            d=self.advance(d)
        c=self.states()[cid]
        self.assertEqual(c["learning_state"],"mastered")
        self.assertEqual(c["attempts_count"],5)
        self.assertNotEqual(d["question"]["concept_id"],cid)
        self.assertEqual(d["question"]["difficulty"],"easy")
        self.assertAlmostEqual(self.get("/api/student/dashboard")["summary"]["overall_mastery_pct"],c["demonstrated_mastery_pct"])
    def test_remediation_gate_wrong_repeat_and_recovery(self):
        d=self.start(self.cid)
        original=d
        d=self.advance(d,False)
        r=d["result"]
        self.assertTrue(r["engine_trace"]["loki"]["misconception_detected"])
        self.assertEqual(d["assessment"]["learning_state"],"remediation")
        self.assertEqual(d["question"]["concept_id"],self.cid)
        self.assertEqual(d["question"]["difficulty"],"easy")
        self.assertEqual(d["question"]["question_text"],"")
        self.assertTrue(d["remediation_material"]["question_explanation"])
        self.assertTrue(d["remediation_material"]["foundational_steps"])
        self.answer(d,status=(409,))
        self.answer(original,status=(409,))
        resumed=self.get("/api/assessment/active")
        self.assertEqual(resumed["question"]["id"],d["question"]["id"])
        self.assertTrue(resumed["assessment"]["review_required"])
        d=self.review(resumed)
        self.assertTrue(d["question"]["options"])
        d=self.advance(d)
        self.assertEqual(d["assessment"]["remediation_progress"],1)
        self.assertIsNone(d["remediation_material"])
        d=self.advance(d,False)
        self.assertEqual(d["assessment"]["remediation_progress"],0)
        self.assertTrue(d["assessment"]["review_required"])
        d=self.review(d)
        d=self.advance(d)
        d=self.advance(d)
        self.assertFalse(d["assessment"]["in_remediation"])
        self.assertEqual(d["question"]["difficulty"],"medium")
        self.assertEqual(self.states()[self.cid]["consecutive_correct"],0)
        # Recovery must not erase unrelated diagnoses. The dedicated transfer
        # test below verifies targeted resolution with novel evidence.
        self.assertFalse(self.states()[self.cid]["remediation_active"])
    def test_switch_preserves_streak_and_mastered_state(self):
        d=self.start(self.cid)
        d=self.advance(d)
        a=self.states()[self.cid]
        d=self.switch(d,self.other)
        self.assertEqual(d["question"]["difficulty"],"easy")
        self.assertEqual(self.states()[self.cid],a)
        d=self.advance(d,False)
        b=self.states()[self.other]
        d=self.switch(d,self.cid)
        self.assertEqual(d["assessment"]["concept_sequence_count"],1)
        d=self.advance(d)
        self.assertEqual(d["question"]["difficulty"],"medium")
        d=self.advance(d);d=self.advance(d);d=self.advance(d)
        a=self.states()[self.cid];self.assertEqual(a["learning_state"],"mastered")
        d=self.switch(d,self.other);self.assertEqual(self.states()[self.other],b)
        self.assertTrue(d["assessment"]["review_required"])
        d=self.review(d);d=self.advance(d,False)
        self.assertEqual(self.states()[self.cid],a)
    def test_logout_restart_and_resume(self):
        d=self.start(self.cid);d=self.advance(d,False)
        aid=d["assessment"]["id"]
        before=self.states()
        self.post("/api/auth/logout",{})
        login=self.client.post("/api/auth/login",json={"email":self.email,"password":self.password})
        self.assertEqual(login.status_code,200)
        self.auth={"Authorization":"Bearer "+login.json["token"]}
        # A separate Python process opens the same DB and performs startup migration.
        subprocess.run([sys.executable,"-c","from app import app; print('restarted')"],cwd=ROOT/"backend",env=os.environ.copy(),check=True,capture_output=True)
        self.assertEqual(self.states(),before)
        resumed=self.get("/api/assessment/active")
        self.assertEqual(resumed["assessment"]["id"],aid)
        self.assertEqual(resumed["question"]["id"],d["question"]["id"])
        self.assertTrue(resumed["assessment"]["review_required"])
        acknowledged=self.review(resumed)
        self.assertFalse(self.get("/api/assessment/active")["assessment"]["review_required"])
        self.advance(acknowledged)
        self.assertEqual(self.get("/api/assessment/active")["assessment"]["remediation_progress"],1)
    def test_invalid_delivery_and_permissions(self):
        d=self.start(self.cid)
        self.post("/api/assessment/answer",{"assessment_id":d["assessment"]["id"],"question_id":999999,"delivery_token":d["assessment"]["delivery_token"],"selected_option":"A"},(409,))
        self.post("/api/assessment/answer",{"assessment_id":d["assessment"]["id"],"question_id":d["question"]["id"],"selected_option":"A"},(409,))
        self.post(f'/api/assessment/{d["assessment"]["id"]}/switch-concept',{"concept_id":999999},(404,))
        self.assertEqual(self.states()[self.cid]["attempts_count"],0)
        teacher=self.client.post("/api/auth/demo",json={"role":"teacher"}).json["token"]
        self.assertEqual(self.client.post("/api/assessment/start",headers={"Authorization":"Bearer "+teacher},json={}).status_code,403)
        self.assertEqual(self.client.get("/api/teacher/overview",headers={"Authorization":"Bearer "+teacher}).status_code,200)
    def test_mandatory_review_at_session_goal_and_completion(self):
        d=self.start(self.cid,3)
        d=self.advance(d);d=self.advance(d);d=self.advance(d,False)
        self.assertEqual(d["assessment"]["status"],"in_progress")
        self.assertTrue(d["assessment"]["review_required"])
        d=self.review(d)
        for _ in range(5):
            d=self.advance(d)
            if d["assessment"]["status"]=="completed": break
        self.assertEqual(d["assessment"]["status"],"completed")
        report=self.get(f'/api/assessment/{d["assessment"]["id"]}/summary')
        self.assertEqual(len(report["responses"]),d["assessment"]["answered_count"])
        self.assertIsNone(self.get("/api/assessment/active")["assessment"])
    def test_migration_preserves_original_rows_and_is_idempotent(self):
        with sqlite3.connect(DB) as c:
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
            for name,count in BASE.items():
                self.assertGreaterEqual(c.execute(f"select count(*) from {name}").fetchone()[0],count)
            old=c.execute("select * from student_mastery order by user_id,concept_id").fetchall()
        init_db();init_db()
        with sqlite3.connect(DB) as c:
            self.assertEqual(c.execute("select * from student_mastery order by user_id,concept_id").fetchall(),old)
    def test_subject_catalog_assessed_only_and_scope_validation(self):
        catalog=self.get("/api/concepts")
        progress=catalog["subject_progress"]
        self.assertEqual(len(progress),5)
        self.assertTrue(all(p["mastery_pct"] is None and p["assessed_count"]==0 and p["resume_concept_id"] is None for p in progress))
        first=self.concepts[0]
        other=next(c for c in self.concepts if c["subject_id"]!=first["subject_id"])
        self.post("/api/assessment/start",{"subject_id":first["subject_id"],"concept_id":other["concept_id"]},(404,))
        d=self.post("/api/assessment/start",{"subject_id":first["subject_id"],"concept_id":first["concept_id"]})
        self.assertEqual(d["assessment"]["subject_id"],first["subject_id"])
        self.assertEqual(d["question"]["concept_id"],first["concept_id"])
        self.assertEqual(d["question"]["difficulty"],"easy")
        d=self.advance(d)
        progress={p["subject_id"]:p for p in self.get("/api/concepts")["subject_progress"]}
        self.assertEqual(progress[first["subject_id"]]["assessed_count"],1)
        self.assertEqual(progress[first["subject_id"]]["attempts"],1)
        self.assertEqual(progress[first["subject_id"]]["mastery_pct"],self.states()[first["concept_id"]]["demonstrated_mastery_pct"])
        self.assertIsNone(progress[other["subject_id"]]["mastery_pct"])

    def test_subject_switch_restores_pending_remediation_and_topic_states(self):
        a=self.concepts[0]
        b=next(c for c in self.concepts if c["subject_id"]!=a["subject_id"])
        d=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":a["concept_id"],"target_questions":15})
        d=self.advance(d);d=self.advance(d)
        self.assertEqual(d["question"]["difficulty"],"medium")
        d=self.advance(d,False)
        gated=d
        a_state=self.states()[a["concept_id"]]
        self.assertTrue(gated["assessment"]["review_required"])
        d=self.post("/api/assessment/start",{"subject_id":b["subject_id"],"concept_id":None})
        self.assertEqual(d["question"]["subject_id"],b["subject_id"])
        self.assertEqual(d["question"]["difficulty"],"easy")
        self.answer(gated,status=(409,))
        d=self.advance(d)
        b_state=self.states()[d["question"]["concept_id"]]
        paused_b=d
        d=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":None})
        self.assertEqual(d["question"]["id"],gated["question"]["id"])
        self.assertNotEqual(d["assessment"]["delivery_token"],gated["assessment"]["delivery_token"])
        self.assertTrue(d["assessment"]["review_required"])
        self.assertEqual(self.states()[a["concept_id"]],a_state)
        self.assertEqual(self.states()[paused_b["question"]["concept_id"]],b_state)
        d=self.review(d);d=self.advance(d)
        self.assertEqual(d["assessment"]["remediation_progress"],1)
        reviewed=d
        self.post("/api/assessment/start",{"subject_id":b["subject_id"],"concept_id":None})
        self.post("/api/auth/logout",{})
        login=self.client.post("/api/auth/login",json={"email":self.email,"password":self.password})
        self.auth={"Authorization":"Bearer "+login.json["token"]}
        subprocess.run([sys.executable,"-c","from app import app"],cwd=ROOT/"backend",env=os.environ.copy(),check=True,capture_output=True)
        self.assertEqual(self.get("/api/assessment/active")["question"]["id"],paused_b["question"]["id"])
        d=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":a["concept_id"]})
        self.assertEqual(d["question"]["id"],reviewed["question"]["id"])
        self.assertFalse(d["assessment"]["review_required"])
        self.assertEqual(d["assessment"]["remediation_progress"],1)
        d=self.advance(d)
        self.assertEqual(d["question"]["difficulty"],"medium")
        self.assertEqual(self.states()[paused_b["question"]["concept_id"]],b_state)

    def test_subject_auto_scope_after_mastery_and_switch(self):
        a=self.concepts[0]
        b=next(c for c in self.concepts if c["subject_id"]!=a["subject_id"])
        d=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":a["concept_id"],"target_questions":15})
        d=self.advance(d)
        a_pending=d
        d=self.post("/api/assessment/start",{"subject_id":b["subject_id"],"concept_id":None})
        cid=d["question"]["concept_id"]
        for expected in ["easy","easy","medium","medium","hard"]:
            self.assertEqual(d["question"]["subject_id"],b["subject_id"])
            self.assertEqual(d["question"]["concept_id"],cid)
            self.assertEqual(d["question"]["difficulty"],expected)
            d=self.advance(d)
        mastered=self.states()[cid]
        self.assertEqual(mastered["learning_state"],"mastered")
        self.assertEqual(d["question"]["subject_id"],b["subject_id"])
        self.assertNotEqual(d["question"]["concept_id"],cid)
        paused_b=d
        d=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":None})
        self.assertEqual(d["question"]["id"],a_pending["question"]["id"])
        d=self.advance(d)
        self.assertEqual(d["question"]["difficulty"],"medium")
        self.assertEqual(self.states()[cid],mastered)
        self.assertEqual(self.post("/api/assessment/start",{"subject_id":b["subject_id"],"concept_id":None})["question"]["id"],paused_b["question"]["id"])

    def test_paused_topic_outlives_session_completion(self):
        a=self.concepts[0]
        b=next(c for c in self.concepts if c["subject_id"]!=a["subject_id"])
        first=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":a["concept_id"],"target_questions":3})
        first=self.advance(first,False)
        d=self.post("/api/assessment/start",{"subject_id":b["subject_id"],"concept_id":b["concept_id"]})
        for _ in range(6):
            d=self.advance(d)
            if d["assessment"]["status"]=="completed": break
        self.assertEqual(d["assessment"]["status"],"completed")
        self.assertEqual(self.get(f'/api/assessment/{d["assessment"]["id"]}/summary')["assessment"]["subject_name"],"Multiple Subjects")
        resumed=self.post("/api/assessment/start",{"subject_id":a["subject_id"],"concept_id":None})
        self.assertNotEqual(resumed["assessment"]["id"],first["assessment"]["id"])
        self.assertEqual(resumed["question"]["id"],first["question"]["id"])
        self.assertTrue(resumed["assessment"]["review_required"])

    def test_shuffled_delivery_private_stable_and_loki_mapping(self):
        from unittest.mock import patch
        # Force a known permutation to prove semantics, not luck.
        with patch("app._new_order",return_value=list("BDAC")):
            d=self.start(self.cid)
        qid=d["question"]["id"]
        with sqlite3.connect(DB) as c:
            raw,correct,dmap=c.execute("select options_json,correct_option,distractor_misconceptions_json from questions where id=?",(qid,)).fetchone()
        canonical=json.loads(raw); mapping=json.loads(dmap)
        self.assertEqual(d["question"]["options"],dict(zip("ABCD",[canonical[k] for k in "BDAC"])))
        self.assertEqual(d["question"]["options"],self.get("/api/assessment/active")["question"]["options"])
        self.assertNotIn("option_order_json",json.dumps(self.get("/api/student/dashboard")))
        self.assertNotIn("option_order_json",json.dumps(self.get(f'/api/assessment/{d["assessment"]["id"]}/summary')))
        self.switch(d,self.other)
        d2=self.switch(d,self.cid)
        self.assertEqual(d2["question"]["options"],d["question"]["options"])
        self.assertNotEqual(d2["assessment"]["delivery_token"],d["assessment"]["delivery_token"])
        wrong=next(k for k in mapping if k!=correct)
        display="ABCD"["BDAC".index(wrong)]
        res=self.post("/api/assessment/answer",{"assessment_id":d2["assessment"]["id"],"question_id":qid,"delivery_token":d2["assessment"]["delivery_token"],"selected_option":display},(200,))
        self.assertFalse(res["evaluation"]["is_correct"])
        self.assertEqual(res["engine_trace"]["loki"]["misconception_code"],mapping[wrong])
        self.assertEqual(res["evaluation"]["correct_option"],"ABCD"["BDAC".index(correct)])
        with sqlite3.connect(DB) as c:
            r=c.execute("select selected_option,displayed_selected_option from responses where user_id=? order by id desc limit 1",(self.uid,)).fetchone()
            self.assertEqual(r,(wrong,display))
        # Check the actual generator does not favor any display position.
        from app import _new_order
        from collections import Counter
        counts=Counter(_new_order().index("B") for _ in range(800))
        self.assertTrue(all(120<counts[i]<280 for i in range(4)),counts)

    def test_privacy_teacher_roster_and_registration(self):
        teacher=self.client.post("/api/auth/demo",json={"role":"teacher"})
        h={"Authorization":"Bearer "+teacher.json["token"]}
        overview=self.client.get("/api/teacher/overview",headers=h).json
        self.assertNotIn(self.uid,[r["id"] for r in overview["students"]])
        self.assertNotIn(self.email,json.dumps(overview))
        before=self.client.get("/api/analytics/overview",headers=h).json["correct_vs_incorrect"]
        self.answer(self.start(self.cid))
        after=self.client.get("/api/analytics/overview",headers=h).json["correct_vs_incorrect"]
        self.assertEqual(before,after)
        for path in ("student/dashboard","stark/overview","loki/overview","strange/overview"):
            r=self.client.get(f"/api/{path}?student_id={self.uid}",headers=h)
            self.assertEqual(r.status_code,403,(path,r.json))
        r=self.client.post("/api/auth/register",json={"name":"Unauthorized","email":"teacher-test@example.test","password":"Test1234","role":"teacher"})
        self.assertEqual(r.status_code,403)
        r=self.client.post("/api/auth/register",json={"name":"Unauthorized","email":"fake@trinivex.ai","password":"Test1234","role":"student"})
        self.assertEqual(r.status_code,400)

    def test_distinct_transfer_evidence_only_resolves_target(self):
        with sqlite3.connect(DB) as c:
            cid=c.execute("select id from concepts where code='MATH_DERIV'").fetchone()[0]
            self.assertGreaterEqual(c.execute("select count(*) from questions where concept_id=? and difficulty='easy'",(cid,)).fetchone()[0],3)
        d=self.start(cid)
        trigger=d["question"]["id"]
        d=self.advance(d,False)
        target=d["result"]["engine_trace"]["loki"]["misconception_id"]
        with sqlite3.connect(DB) as c:
            other=c.execute("select id from misconceptions where concept_id=? and id<>?",(cid,target)).fetchone()[0]
            c.execute("INSERT INTO detected_misconceptions(user_id,misconception_id,question_id,occurrences,resolved) VALUES(?,?,?,?,0)",(self.uid,other,trigger,1))
        d=self.review(d)
        first=d["question"]["id"]
        d=self.advance(d)
        second=d["question"]["id"]
        self.assertEqual(len({trigger,first,second}),3)
        d=self.advance(d)
        with sqlite3.connect(DB) as c:
            status=dict(c.execute("select misconception_id,resolved from detected_misconceptions where user_id=?",(self.uid,)).fetchall())
            other_detection=c.execute("select id from detected_misconceptions where user_id=? and misconception_id=?",(self.uid,other)).fetchone()[0]
        self.assertEqual(status[target],1)
        self.assertEqual(status[other],0)
        self.post(f"/api/loki/resolve/{other_detection}",{},(409,))
        resumed=self.post("/api/assessment/start",{"concept_id":cid,"detection_id":other_detection})
        self.assertTrue(resumed["assessment"]["review_required"])
        self.assertEqual(resumed["question"]["difficulty"],"easy")
        self.assertEqual(resumed["remediation_material"]["misconception_id"],other)

    def test_calibration_and_benchmark_transparency(self):
        from item_calibration import estimate_from_evidence
        from engines.stark_engine import BKTParams
        p=BKTParams()
        self.assertFalse(estimate_from_evidence(p,1,[(.2,1)]*5)["item_calibrated"])
        a=estimate_from_evidence(p,1,[(.2,0)]*8+[(.9,1)]*8)
        b=estimate_from_evidence(p,1,[(.2,1)]*8+[(.9,0)]*8)
        self.assertTrue(a["item_calibrated"] and b["item_calibrated"])
        self.assertNotEqual(a["item_base_p_g"],b["item_base_p_g"])
        report=self.get("/api/diagnostics/benchmark")
        self.assertTrue(report["available"])
        self.assertIn("Synthetic",report["dataset"])
        self.assertGreater(report["selection"]["strange"]["heldout_responses"],0)
        self.assertEqual(report["selection"]["budget"],4)
        self.assertIn("random",report["selection"])

    def test_engine_hard_filters_even_when_tier_exhausted(self):
        eng=StrangeEngine(StarkEngine())
        qs=[{"id":1,"concept_id":1,"subject_id":1,"difficulty":"easy"},{"id":2,"concept_id":1,"subject_id":1,"difficulty":"easy"},{"id":3,"concept_id":1,"subject_id":1,"difficulty":"hard"},{"id":4,"concept_id":2,"subject_id":1,"difficulty":"easy"}]
        f=eng.filter_eligible_questions(qs,{1,2},locked_concept_id=1,target_difficulty="easy",last_question_id=2)
        self.assertEqual([q["id"] for q in f["eligible"]],[1])
        f=eng.filter_eligible_questions(qs,{1,2},locked_concept_id=1,target_difficulty="hard",remediation_mode=True,last_question_id=2)
        self.assertEqual([q["id"] for q in f["eligible"]],[1])

if __name__=="__main__": unittest.main(verbosity=2)
