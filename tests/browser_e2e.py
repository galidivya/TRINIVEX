"""Real Chromium E2E for a locally running Flask + Vite test stack.

Use a disposable TRINIVEX_DB_PATH, never the distributed student database.
"""
import os, sqlite3, uuid, re, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
BASE=os.environ.get("TRINIVEX_TEST_URL","http://127.0.0.1:5173")
DB=os.environ["TRINIVEX_DB_PATH"]
email=f"browser-{uuid.uuid4().hex[:10]}@example.test"
password="Test@12345"
errors=[]
failures=[]
def pending():
    with sqlite3.connect(DB) as c:
        c.row_factory=sqlite3.Row
        return dict(c.execute("""SELECT a.id,a.current_concept_id,a.pending_question_id,a.current_difficulty,a.delivery_token,a.option_order_json,
                q.correct_option,q.question_text,q.subject_id FROM assessments a JOIN users u ON u.id=a.user_id
                JOIN questions q ON q.id=a.pending_question_id WHERE u.email=? AND a.status='in_progress'
                ORDER BY a.id DESC LIMIT 1""",(email,)).fetchone())
def answer(page,correct):
    before=pending()
    actual="ABCD"[json.loads(before["option_order_json"]).index(before["correct_option"])]
    opt=actual if correct else next(x for x in "ABCD" if x!=actual)
    # Click exactly the answer option (test fixture DB supplies the expected answer).
    page.get_by_role("button",name=re.compile(r"^"+opt+r"\s")).click()
    page.locator("#submit-answer-btn").click()
    expect(page.locator("#next-question-btn")).to_be_visible(timeout=15000)
    page.locator("#next-question-btn").click()
    return before
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--no-proxy-server"])
    page=browser.new_page(viewport={"width":1440,"height":1000})
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.on("response",lambda r: failures.append(f"{r.status} {r.url}") if "/api/" in r.url and r.status>=400 else None)
    page.goto(BASE,wait_until="domcontentloaded")
    page.get_by_role("button",name="Create Account").click()
    page.get_by_placeholder("e.g., Arjun Mehta").fill("Browser QA Learner")
    page.locator('input[type="email"]').fill(email)
    page.locator('input[type="password"]').fill(password)
    page.get_by_role("button",name="Initialize Neural Profile").click()
    page.get_by_role("button",name="Launch TRINIVEX Dashboard").click()
    expect(page.get_by_text("Not Assessed: 20",exact=True)).to_be_visible(timeout=20000)
    print("PASS registration/onboarding and Not Assessed dashboard",flush=True)
    page.get_by_role("button",name=re.compile("Adaptive Quiz")).click()
    subject_buttons=page.locator('[data-testid^="subject-"]')
    expect(subject_buttons).to_have_count(5)
    first_subject=subject_buttons.first.get_attribute("data-testid")
    second_subject=subject_buttons.nth(1).get_attribute("data-testid")
    page.get_by_test_id(first_subject).click()
    topics=page.locator('[data-testid^="topic-"]:not([data-testid="topic-auto"])')
    expect(topics).to_have_count(4)
    first_topic=topics.first.get_attribute("data-testid")
    expect(topics.first).to_contain_text("Not Assessed")
    page.get_by_test_id(first_topic).click()
    page.locator("#begin-diagnostic-btn").click()
    expect(page.locator("#submit-answer-btn")).to_be_visible(timeout=15000)
    first=pending(); assert first["current_difficulty"]=="easy"
    assert first["current_concept_id"]==int(first_topic.split("-")[1])
    assert first["subject_id"]==int(first_subject.split("-")[1])
    print("PASS subject selection, filtered topics and explicit foundational start",flush=True)
    answer(page,True)
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    second=pending(); assert second["current_concept_id"]==first["current_concept_id"] and second["current_difficulty"]=="easy"
    assert second["pending_question_id"]!=first["pending_question_id"]
    answer(page,True)
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    medium=pending(); assert medium["current_difficulty"]=="medium" and medium["current_concept_id"]==first["current_concept_id"]
    print("PASS two correct easy responses progress to medium on same topic",flush=True)
    answer(page,False)
    expect(page.get_by_role("heading",name=re.compile("Foundational Review:"))).to_be_visible()
    expect(page.locator("#submit-answer-btn")).to_have_count(0)
    gate=pending(); assert gate["current_concept_id"]==first["current_concept_id"] and gate["current_difficulty"]=="easy"
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#start-remediation-practice-btn")).to_be_visible(timeout=15000)
    assert pending()==gate
    print("PASS wrong response, same-topic foundation screen and refresh persistence",flush=True)
    page.get_by_role("button",name="Choose subject & topic").click()
    page.get_by_test_id(second_subject).click()
    expect(topics).to_have_count(4)
    page.get_by_test_id("topic-auto").click()
    page.locator("#begin-diagnostic-btn").click()
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    second_scope=pending()
    assert second_scope["subject_id"]==int(second_subject.split("-")[1]) and second_scope["current_difficulty"]=="easy"
    page.get_by_role("button",name="Choose subject & topic").click()
    page.get_by_test_id(first_subject).click()
    expect(page.get_by_test_id(first_topic)).to_contain_text("Foundational review required")
    page.get_by_test_id("topic-auto").click()
    page.locator("#begin-diagnostic-btn").click()
    expect(page.locator("#start-remediation-practice-btn")).to_be_visible()
    assert pending()["pending_question_id"]==gate["pending_question_id"]
    assert pending()["delivery_token"]!=gate["delivery_token"]
    print("PASS switch subjects during remediation; exact review and pending question restored",flush=True)
    page.locator("#start-remediation-practice-btn").click()
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    answer(page,True)
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    expect(page.get_by_text("Remediation Active (1/2 correct to exit)",exact=False)).to_be_visible()
    answer(page,True)
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    assert pending()["current_difficulty"]=="medium"
    print("PASS confirmation gate and 2-answer guided recovery",flush=True)
    original=pending()["current_concept_id"]
    others=page.locator("select").locator("option").evaluate_all("(options)=>options.map(o=>Number(o.value))")
    other=next(i for i in others if i!=original)
    saved=pending()
    page.locator("select").select_option(str(other))
    expect(page.get_by_text("Previous mastery & difficulty records are preserved.",exact=False)).to_be_visible()
    assert pending()["current_concept_id"]==other and pending()["current_difficulty"]=="easy"
    page.locator("select").select_option(str(original))
    expect(page.get_by_text("Previous mastery & difficulty records are preserved.",exact=False)).to_be_visible()
    assert pending()["current_concept_id"]==original and pending()["current_difficulty"]=="medium"
    assert pending()["pending_question_id"]==saved["pending_question_id"]
    print("PASS manual switching restores concept-specific difficulty and pending question",flush=True)
    page.get_by_role("button",name="Sign Out").click()
    page.locator('input[type="email"]').fill(email)
    page.locator('input[type="password"]').fill(password)
    page.get_by_role("button",name="Enter Command Center").click()
    expect(page.get_by_text("Not Assessed: 19",exact=True)).to_be_visible()
    page.get_by_role("button",name=re.compile("Adaptive Quiz")).click()
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    assert pending()["current_concept_id"]==original and pending()["current_difficulty"]=="medium"
    print("PASS logout/login resumes exact active topic",flush=True)
    page.get_by_role("button",name=re.compile("Command Center")).click()
    # aria-label on the container is not necessarily exposed as a group.
    page.locator('[aria-label="Choose a subject to learn"] button').nth(1).click()
    expect(page.get_by_role("heading",name="Choose a Topic")).to_be_visible()
    expect(page.get_by_test_id(second_subject)).to_have_attribute("aria-pressed","true")
    expect(topics).to_have_count(4)
    page.get_by_test_id("topic-auto").click()
    page.locator("#begin-diagnostic-btn").click()
    expect(page.locator("#submit-answer-btn")).to_be_visible()
    assert pending()["subject_id"]==int(second_subject.split("-")[1])
    assert pending()["pending_question_id"]==second_scope["pending_question_id"]
    print("PASS dashboard subject shortcut and saved subject resume",flush=True)
    for label,header in [("STARK Engine","STARK — Student Knowledge Prediction Engine"),("LOKI Engine","LOKI"),("STRANGE Engine","STRANGE"),("Analytics","Analytics")]:
        page.get_by_role("button",name=re.compile(label)).click()
        expect(page.get_by_role("heading",name=re.compile(header)).first).to_be_visible(timeout=12000)
    page.get_by_role("button",name="Sign Out").click()
    page.locator("#demo-teacher-btn").click()
    expect(page.get_by_role("heading",name=re.compile("Class Mastery & Intervention Overview")).first).to_be_visible(timeout=15000)
    print("PASS STARK, LOKI, STRANGE, Analytics and educator pages",flush=True)
    assert not errors,errors
    assert not failures,failures
    browser.close()
    print("BROWSER E2E PASSED: no uncaught browser errors or failed API responses",flush=True)
