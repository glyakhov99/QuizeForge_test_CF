from datetime import datetime
from sqlalchemy.orm import Session
from ..models import Adaptation

def update_adaptation(db: Session, quiz_id: int, accuracy: float):
    state = db.query(Adaptation).filter_by(quiz_id=quiz_id).first()
    if not state:
        state = Adaptation(quiz_id=quiz_id, current_difficulty=1)
        db.add(state)
    before = state.current_difficulty
    if accuracy >= 0.8:
        state.current_difficulty = min(5, before + 1)
        state.explanation = "Точность не ниже 80%: сложность повышена на один уровень."
    elif accuracy < 0.4:
        state.current_difficulty = max(1, before - 1)
        state.explanation = "Точность ниже 40%: сложность снижена на один уровень."
    else:
        state.explanation = "Средняя точность: сложность оставлена без изменений."
    state.last_accuracy = accuracy
    state.updated_at = datetime.utcnow()
    db.commit()
    return before, state.current_difficulty, state.explanation
