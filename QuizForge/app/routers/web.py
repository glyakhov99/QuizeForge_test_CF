from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ..database import get_db
from ..models import Topic, Source, Quiz, Question, Attempt, PlayerAnswer, Adaptation
from ..services.wikimedia import search_topics, article_summary, pageviews, commons_image
from ..services.generator import generate_five
from ..services.adaptation import update_adaptation

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

@router.get("/")
async def home(request: Request, q: str = "", db: Session = Depends(get_db)):
    results, error = [], None
    if q:
        try: results = await search_topics(q)
        except Exception as e: error = f"Не удалось загрузить темы: {e}"
    topics = db.query(Topic).order_by(desc(Topic.views_30d)).all()
    return templates.TemplateResponse("index.html", {"request":request,"results":results,
        "topics":topics,"query":q,"error":error})

@router.post("/topics/add")
async def add_topic(title: str = Form(...), db: Session = Depends(get_db)):
    try:
        data = await article_summary(title)
        try:
            views = await pageviews(data["title"])
            note = f"{views:,} просмотров за выбранный период Wikimedia Pageviews"
        except Exception:
            views, note = 0, "Статистика временно недоступна; популярность не определена."
        topic = db.query(Topic).filter_by(title=data["title"]).first()
        if not topic:
            topic = Topic(title=data["title"], wiki_url=data["url"], summary=data["summary"],
                          views_30d=views, popularity_note=note)
            db.add(topic); db.flush()
            db.add(Source(topic_id=topic.id,title=data["title"],url=data["url"],
                          excerpt=data["summary"],source_type="article"))
            db.commit()
        return RedirectResponse(f"/topics/{topic.id}", status_code=303)
    except Exception as e:
        raise HTTPException(502, f"Этап загрузки темы не завершён: {e}")

@router.get("/topics/{topic_id}")
def topic_detail(topic_id: int, request: Request, db: Session = Depends(get_db)):
    topic = db.get(Topic, topic_id)
    if not topic: raise HTTPException(404, "Тема не найдена")
    return templates.TemplateResponse("topic.html", {"request":request,"topic":topic})

@router.post("/topics/{topic_id}/generate")
async def create_quizzes(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(Topic, topic_id)
    if not topic: raise HTTPException(404, "Тема не найдена")
    source = topic.sources[0] if topic.sources else None
    if not source: raise HTTPException(400, "Нет исходного материала")
    try:
        image = await commons_image(topic.title)
    except Exception:
        image = None
    try:
        quizzes = generate_five(db, topic, source, image)
        return RedirectResponse(f"/topics/{topic_id}", status_code=303)
    except Exception as e:
        raise HTTPException(500, f"Этап генерации не завершён: {e}")

@router.get("/editor/{quiz_id}")
def editor(quiz_id: int, request: Request, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz: raise HTTPException(404, "Викторина не найдена")
    return templates.TemplateResponse("editor.html", {"request":request,"quiz":quiz})

@router.post("/questions/{question_id}/save")
async def save_question(question_id: int, text: str = Form(...), correct_answer: str = Form(...),
                        db: Session = Depends(get_db)):
    q = db.get(Question, question_id)
    if not q: raise HTTPException(404, "Вопрос не найден")
    q.text, q.correct_answer = text, correct_answer
    q.is_verified = True
    db.commit()
    return RedirectResponse(f"/editor/{q.quiz_id}", status_code=303)

@router.post("/quizzes/{quiz_id}/status")
def set_status(quiz_id: int, status: str = Form(...), db: Session = Depends(get_db)):
    if status not in {"draft","editing","ready"}: raise HTTPException(400, "Недопустимый статус")
    quiz = db.get(Quiz, quiz_id)
    if not quiz: raise HTTPException(404, "Викторина не найдена")
    if status == "ready" and any(not q.is_verified for q in quiz.questions):
        raise HTTPException(400, "Нельзя отметить готовой: проверьте все вопросы.")
    quiz.status = status; db.commit()
    return RedirectResponse(f"/editor/{quiz_id}", status_code=303)

@router.get("/play/{quiz_id}")
def play(quiz_id: int, request: Request, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz: raise HTTPException(404, "Викторина не найдена")
    questions = sorted(quiz.questions, key=lambda x: (x.difficulty, x.id))
    state = db.query(Adaptation).filter_by(quiz_id=quiz_id).first()
    level = state.current_difficulty if state else 1
    selected = [q for q in questions if q.difficulty <= level + 1] or questions
    return templates.TemplateResponse("play.html", {"request":request,"quiz":quiz,
        "questions":selected,"difficulty":level})

@router.post("/play/{quiz_id}/submit")
async def submit(quiz_id: int, request: Request, db: Session = Depends(get_db)):
    quiz = db.get(Quiz, quiz_id)
    if not quiz: raise HTTPException(404, "Викторина не найдена")
    form = await request.form()
    requested_ids = {int(x) for x in form.getlist("question_ids") if str(x).isdigit()}
    questions = [q for q in quiz.questions if q.id in requested_ids] if requested_ids else quiz.questions
    score = 0
    attempt = Attempt(quiz_id=quiz_id, total=len(questions))
    db.add(attempt); db.flush()
    for q in questions:
        answer = str(form.get(f"q_{q.id}", ""))
        correct = answer == q.correct_answer
        score += int(correct)
        db.add(PlayerAnswer(attempt_id=attempt.id, question_id=q.id,
                            answer_text=answer, is_correct=correct))
    attempt.score = score
    before, after, explanation = update_adaptation(db, quiz_id, score / max(1,len(questions)))
    attempt.difficulty_before, attempt.difficulty_after = before, after
    db.commit()
    return templates.TemplateResponse("result.html", {"request":request,"quiz":quiz,
        "attempt":attempt,"explanation":explanation})

@router.post("/media/retry/{topic_id}")
async def retry_media(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(Topic, topic_id)
    if not topic: raise HTTPException(404, "Тема не найдена")
    try:
        image = await commons_image(topic.title)
        if not image: raise ValueError("Изображение не найдено")
        source = Source(topic_id=topic.id,title=image["title"],url=image["page_url"],
            excerpt="",source_type="image",media_url=image["image_url"],license_info=image["license"])
        db.add(source); db.commit()
        return RedirectResponse(f"/topics/{topic_id}", status_code=303)
    except Exception as e:
        raise HTTPException(502, f"Повторная загрузка медиа не удалась: {e}")
