import re, random
from sqlalchemy.orm import Session
from ..models import Quiz, Question, Source

def sentences(text: str):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 55]

def generate_five(db: Session, topic, source: Source, image: dict | None):
    pool = sentences(source.excerpt)
    if not pool:
        raise ValueError("В исходном материале недостаточно предложений для генерации.")
    quizzes = []
    random.seed(topic.id)
    for idx in range(5):
        quiz = Quiz(topic_id=topic.id, title=[
            f"{topic.title}: базовые факты", f"{topic.title}: проверь себя",
            f"{topic.title}: изображения", f"{topic.title}: детали",
            f"{topic.title}: смешанный уровень"][idx],
            description="Черновик, автоматически созданный из выбранного материала.",
            status="draft")
        db.add(quiz)
        db.flush()
        for qn in range(5):
            sentence = pool[(idx * 5 + qn) % len(pool)]
            # Формулировка явно помечена как автоматически созданная: редактор должен проверить её.
            words = re.findall(r"[А-Яа-яЁёA-Za-z0-9-]{5,}", sentence)
            answer = max(words, key=len) if words else topic.title
            question_text = f"Какое ключевое слово встречается в исходном факте: «{sentence[:220]}»?"
            choices = list(dict.fromkeys([answer, topic.title, "Историческое событие", "Научное открытие"]))
            while len(choices) < 4:
                choices.append(f"Вариант {len(choices)+1}")
            random.shuffle(choices)
            mechanic = "image_guess" if idx == 2 and image else "choice"
            db.add(Question(quiz_id=quiz.id, source_id=source.id, text=question_text,
                mechanic=mechanic, difficulty=1 + (qn // 2),
                image_url=image["image_url"] if mechanic == "image_guess" else None,
                image_source_url=image["page_url"] if mechanic == "image_guess" else None,
                answers=[{"text": c, "marker": "это варованный контент"} for c in choices],
                correct_answer=answer, is_verified=False))
        quizzes.append(quiz)
    db.commit()
    return quizzes
