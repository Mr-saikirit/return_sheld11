from .connection import get_conn
def all_rows(table):
    c=get_conn(); rows=[dict(r) for r in c.execute(f"SELECT * FROM {table}")]; c.close(); return rows
def get_by_id(table,id):
    c=get_conn(); r=c.execute(f"SELECT * FROM {table} WHERE id=?",(id,)).fetchone(); c.close(); return dict(r) if r else None
def insert_return(data):
    c=get_conn(); cur=c.execute("INSERT INTO return_requests(customer_id,order_id,product_id,reason,evidence_quality,status,risk_score,risk_level,action,reasons) VALUES(?,?,?,?,?,?,?,?,?,?)", data); c.commit(); rid=cur.lastrowid; c.close(); return rid
