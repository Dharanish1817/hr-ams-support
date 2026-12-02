"""Pure workflow rules; timestamps are UTC ISO strings in the database."""
from datetime import datetime, timedelta, timezone
SLA_HOURS={'P1':4,'P2':24,'P3':72}
def now(): return datetime.now(timezone.utc)
def deadline(priority,created): return created+timedelta(hours=SLA_HOURS[priority])
def sla_state(due, resolved=None, at=None):
    current=resolved or at or now()
    return ('BREACHED' if current>due else 'MET') if resolved else ('OVERDUE' if current>due else 'OPEN')
def transition(current,action,graph):
    if (current,action) not in graph: raise ValueError('Invalid workflow transition')
    return graph[current,action]
TICKET={('OPEN','assign'):'ASSIGNED',('ASSIGNED','start'):'IN_PROGRESS',('IN_PROGRESS','resolve'):'RESOLVED',('RESOLVED','close'):'CLOSED'}
CHANGE={('REQUESTED','approve'):'APPROVED',('APPROVED','test'):'TESTED',('TESTED','release'):'RELEASED'}
LEAVE={('PENDING','approve'):'APPROVED',('PENDING','reject'):'REJECTED'}
