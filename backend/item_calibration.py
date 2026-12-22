"""Conservative item-level observation calibration from other learners.

No response from the current learner contributes to their own item parameters.
Demo and registered-learner cohorts are never pooled. Sparse items use the
existing concept-level BKT priors without falsely claiming item calibration.
"""
from collections import defaultdict
from engines.stark_engine import BKTParams, StarkEngine

def estimate_from_evidence(params, difficulty, observations, min_per_group=6):
    obs=list(observations)
    low=[y for p,y in obs if p<=.35]
    high=[y for p,y in obs if p>=.75]
    effective=StarkEngine.difficulty_params(params,difficulty)
    calibrated=len(low)>=min_per_group and len(high)>=min_per_group
    if not calibrated:
        return {"item_base_p_g":params.p_g,"item_base_p_s":params.p_s,
            "item_calibrated":False,"calibration_evidence":len(low)+len(high)}
    # Beta-prior shrinkage; at the threshold priors still weigh more than
    # observations. Mastery categories are model estimates, not expert labels.
    strength=12
    guess=(strength*effective.p_g+sum(low))/(strength+len(low))
    slip=(strength*effective.p_s+sum(1-y for y in high))/(strength+len(high))
    guess=max(.05,min(.45,guess)); slip=max(.04,min(.45,slip))
    # Convert effective probabilities back to base parameters because all
    # existing engine paths apply the same difficulty adjustment themselves.
    shift=(difficulty-2.0)*.03
    return {"item_base_p_g":guess+shift,"item_base_p_s":slip-shift,
            "item_calibrated":True,"calibration_evidence":len(low)+len(high)}

def annotate_items(conn, questions, learner_id):
    cohort=conn.execute("SELECT is_demo FROM users WHERE id=?",(learner_id,)).fetchone()
    if not cohort:
        return questions
    observations=defaultdict(list)
    # First response for each other learner/item only; repeated practice
    # cannot dominate estimates. Never expose raw cohort student identities.
    for row in conn.execute("""SELECT r.question_id,r.mastery_before,r.is_correct
        FROM responses r JOIN users u ON u.id=r.user_id
        JOIN (SELECT MIN(r2.id) first_id FROM responses r2 JOIN users u2 ON r2.user_id=u2.id
              WHERE u2.is_demo=? AND u2.id<>? AND u2.role='student'
              GROUP BY r2.user_id,r2.question_id) first ON r.id=first.first_id""",(cohort[0],learner_id)):
        observations[row["question_id"]].append((float(row["mastery_before"]),int(row["is_correct"])))
    concepts={r["id"]:r for r in conn.execute("SELECT * FROM concepts")}
    for q in questions:
        c=concepts[q["concept_id"]]
        q.update(estimate_from_evidence(BKTParams(c["bkt_p_l0"],c["bkt_p_t"],c["bkt_p_g"],c["bkt_p_s"]),
                                       q["difficulty_value"],observations[q["id"]]))
    return questions
