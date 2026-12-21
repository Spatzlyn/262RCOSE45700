"""New instance evaluation, scoped freeze and input-only handoff; synthetic fixtures only."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from backend.app import store
from backend.app.instance_api import compare, evaluate
from backend.scorer.score import canonical_hash
from backend.scorer.v11.contract import VERSION, CORE
from backend.scorer.v11.instances import score_item, summarize, reference_errors
from backend.scorer.v11.reference import check_reference
from backend.tools.approve_instance_reviews import simple_polygon
from backend.tools.build_instance_review import build
from backend.tools.final_track1 import freeze, manifest, import_run
from ai_model.track1.run_final_comparison import check_inputs, messages


def obs(state="A", objs=None, regs=None):
    return {"state":state,"object_ids":objs or [],"region_ids":regs or [],"reason":"fixture"}


def obj(i, box, cls="car"):
    return {"object_id":i,"class":cls,"bbox_xyxy_norm":box,"semantic_role":"actor","placement":"travel_space",
            "truncated":"A","location":"in_D","orientation":"unknown"}


def reg(i, kind, box):
    return {"region_id":i,"type":kind,"bbox_xyxy_norm":box,"polygon_xy_norm":None,"geometry_status":"fixture"}


def prediction(iid="sample"):
    r1=[obj("near",[.1,.7,.3,.9]),obj("far",[.6,.2,.7,.35],"pedestrian")]
    r2=reg("opening","connection",[.02,.35,.17,.6])
    r3=reg("cue","occluded_lateral",[.8,.4,.99,.7])
    return {"schema_version":VERSION,"item_id":iid,"track1":{
        "attributes":{"traffic_direction":"Unknown","direction_match":"Unknown","sidewalk_left":"A","sidewalk_right":"A"},
        "objects":r1,"regions":[r2,r3],
        "relations":{"R1":obs("P",["near","far"]),"R2":obs("P",regs=["opening"]),"R3":obs("P",regs=["cue"])},
        "context":{"connection_actor":obs("U"),"forward_occlusion":obs(),"lateral_occlusion":obs("P",regs=["cue"]),"bottleneck":obs()},
        "actions":[{"code":"MONITOR_AHEAD","condition":"at_connected_opening","based_on":["R2"],"reason":"fixture"}],"unknowns":[]},
        "track2":{"status":"missing_input","target_object_id":None},
        "track3":{"status":"missing_input","speed_change":None,"direction_change":None}}


def reference(iid="sample", digest="a"*64):
    r=copy.deepcopy(prediction(iid)["track1"])
    r["objects"][0]["proximity_anchor_y"]=.85
    r["objects"][1]["proximity_anchor_y"]=.35
    r["regions"][1]["occluder_class"]="car"
    r.update(schema_version=VERSION,item_id=iid,image_sha256=digest,annotation_status="Reviewed",
             reference_version="fixture-1",reviewers=["reviewer-a","reviewer-b"],
             reviewed_fields=list(CORE),instance_reviewed_fields=list(CORE),objects_reviewed=False,
             actions_reviewed=False,driving_area=[[0,1],[.5,.3],[1,1]])
    return r


def record(p):
    raw=json.dumps(p)
    return {"status":"ok","raw_text":raw,"output_text":raw,"parsed":None}


class TestInstances(unittest.TestCase):
    def test_multi_match_weight_and_slices(self):
        ref=reference()
        all_correct=score_item("sample",record(prediction()),ref)
        self.assertEqual(all_correct["prediction_status"],"valid")
        self.assertTrue(all_correct["strict_pass"])
        self.assertEqual(summarize([all_correct])["composite_score"],100)
        rows=[]
        for kept in ("near","far"):
            p=prediction()
            p["track1"]["objects"]=[x for x in p["track1"]["objects"] if x["object_id"]==kept]
            p["track1"]["relations"]["R1"]["object_ids"]=[kept]
            row=score_item("sample",record(p),ref)
            self.assertFalse(row["strict_pass"])
            self.assertEqual((row["relations"]["R1"]["tp"],row["relations"]["R1"]["fn"]),(1,1))
            rows.append(row)
        a,b=map(lambda r:summarize([r]),rows)
        self.assertGreater(a["composite_score"],b["composite_score"])
        self.assertEqual(a["relations"]["R1"]["by_category"]["pedestrian"]["fn"],1)
        self.assertEqual(a["relations"]["R3"]["by_category"]["vehicle"]["tp"],1)

    def test_duplicate_prediction_and_format_failure(self):
        p=prediction()
        p["track1"]["objects"].append(obj("duplicate",[.1,.7,.3,.9]))
        p["track1"]["relations"]["R1"]["object_ids"].append("duplicate")
        row=score_item("sample",record(p),reference())
        self.assertEqual(row["relations"]["R1"]["fp"],1)
        self.assertFalse(row["strict_pass"])
        missed=score_item("sample",None,reference())
        self.assertEqual(missed["relations"]["R1"]["fn"],2)
        self.assertFalse(missed["strict_pass"])
        self.assertEqual(summarize([missed])["composite_score"],0)

    def test_unreviewed_and_no_support_are_not_zero(self):
        r=reference()
        r["instance_reviewed_fields"]=[]
        row=score_item("sample",record(prediction()),r)
        self.assertEqual(row["relations"]["R1"]["status"],"excluded")
        self.assertIsNone(summarize([row])["composite_score"])
        self.assertIsNone(row["strict_pass"])
        r=reference();r["reviewers"]=["one"]
        self.assertTrue(reference_errors(r))
        r=reference();r["relations"]["R1"]["object_ids"].pop()
        self.assertTrue(reference_errors(r))

    def test_polygon_validation(self):
        self.assertTrue(simple_polygon([[0,0],[1,0],[1,1],[0,1]]))
        self.assertFalse(simple_polygon([[0,0],[1,1],[0,1],[1,0]]))
        self.assertFalse(simple_polygon([[0,0],[.5,.5],[1,1]]))

    def test_scoped_freeze_run_import_and_compare(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); st=root/"store"; st.mkdir()
            im=root/"sample.png"; Image.new("RGB",(16,8)).save(im)
            sh=hashlib.sha256(im.read_bytes()).hexdigest()
            it={"item_id":"sample","data_kind":"real","image_relpath":"sample.png","image_sha256":sh,
                "source_group_id":"230918_142320_K(1)"}
            ref=reference(digest=sh)
            self.assertEqual(check_reference(ref,{"sample":it}),[])
            (st/"items.jsonl").write_text(json.dumps(it)+"\n")
            (st/"references_v11.jsonl").write_text(json.dumps(ref)+"\n")
            with patch.object(store,"STORE",st):
                store.write_json(st/"splits"/"fixture.json",{"version":"fixture","schema_version":VERSION,
                                 "status":"approved","assignments":{"sample":"test"}})
                for i,name in enumerate(("reviewer-a","reviewer-b")):
                    (root/f"review{i}.jsonl").write_text(json.dumps({"item_id":"sample","annotator":name,
                                    "stage":"pre_consensus","image_sha256":sh})+"\n")
                frozen=freeze("fixture",root/"review0.jsonl",root/"review1.jsonl")
                self.assertFalse(frozen["full_schema_frozen"])
                m=manifest("fixture","test")
                self.assertEqual(list(check_inputs(m,root)),["sample"])
                self.assertNotIn("reference",m["items"][0])
                self.assertIn("ALL definite R1",messages("sample",im)[1]["content"][1]["text"])
                self.assertEqual(build([it],root,root/"review.html",["sample"]),1)
                for rid in ("fixtureA","fixtureB"):
                    folder=root/rid; folder.mkdir()
                    (folder/"predictions").mkdir()
                    store.write_json(folder/"manifest.json",m)
                    store.write_json(folder/"run.json",{"run_id":rid,"schema_version":VERSION,
                         "response_policy":"first_response","manifest_sha256":canonical_hash(m),
                         "model":{"model_id":rid,"revision":"fixture","quantization":"nf4"},"prompt":{"version":"fixture"},
                         "decoding":{"seed":42}})
                    store.write_json(folder/"predictions"/"sample.json",{**record(prediction()),
                          "item_id":"sample","attempt":1,"input_sha256":sh})
                    self.assertTrue(import_run(folder,dry=True)["ok"])
                    import_run(folder)
                self.assertTrue(compare("fixtureA","fixtureB")["comparable"])
                self.assertEqual(compare("fixtureA","fixtureB")["score_delta"],0)
                self.assertEqual(evaluate("fixtureA")["summary"]["composite_score"],100)
                ref["reference_version"]="edited"
                (st/"references_v11.jsonl").write_text(json.dumps(ref)+"\n")
                self.assertFalse(evaluate("fixtureA")["comparable_test"])


if __name__ == "__main__":
    unittest.main()


def test_kakao_pair_report(tmp_path):
    from types import SimpleNamespace
    from backend.tools import kakao_pair as k
    meta=dict(data_version={'scope':'test'},prompt={'instance_instruction_sha256':k.SELECTED},decoding={})
    def run(name):
        m=dict(meta,model=dict(model_id=name,quantization='nf4'))
        return name,m,['sample'],{'sample':record(prediction()) if name=='a' else {'status':'timeout'}}
    with patch.object(k,'validate_run',side_effect=run), patch.object(k.store,'references',return_value={'sample':reference()}):
        k.report(SimpleNamespace(dirs=['a','b'],out=tmp_path/'out'))
    t=(tmp_path/'out/comparison.md').read_text()
    assert '100.0%' in t and 'pedestrian' in t and 'A TP / B FN' in t and 'timeout' in t


def test_kakao_diagnostic_categories():
    from backend.tools.kakao_diagnostic import inspect, summarize as diagnostic
    ref=reference()
    rows=[inspect(ref,record(prediction())),inspect(ref,{'status':'timeout'})]
    m=diagnostic(rows)
    assert m['전체 상태']=='3/6 (50.0%)'
    assert m['pedestrian 유효 출력 미일치 / 응답 실패']=='0 / 1'


def test_recover_exact_images_only(tmp_path):
    import pytest
    from backend.tools.kakao_diagnostic import recover
    path=tmp_path/'K'/'scene.png'
    path.parent.mkdir()
    path.write_bytes(b'example')
    refs=[dict(item_id='one',image_sha256=hashlib.sha256(path.read_bytes()).hexdigest())]
    assert recover(tmp_path,refs)['one']['image_relpath']=='K/scene.png'
    (tmp_path/'other.png').write_bytes(b'example')
    with pytest.raises(ValueError):
        recover(tmp_path,refs)
    with pytest.raises(ValueError):
        recover(path.parent/'missing',refs)
