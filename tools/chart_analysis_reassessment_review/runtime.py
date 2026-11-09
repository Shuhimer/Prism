"""Reuse proven lifecycle/captures; keep reassessment evidence explicitly scoped."""
import tempfile
import hashlib
import json
from pathlib import Path
from chart_analysis_followup_review.runner import FollowupReview
from chart_analysis_review.runtime import fingerprint,ROOT


def backend_source():
    files={str(path.relative_to(ROOT/'backend/app')):hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT/'backend/app').rglob('*.py'))}
    return {'python_files':len(files),'sha256':hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()}


class ReassessmentReview(FollowupReview):
    def __init__(self,dist,output):
        self.dist,self.output,self.baseline=dist,output,None
        self.work=Path(tempfile.mkdtemp(prefix='prism-reassessment-review-'))
        self.output.mkdir(parents=True,exist_ok=True)
        self.report={'review':'chart-analysis-reassessment','canonical_perspective':False,
            'canonical_rounds_claimed':False,'real_api':True,'mocked_routes':False,
            'build':str(dist),'bundle_sha256':fingerprint(dist),'viewport':{'width':1440,'height':1050},
            'checks':[],'page_errors':[],'screenshots_sha256':{},
            'backend_source_at_start':backend_source(),
            'public_scope':'Local UI evidence does not replace root/mining real guest authorization and selected-artifact isolation gates.'}

    def finish(self,error=None):
        self.report['backend_source_at_finish']=backend_source()
        self.report['backend_source_unchanged']=self.report['backend_source_at_start']==self.report['backend_source_at_finish']
        super().finish(error)
