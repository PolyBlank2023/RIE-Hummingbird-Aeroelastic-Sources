from pathlib import Path
import hashlib,json,shutil
ROOT=Path(__file__).resolve().parents[1];BASE=Path('D:/A_paper_revision_RIE/Rev42_FIGURE_CLARITY_20261021T014505Z_a86d3e');OUT=ROOT/'manuscript_backup/Rev42';OUT.mkdir()
paths=[p for name in ('06_figures','07_manuscript')for p in (BASE/name).rglob('*')if p.is_file()]
paths += list((BASE/'output/pdf').glob('*.pdf'))+[BASE/'output/Rev42_Manuscript_Source.zip',BASE/'reviewer_evidence/reviewer_progress_Rev42.json',BASE/'build_evidence/FINAL_DELIVERY_Rev42.json']
items=[]
for p in paths:
 assert not p.is_symlink();rel=p.relative_to(BASE);target=OUT/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
 a=p.read_bytes();b=target.read_bytes();assert a==b;items.append(dict(source=str(p),backup=str(target),bytes=len(a),sha256=hashlib.sha256(a).hexdigest()))
(ROOT/'manuscript_backup/backup_manifest.json').write_text(json.dumps(dict(sourceRoot=str(BASE),originalFilesUnchanged=True,backupCompletedBeforeNewManuscriptEdits=True,files=items),indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(event='Rev42_backed_up',files=len(items))))
