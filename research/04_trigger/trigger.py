"""One call per completed tool round; create a fresh Trigger per task."""
import re
from time import perf_counter_ns
from lookup import MODULE, METHOD

ENTRY = '/opt/reuse/lookup.py'
INDEX = {'django/django': ENTRY}
RUN = re.compile(r'(?:\bruntests\.py\b|\bmanage\.py\s+test\b|\breuse\s+(?:run(?:-adapted)?|invoke|batch)\b.*django_test_run)')
ERROR = re.compile(r"(module|type object) '([\w.]+)' has no attribute '(\w+)'")
LABEL = re.compile(r'(?<![\w.])('+MODULE+r')\.([A-Z]\w*)\.('+METHOD+r')(?![\w.])')

class Trigger:
    def __init__(self, repo, mounted):
        self.entry = INDEX.get(repo) if mounted else None
        self.seen = set()

    def decide(self, pairs):
        start = perf_counter_ns()
        reason, hint = self._choose(pairs)
        return dict(reason=reason, hint=hint, ns=perf_counter_ns()-start)

    def _choose(self, pairs):
        if not self.entry:
            return 'unsupported', ''
        reason = 'silent'
        for cmd,out in pairs:
            if not RUN.search(cmd) or '_FailedTest' not in out:
                continue
            reason = 'insufficient'
            errors = set(ERROR.findall(out))
            for mod,cls,method in LABEL.findall(cmd):
                if not ({('module',mod,cls),('type object',cls,method)} & errors):
                    continue
                key = mod,method
                if key in self.seen:
                    reason = 'duplicate'
                    continue
                if any(mod.replace('.','/')+'.py' in c and 'class ' in c and
                       re.search(r'class \w+\(',o) for c,o in pairs):
                    reason = 'parallel_lookup'
                    continue
                hint = 'Check test names (source only): python %s %s %s' % (self.entry,mod,method)
                if len(hint)>200:
                    reason = 'long'
                    continue
                self.seen.add(key)
                return 'suggest',hint
        return reason,''

    def append(self,pairs):
        audit = self.decide(pairs)
        if audit['hint']:
            cmd,out = pairs[-1]
            pairs = pairs[:-1]+[(cmd,out+'\n'+audit['hint'])]
        return pairs,audit
