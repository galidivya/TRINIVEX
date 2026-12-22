"""Auditable, local evaluation on explicitly labelled demonstration logs.

No test response is used for selecting questions. This is an offline,
foundational diagnostic replay, not a clinical or educational effectiveness trial.
"""
import json
import random
from collections import defaultdict
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import accuracy_score, brier_score_loss
from database import get_db
from engines.stark_engine import StarkEngine, BKTParams, binary_entropy
from engines.strange_engine import StrangeEngine


def _metrics(y,p):
    a=np.asarray(y); b=np.asarray(p)
    return {"accuracy":round(float(accuracy_score(a,b>=.5)),4),
            "brier":round(float(brier_score_loss(a,b)),4)}


def _params(c):
    return BKTParams(c["bkt_p_l0"],c["bkt_p_t"],c["bkt_p_g"],c["bkt_p_s"])


def evaluate():
    conn=get_db()
    try:
        rows=[dict(r) for r in conn.execute("""SELECT r.user_id,r.question_id,r.concept_id,r.is_correct,
                r.mastery_before,q.difficulty,q.difficulty_value,
                (SELECT COUNT(*) FROM responses prev WHERE prev.user_id=r.user_id
                 AND prev.concept_id=r.concept_id AND prev.id<r.id) prior_attempts
            FROM responses r JOIN users u ON u.id=r.user_id JOIN questions q ON q.id=r.question_id
            WHERE u.is_demo=1 AND r.engine_trace_json NOT LIKE '%"difficulty_transition"%'
            ORDER BY r.id""")]
        concepts={r["id"]:dict(r) for r in conn.execute("SELECT * FROM concepts")}
    finally:
        conn.close()
    if len(rows)<25 or len({r["user_id"] for r in rows})<3:
        return {"available":False,"note":"Not enough eligible demonstration histories for grouped evaluation."}
    stark=StarkEngine(); strange=StrangeEngine(stark)
    groups=np.array([r["user_id"] for r in rows])
    y=np.array([r["is_correct"] for r in rows])
    x=np.array([[r["mastery_before"],r["difficulty_value"],r["prior_attempts"]] for r in rows])
    base=np.zeros(len(rows)); lr=np.zeros(len(rows))
    bkt=[stark.predict_correctness(r["mastery_before"],_params(concepts[r["concept_id"]]),r["difficulty_value"]) for r in rows]
    for train,test in LeaveOneGroupOut().split(x,y,groups):
        base[test]=y[train].mean()
        if len(set(y[train]))>1:
            lr[test]=LogisticRegression(max_iter=500).fit(x[train],y[train]).predict_proba(x[test])[:,1]
        else:
            lr[test]=base[test]
    model={"students":len(set(groups)), "responses":len(rows),
           "method":"Leave-one-student-out; training-fold prevalence baseline; BKT uses recorded prior history",
           "baseline":_metrics(y,base),"bkt":_metrics(y,bkt),"logistic_regression":_metrics(y,lr)}
    # Disjoint query/evaluation sets, one recorded response per item. Restrict
    # this experiment to easy diagnostic questions to isolate selection quality
    # from teaching or remediation. Same query budget for each policy.
    by_student=defaultdict(dict)
    for r in rows:
        by_student[r["user_id"]].setdefault(r["question_id"],r)
    partitions=[]
    budget=4
    for uid, entries in sorted(by_student.items()):
        easy=[q for q in entries.values() if q["difficulty"]=="easy"]
        other=[q for q in entries.values() if q["difficulty"]!="easy"]
        if len(easy)<budget+1: continue
        rng=random.Random(2026+uid); rng.shuffle(easy)
        heldout=easy[:max(1,len(easy)//3)]+other
        pool=easy[max(1,len(easy)//3):]
        if len(pool)>=budget and heldout:
            partitions.append((uid,pool,heldout))
    def run(policy,seed):
        ys=[];ps=[];reduction=[]
        rng=random.Random(seed)
        for _,pool,heldout in partitions:
            state={cid:{"mastery_prob":c["bkt_p_l0"],"attempts_count":0,
                        "current_difficulty":"easy","remediation_active":False} for cid,c in concepts.items()}
            initial=sum(binary_entropy(s["mastery_prob"]) for s in state.values())
            candidates=[dict(q,id=q["question_id"]) for q in pool]
            for _ in range(budget):
                ranked=strange.rank_questions(candidates,state,concepts,set(),set(),{},top_k=0)
                if not ranked: raise RuntimeError("Insufficient matched eligible items")
                picked=ranked[0] if policy=="strange" else rng.choice(ranked)
                q=next(q for q in candidates if q["id"]==picked.question_id)
                cid=q["concept_id"]; m=state[cid]
                adj=stark.update_mastery(cid,concepts[cid]["name"],m["mastery_prob"],m["attempts_count"],
                                          bool(q["is_correct"]),q["difficulty_value"],_params(concepts[cid]))
                m.update(mastery_prob=adj.mastery_after,attempts_count=m["attempts_count"]+1)
                candidates.remove(q)
            reduction.append(initial-sum(binary_entropy(s["mastery_prob"]) for s in state.values()))
            for q in heldout:
                ys.append(q["is_correct"])
                ps.append(stark.predict_correctness(state[q["concept_id"]]["mastery_prob"],
                                                     _params(concepts[q["concept_id"]]),q["difficulty_value"]))
        if not ys: return None
        return {**_metrics(ys,ps),"mean_entropy_reduction_bits":round(float(np.mean(reduction)),4),"heldout_responses":len(ys)}
    replay=None
    if partitions:
        selected=run("strange",2026)
        trials=[run("random",seed) for seed in range(20)]
        random_average={k:round(float(np.mean([t[k] for t in trials])),4) for k in ("accuracy","brier","mean_entropy_reduction_bits")}
        replay={"students":len(partitions),"budget":budget,"random_trials":len(trials),
                "strange":selected,"random":random_average,
                "method":"Fixed disjoint query/held-out items; same Easy tier and budget; replay of ranking only (not full learning/remediation). Random averaged across 20 seeds."}
    return {"available":True,"dataset":"Synthetic demonstration histories, not real-learner validation.",
            "prediction":model,"selection":replay,
            "limitation":"Recorded outcomes are observational/synthetic; not a real intervention trial or proof of learning gains. No superiority is assumed."}

if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
