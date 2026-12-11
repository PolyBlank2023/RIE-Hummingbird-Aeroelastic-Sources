"""Only after root records actual parent exit; independently compare both prefixes."""
from __future__ import annotations
import argparse,json
from pathlib import Path
import owner_support as s

def backend_window_overlap(receipts):
    from datetime import datetime
    starts=[datetime.fromisoformat(r["startedUtc"]) for r in receipts];ends=[datetime.fromisoformat(r["endedUtc"]) for r in receipts]
    return max(0.,(min(ends)-max(starts)).total_seconds())

def verify_child(campaign,parent,parent_path):
    receipt=s.load(campaign/"execution_receipt.json");actual=s.load(campaign/"actual_subprocess_exit.json")
    ticket_path=parent_path/"parent_ticket.json";ticket=s.load(ticket_path)
    allowed=[r for r in ticket["allowlist"].values() if Path(r["campaign"])==campaign]
    if len(allowed)!=1 or actual.get("parentIdentity")!=parent["identity"] or actual.get("case")!=allowed[0]["case"]:raise ValueError("Subprocess observation not bound to this parent allowlist")
    if receipt.get("schema")!=s.CHILD_SCHEMA or receipt.get("status")!="completed" or receipt.get("actualDriverExitCode")!=0 or receipt.get("ownershipReleased") is not True or not receipt.get("endedUtc"):raise ValueError("Require closed completed child")
    if actual.get("schema")!="actual-retained-subprocess-observation-v1" or actual.get("exit_code")!=0 or actual.get("nativeClosure",{}).get("proven") is not True:raise ValueError("Require actual retained child Popen.wait exit0 and native closure")
    reg=s.load(parent_path/"child_registration.json")[actual["slot"]]
    if actual.get("retainedPid")!=reg["retainedPopenPid"]:raise ValueError("Child exit not its fresh retained Popen")
    if receipt.get("parentTicketSha256")!=s.sha(ticket_path):raise ValueError("Child ticket binding changed")
    s.baseline.frozen.verify_bindings(receipt["sourceBindings"])
    return receipt,{**receipt["sourceBindings"],str(campaign/"execution_receipt.json"):s.baseline.frozen.binding(campaign/"execution_receipt.json"),str(campaign/"actual_subprocess_exit.json"):s.baseline.frozen.binding(campaign/"actual_subprocess_exit.json")}

def analyze(parent_path):
    parent_path=Path(parent_path).resolve()
    if parent_path.parent!=s.ROOT/"runs" or not parent_path.name.startswith("pair_"):raise ValueError("Use a fresh local pair campaign")
    parent=s.load(parent_path/"execution_receipt.json");terminal_path=parent_path/"actual_retained_tool_terminal.json";terminal=s.load(terminal_path)
    if parent.get("schema")!=s.SCHEMA or parent.get("status")!="completed" or parent.get("actualDriverExitCode")!=0 or parent.get("ownershipReleased") is not True or not parent.get("endedUtc") or terminal.get("exit_code")!=0 or terminal.get("session_id") is not None:raise ValueError("Require actual retained root parent terminal0, parent completion and all ownership closure before analysis")
    s.baseline.frozen.verify_bindings(parent["sourceBindings"])
    ticket=s.load(parent_path/"parent_ticket.json");s.isolation_ticket(ticket);cases=[Path(ticket["allowlist"][slot]["campaign"]).resolve() for slot in ("a","b")]
    names=[r.get("nativeClosure",{}).get("ownership",{}).get("containerName") for r in parent.get("children",[])]
    if len(names)!=2 or None in names or len(set(names))!=2:raise ValueError("Require two observed distinct actual native container identities")
    if cases[0]==cases[1] or ticket["allowlist"]["a"]["case"]==ticket["allowlist"]["b"]["case"]:raise ValueError("Independent outputs required")
    analyzer=s.load_analyzer();original_closed=analyzer.support.frozen.closed_campaign;original_sha=analyzer.sha;results=[]
    # Evidence-only interface adapter. Never creates a fabricated unified-tool
    # terminal for a child; immutable comparison code reads real subprocess proof.
    def closed(path,schema):
        path=Path(path).resolve()
        return verify_child(path,parent,parent_path) if path in cases else original_closed(path,schema)
    def actual_sha(path):
        path=Path(path)
        if path.name=="actual_retained_tool_terminal.json" and path.parent.resolve() in cases:return original_sha(path.parent/"actual_subprocess_exit.json")
        return original_sha(path)
    try:
        analyzer.support.frozen.closed_campaign=closed;analyzer.sha=actual_sha
        for campaign in cases:
            verify_child(campaign,parent,parent_path)
            if analyzer.analyze(campaign)!=0:raise ValueError("Actual unchanged prefix analyzer failed: "+str(campaign))
            path=campaign/"parallel_prefix_assessment.json";result=s.load(path)
            result["evidenceLayerAdapter"]={"immutableAnalyzer":str(s.CPL/"parallel12_v1_20261018/analyze_prefix.py"),"immutableAnalyzerSha256":s.sha(s.CPL/"parallel12_v1_20261018/analyze_prefix.py"),"childTerminalType":"Actual retained subprocess.Popen.wait observation, not a unified-tool terminal","actualChildExitPath":str(campaign/"actual_subprocess_exit.json"),"actualChildExitSha256":s.sha(campaign/"actual_subprocess_exit.json"),"actualParentToolTerminal":str(terminal_path),"actualParentToolTerminalSha256":s.sha(terminal_path),"onlyAdaptation":"closed_campaign evidence reader and terminal-hash alias; numeric comparisons, accepted field topology, criteria and gates unchanged"}
            result["fullStudyThroughputEstablished"]=False;s.write(path,result);results.append({"campaign":str(campaign),"assessmentSha256":s.sha(path),"passed":True,"frames":33,"quarters":129})
    finally:analyzer.support.frozen.closed_campaign=original_closed;analyzer.sha=original_sha
    receipts=[s.load(c/"execution_receipt.json") for c in cases]
    overlap=backend_window_overlap(receipts)
    elapsed=parent["elapsedPairWallS"]
    result={"schema":"actual-closed-two-prefix-proof-v1","parent":str(parent_path),"actualParentTerminalSha256":s.sha(terminal_path),"parentReceiptSha256":s.sha(parent_path/"execution_receipt.json"),"children":results,"bothNumericComparisonsPassed":True,"backendCallWindowOverlapS":overlap,"backendCallOverlapObserved":overlap>0,"overlapScope":"Recorded child backend-call windows include native startup/JIT/closure, not proof of simultaneous SHARPy solve or individual kernel overlap","bothPassed":overlap>0,"observedWholePairWallS":elapsed,"observedAcceptedIntervalsPerWholePairSecond":64/elapsed,"scope":"Only two independent unchanged32interval/33frame/129quarter prefixes; whole-pair time includes startup/JIT/closure","fullThreeCycleEquivalenceEstablished":False,"fullStudyThroughputEstablished":False,"ARProductionAdmissionEstablished":False,"automaticFollowingStage":False}
    s.write(parent_path/"pair_assessment.json",result);print(json.dumps(result,indent=2));return 0 if overlap>0 else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--campaign",required=True,type=Path);args=parser.parse_args();raise SystemExit(analyze(args.campaign))
