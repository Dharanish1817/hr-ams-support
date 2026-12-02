from datetime import datetime, timedelta, timezone
import pytest
from domain import deadline,sla_state,transition,TICKET,CHANGE,LEAVE
T=datetime(2026,1,1,tzinfo=timezone.utc)
@pytest.mark.parametrize('priority,hours',[('P1',4),('P2',24),('P3',72)])
def test_deadlines(priority,hours):assert deadline(priority,T)==T+timedelta(hours=hours)
def test_sla_boundary():
    due=deadline('P1',T);assert sla_state(due,at=due)=='OPEN';assert sla_state(due,at=due+timedelta(seconds=1))=='OVERDUE';assert sla_state(due,resolved=due)=='MET';assert sla_state(due,resolved=due+timedelta(seconds=1))=='BREACHED'
def test_ticket_workflow():
    state='OPEN'
    for action in ('assign','start','resolve','close'):state=transition(state,action,TICKET)
    assert state=='CLOSED'
def test_no_skip():
    with pytest.raises(ValueError):transition('OPEN','close',TICKET)
    with pytest.raises(ValueError):transition('REQUESTED','release',CHANGE)
def test_leave():assert transition('PENDING','approve',LEAVE)=='APPROVED'
