"""Local server-administrator tool. No public educator registration endpoint."""
import argparse
from getpass import getpass
from werkzeug.security import generate_password_hash
from database import init_db, get_db

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--email",required=True)
    p.add_argument("--name",help="Required when creating a new educator")
    p.add_argument("--assign",nargs="+",required=True,help="Existing student email addresses")
    args=p.parse_args()
    init_db()
    email=args.email.strip().lower()
    conn=get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        if email.endswith("@trinivex.ai"):
            raise ValueError("Demo accounts cannot be assigned real learners.")
        teacher=conn.execute("SELECT id,role,is_demo FROM users WHERE email=?",(email,)).fetchone()
        if teacher and (teacher["role"]!="teacher" or teacher["is_demo"]):
            raise ValueError("Email belongs to a different role or demo account.")
        roster=[]
        for em in args.assign:
            s=conn.execute("SELECT id FROM users WHERE email=? AND role='student' AND is_demo=0",(em.strip().lower(),)).fetchone()
            if not s: raise ValueError("Each assigned email must be an existing non-demo student.")
            roster.append(s["id"])
        if teacher: uid=teacher["id"]
        else:
            if not args.name: raise ValueError("--name is required for a new educator.")
            password=getpass("New educator password (min 12 characters): ")
            if len(password)<12: raise ValueError("Password must be at least 12 characters.")
            initials="".join(w[0].upper() for w in args.name.split()[:2])
            uid=conn.execute("""INSERT INTO users(name,email,password_hash,role,avatar_initials,onboarded,is_demo)
                VALUES(?,?,?,'teacher',?,1,0)""",(args.name,email,generate_password_hash(password),initials)).lastrowid
        conn.executemany("INSERT OR IGNORE INTO teacher_roster(teacher_id,student_id) VALUES(?,?)",[(uid,sid) for sid in roster])
        conn.commit()
        print(f"Educator roster updated: {len(roster)} requested assignments.")
    except ValueError as e:
        conn.rollback()
        raise SystemExit(str(e))
    finally: conn.close()

if __name__=="__main__": main()
