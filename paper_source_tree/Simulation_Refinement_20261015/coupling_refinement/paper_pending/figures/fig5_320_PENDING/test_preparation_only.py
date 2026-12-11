"""Pure metadata/phase-plan tests; never reads any real native case or archive."""
from copy import deepcopy
import unittest
from extract_closed320_pending import phase_plan,validate_closed320_metadata


def manufactured():
    cfg={"steps_per_cycle":320,"cycle_count":12,"num_intervals":3840,"num_frames":3841,
        "frequency_hz":25.,"resolved_native_dt_s":.000125,"resolved_structural_dt_s":.00003125,
        "structural_substeps":4,"span_panels":20,"chord_panels":8,"geometry_branch":"live_effective_beam_z",
        "max_wake_rows":640,"case_dat":"D:/manufactured/S6_C1_baseline/case.dat"}
    metrics={"acceptedPhysicalIntervals":3840,"acceptedRecordedFrames":3841,"completeFullResearchHorizon":True,
        "completeRequestedExecutedHorizon":True,"explicitLimitedPrefix":False,"acceptedDurationS":.48}
    manifest={"status":"completed","failure":None,"endedUtc":"manufactured-not-a-native-receipt",
        "metrics":metrics,"resolvedConfig":cfg,"requestedFullResearchIntervals":3840,
        "requestedExecutedIntervals":3840,"explicitLimitedPrefix":False}
    owner={"nativeClosed":True,"actualDockerClientExitCode":0,"ownedContainerFinalCheck":{"confirmedAbsent":True},
        "containerName":"v5-coupling-guard-manufactured-only"}
    return manifest,metrics,cfg,owner


class PreparationTests(unittest.TestCase):
    def test_twenty_exact_indices_and_phases(self):
        plan=phase_plan()
        self.assertEqual([x["nativeFrameIndex"] for x in plan],list(range(3520,3840,16)))
        self.assertEqual([x["cycleRelativePhaseDeg"] for x in plan],list(range(0,360,18)))
        self.assertEqual((plan[0]["nominalPlannedTimeS"],plan[-1]["nominalPlannedTimeS"]),(.44,.478))
    def test_valid_manufactured_closed_metadata_only(self):
        self.assertEqual(len(validate_closed320_metadata(*manufactured())),20)
    def test_running_child_rejected(self):
        value=manufactured();value[0]["status"]="running"
        with self.assertRaises(ValueError):validate_closed320_metadata(*value)
    def test_unclosed_worker_rejected(self):
        value=manufactured();value[3]["nativeClosed"]=False
        with self.assertRaises(ValueError):validate_closed320_metadata(*value)
    def test_failed_worker_rejected(self):
        value=manufactured();value[3]["actualDockerClientExitCode"]=1
        with self.assertRaises(ValueError):validate_closed320_metadata(*value)
    def test_prefix_counts_rejected(self):
        value=manufactured();value[1]["acceptedRecordedFrames"]=1921
        with self.assertRaises(ValueError):validate_closed320_metadata(*value)
    def test_wrong_resolution_rejected(self):
        value=manufactured();value[2]["steps_per_cycle"]=160
        with self.assertRaises(ValueError):validate_closed320_metadata(*value)
    def test_wrong_test_wing_rejected(self):
        value=manufactured();value[2]["case_dat"]="D:/manufactured/S6_C2_low_freq/case.dat"
        with self.assertRaises(ValueError):validate_closed320_metadata(*value)
    def test_no_numerical_engine_import(self):
        import sys
        self.assertNotIn("pterasoftware",sys.modules)
        self.assertNotIn("sharpy",sys.modules)


if __name__=="__main__":unittest.main(verbosity=2)
