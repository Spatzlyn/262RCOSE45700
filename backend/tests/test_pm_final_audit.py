"""PM arithmetic verification on synthetic fixtures, not model performance."""
import copy
import unittest
from backend.tests.test_final_instances import prediction, reference, record
from backend.scorer.v11.instances import score_item, summarize, METRIC_VERSION
from backend.tools.pm_final_audit import audit_comparison, audit_track2, load_audit


def run(rid, p):
    item=score_item("sample",record(p),reference())
    return {"run_id":rid,"scope":"test","comparable_test":True,"metric_version":METRIC_VERSION,
            "model":{"model_id":rid,"revision":"fixed"},"items":[item],"summary":summarize([item]),
            "comparison_contract":{"manifest_sha256":"a"*64,"freeze_hash":"b"*64,
                                   "prompt":{"version":"fixed"},"decoding":{"seed":42},"quantization":"nf4"}}


class TestPMAudit(unittest.TestCase):
    def test_success_and_mutation(self):
        p=prediction()
        p["track1"]["objects"]=[x for x in p["track1"]["objects"] if x["object_id"]=="far"]
        p["track1"]["relations"]["R1"]["object_ids"]=["far"]
        a,b=run("fixture_a",prediction()),run("fixture_b",p)
        cmp={"base":a,"target":b,"comparable":True,"score_delta":b["summary"]["composite_score"]-a["summary"]["composite_score"]}
        out=audit_comparison(cmp)
        self.assertEqual(out["status"],"verified")
        self.assertEqual(out["target"]["relations"]["R1"]["fn"],1)
        self.assertEqual(out["target"]["relations"]["R1"]["fn_weight"],2)
        bad=copy.deepcopy(cmp)
        bad["target"]["summary"]["composite_score"]=100
        self.assertEqual(audit_comparison(bad)["status"],"mismatch")
        bad=copy.deepcopy(cmp)
        bad["target"]["items"][0]["relations"]["R1"]["instances"][0]["iou"]=0.6
        self.assertEqual(audit_comparison(bad)["status"],"mismatch")
        bad=copy.deepcopy(cmp)
        bad["target"]["comparison_contract"]["freeze_hash"]="changed"
        self.assertEqual(audit_comparison(bad)["status"],"mismatch")

    def test_not_ready(self):
        self.assertEqual(load_audit(None,audit_comparison)["status"],"not_ready")
        self.assertEqual(audit_comparison({"comparable":False,"reasons":["missing"]})["status"],"not_ready")

    def test_track2_gate(self):
        def m(v,n=4):return {"value":v,"n":n,"numerator":v*n if v is not None else None}
        report={"run_id":"fixture","run":{"official":True,"data_kind":"real","response_policy":"first_response"},
                "n_requests":28,"n_eligible":4,"labels":{"Positive":28},"excluded":{"not_eligible":24},
                "overall":{"target_acc":m(.5),"miou":m(.25),"acc50":m(.25),"baselines":{"largest":m(.75)}}}
        self.assertEqual(audit_track2(report)["status"],"verified")
        report["run"]["response_policy"]="valid_responses_collected_across_attempts"
        self.assertEqual(audit_track2(report)["status"],"not_ready")
        report["overall"]["target_acc"]["n"]=28
        self.assertEqual(audit_track2(report)["status"],"mismatch")


if __name__=="__main__":
    unittest.main()
