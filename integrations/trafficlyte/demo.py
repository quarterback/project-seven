"""Run the same pinned Trafficlyte engine at processor and receiver boundaries."""
from pathlib import Path
import argparse
import tempfile
from p7_transactions import Ledger
from processor import Processor, resource, proposal, binding, stamp

NOW=1796731200000
APPROVED={"principal":"resident-001","processor":"processor-a","institution":"tallmere",
          "agent":"agent-a","action":"open311.submit","delegation_id":"grant-001",
          "request":{"service_code":"pothole","location":"Fictional Main Street"}}

def create(ledger, key="req-001", **changes):
    return ledger.create(**{**APPROVED,**changes},idempotency_key=key,timestamp=stamp(NOW))

def context(tx, *, receiving=False, revoked=False, expired=False, missing=False):
    # Independently authored synthetic grant: do not derive the allowed scope
    # from arbitrary proposed request parameters.
    policy={"id":"tallmere-intake" if receiving else "processor-intake","version":"1",
        "rules":[{"action":"open311.submit","currency":"USD","absoluteMaxAmountMinor":0,
            "reviewAboveMinor":0,"requiredEvidence":["resident-consent"],
            "reviewerRoles":["supervisor"],"specialistRoles":["specialist"],
            "maxUncertainty":2,"maxStakes":2,"maxNovelty":2}]}
    grant={"id":"grant-001","principal":"resident-001","agent":"agent-a","action":"open311.submit",
        "resource":resource(APPROVED),"currency":"USD","maxAmountMinor":0,
        "expiresAt":NOW if expired else NOW+60000,"revoked":revoked,"canRequestReview":False}
    evidence=[] if missing else [{"id":"consent-001","kind":"resident-consent",
        "binding":binding(proposal(tx),policy),"expiresAt":NOW+60000,"verified":True}]
    return {"policy":policy,"grants":[grant],"assessment":{"uncertainty":0,"stakes":1,
        "novelty":0,"domainMatch":True},"evidence":evidence,"reviews":[]}

def run(sdk, db):
    ledger=Ledger(db)
    host=Processor(ledger,sdk)
    tx=create(ledger)
    tid=tx["id"]
    for label,ctx in [("Expired grant",context(tx,expired=True)),
                      ("Missing consent",context(tx,missing=True)),
                      ("Authorized submission",context(tx))]:
        d=host.begin(tid,"attempt-1",ctx,now=NOW)
        print(label+":",d["receipt"]["route"])
    ledger.append(tid,receipt_id="sent",actor="processor-a",kind="submitted",
        attempt_id="attempt-1",timestamp=stamp(NOW))
    # Simulated transport: receiver independently evaluates its own policy.
    print("Receiving policy:",host.receive(tid,"attempt-1","311-001",
        context(tx,receiving=True),now=NOW)["receipt"]["route"])
    ledger.append(tid,receipt_id="done",actor="tallmere",kind="fulfilled",
        attempt_id="attempt-1",reference="311-001",timestamp=stamp(NOW))
    ledger.append(tid,receipt_id="dispute",actor="resident-001",kind="disputed",
        note="Still unrepaired",timestamp=stamp(NOW))
    state=ledger.snapshot(tid)
    print("Official:",state["institution_status"],"Reconciled:",state["status"])
    print("Stored authorization decisions:",len(host.decisions(tid)))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sdk",required=True,help="Path to the pinned Trafficlyte dist/index.js")
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        run(args.sdk,Path(d)/"p7.sqlite")
