"""Offline one-shot admission for the prospective factorial.
Both transports preserve actual final bytes and original submission identity.
No provider calls or generated Python execution authority.
"""
import time
from src.runner.one_shot_text_transport import (
    OneShotTextSession,AcceptedText,need,digest,
)
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument
from src.imperative_control.tool_policy import preflight_generated_python
from tools import exact_text_replacement_candidate as exact

class ExactSession(OneShotTextSession):
    """Same deadline, validation and one-attempt semantics; literal anchors."""
    def submit(self,raw):
        need(not self._attempted,"One-shot submission already consumed")
        self._attempted=True
        self.check_deadline()
        result=exact.apply(self._arm,self._base,raw,expected_base_sha=digest(self._base))
        self._validate(result)
        self.check_deadline()
        self._accepted=AcceptedText(
            self._arm,digest(self._base),digest(raw),digest(result),
            len(raw),len(self._base),len(result),result,
            int((time.monotonic()-self._started)*1000))
        return self._accepted

def make_session(arm,base,validate_final,transport):
    need(transport in ("line","exact"),"Unknown transport")
    cls=ExactSession if transport=="exact" else OneShotTextSession
    return cls(arm,base,validate_final)

class FactorialDocument(OfflineDeclarativeDocument):
    def __init__(self,arm,source,*,source_sha,transport):
        super().__init__(arm,source,source_sha=source_sha)
        self._session=make_session(arm,self.base,self._validate,transport)

def native_session(transport):
    return make_session("I_NATIVE",b"",preflight_generated_python,transport)
